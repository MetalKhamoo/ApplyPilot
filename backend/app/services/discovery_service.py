"""Job discovery pipeline: normalization, skill/experience extraction, dedup, expiry,
source reliability tracking, search history, relevance filtering, and company watchlist.
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.automation import AutomationSetting, SourceIntegration
from app.models.job import Company, CompanyWatchlist, Job, JobMatch, JobSkill
from app.models.profile import CandidateProfile
from app.models.user import User
from app.schemas.discovery import (
    CompanyJobSnippet,
    DiscoverRequest,
    DiscoverResponse,
    JobDetailOut,
    JobsListOut,
    JobSummaryOut,
    SearchHistoryItem,
    SourceRunSummary,
    SourceStatusOut,
    WatchlistCompanyOut,
    WatchlistCreateRequest,
)
from app.services.connectors import (
    BaseConnector,
    NormalizedJob,
    all_connectors,
)
from app.services.profile_service import get_or_create_profile
from app.services.resume_parser import (
    SKILL_PATTERNS,
    _SECTION_ONLY,
    normalize_skill,
    skill_in_text,
)

# ---------------------------------------------------------------- helpers

_PREFERRED_HEADING_RE = re.compile(
    r"(?:preferred|nice to have|bonus|good to have|optional|plus|desirable)\b",
    re.IGNORECASE,
)
_EXP_RANGE_RE = re.compile(
    r"\b(\d{1,2})\s*(?:-|–|—|to)\s*(\d{1,2})\s*\+?\s*(?:years?|yrs?)\b",
    re.IGNORECASE,
)
_EXP_MIN_RE = re.compile(r"\b(\d{1,2})\s*\+\s*(?:years?|yrs?)\b", re.IGNORECASE)
_EXP_SINGLE_RE = re.compile(
    r"\b(?:at least|minimum of|min\.?)\s*(\d{1,2})\s*(?:years?|yrs?)\b", re.IGNORECASE
)


def _norm_key(text: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def compute_dedup_hash(company_name: str, title: str, location: str | None) -> str:
    raw = f"{_norm_key(company_name)}|{_norm_key(title)}|{_norm_key(location)}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def extract_job_skills(description: str, title: str = "") -> tuple[list[str], list[str]]:
    """Rule-based skill extraction split into (required_skills, preferred_skills)."""
    if not description and not title:
        return [], []
    req_lines: list[str] = [title]
    pref_lines: list[str] = []
    in_preferred = False
    for line in (description or "").splitlines():
        stripped = line.strip()
        if len(stripped) <= 80 and _PREFERRED_HEADING_RE.search(stripped):
            in_preferred = True
            continue
        if in_preferred and stripped.endswith(":") and not _PREFERRED_HEADING_RE.search(stripped):
            in_preferred = False
        (pref_lines if in_preferred else req_lines).append(line)

    req_text = "\n".join(req_lines)
    pref_text = "\n".join(pref_lines)

    required: list[str] = []
    preferred: list[str] = []
    for canonical in SKILL_PATTERNS:
        if canonical in _SECTION_ONLY:
            continue
        if skill_in_text(canonical, req_text):
            required.append(canonical)
        elif pref_text and skill_in_text(canonical, pref_text):
            preferred.append(canonical)
    return required, preferred


def extract_experience_info(
    title: str, description: str
) -> tuple[str | None, float | None, float | None]:
    """Extract experience level and min/max years only when explicitly present."""
    combined = f"{title}\n{description}"
    low_title = title.lower()
    low_all = combined.lower()

    min_y: float | None = None
    max_y: float | None = None
    m_range = _EXP_RANGE_RE.search(combined)
    if m_range:
        a, b = int(m_range.group(1)), int(m_range.group(2))
        if a <= b <= 30:
            min_y, max_y = float(a), float(b)
    else:
        m_min = _EXP_MIN_RE.search(combined) or _EXP_SINGLE_RE.search(combined)
        if m_min:
            val = int(m_min.group(1))
            if val <= 30:
                min_y = float(val)

    level: str | None = None
    if re.search(r"\bintern(?:ship)?\b", low_title):
        level = "internship"
    elif re.search(r"\b(?:fresher|new grad|graduate|entry[- ]level|trainee)\b", low_title):
        level = "entry_level"
    elif re.search(r"\b(?:principal|staff|director|vp|head of|lead)\b", low_title):
        level = "senior"
    elif re.search(r"\b(?:senior|sr\.?)\b", low_title):
        level = "senior"
    elif re.search(r"\b(?:junior|jr\.?|associate)\b", low_title):
        level = "junior"
    elif re.search(r"\b(?:intern(?:ship)?|fresher|new grad|entry[- ]level)\b", low_all):
        level = "entry_level"
    elif min_y is not None:
        if min_y <= 2:
            level = "entry_level"
        elif min_y <= 4:
            level = "mid_level"
        else:
            level = "senior"
    return level, min_y, max_y


def is_job_relevant(job: Job, profile: CandidateProfile) -> bool:
    """Profile-driven relevance check (target titles, locations, experience level)."""
    title_low = job.title.lower()

    # 1. Experience level gate (if profile targets internships/freshers/0-2 years)
    prof_level = (profile.experience_level or "").lower()
    targets_early = any(k in prof_level for k in ("intern", "fresher", "graduate", "0-2", "entry"))
    if targets_early:
        if job.experience_level == "senior":
            return False
        if job.experience_min_years is not None and job.experience_min_years > 3:
            return False
        if re.search(r"\b(?:senior|sr\.?|staff|principal|director|manager|lead|architect)\b", title_low):
            return False

    # 2. Target title relevance
    target_titles = [t.lower().strip() for t in (profile.target_titles or []) if t.strip()]
    title_match = not target_titles  # if user cleared target_titles, don't filter everything out
    if target_titles:
        stopwords = {"of", "and", "the", "in", "for", "a", "an", "(technology)"}
        target_keywords: set[str] = set()
        for t in target_titles:
            if t in title_low or title_low in t:
                title_match = True
                break
            for tok in re.split(r"[^a-z0-9+#]+", t):
                if len(tok) >= 3 and tok not in stopwords:
                    target_keywords.add(tok)
        if not title_match and target_keywords:
            # Require at least one core engineering/role keyword overlap
            title_tokens = set(re.split(r"[^a-z0-9+#]+", title_low))
            core_overlap = title_tokens & target_keywords
            if core_overlap:
                title_match = True
    if not title_match:
        return False

    # 3. Location / work preference
    pref_locs = [l.lower().strip() for l in (profile.preferred_locations or []) if l.strip()]
    if not pref_locs:
        return True
    allows_international = any("international" in l for l in pref_locs)
    allows_remote = any("remote" in l for l in pref_locs)
    if allows_international:
        return True
    if allows_remote and (job.work_mode == "remote" or "remote" in (job.location or "").lower()):
        return True
    if not job.location:
        return True
    job_loc = job.location.lower()
    # Handle Bengaluru / Bangalore synonym
    expanded_locs = list(pref_locs)
    if any("bengaluru" in l for l in pref_locs):
        expanded_locs.append("bangalore")
    if any("delhi" in l for l in pref_locs):
        expanded_locs.extend(["gurgaon", "gurugram", "noida", "new delhi"])
    return any(loc in job_loc for loc in expanded_locs if loc not in ("remote",))


# ---------------------------------------------------------------- source status & history

def _get_or_create_automation_setting(db: Session, user: User) -> AutomationSetting:
    setting = db.scalar(select(AutomationSetting).where(AutomationSetting.user_id == user.id))
    if setting is None:
        setting = AutomationSetting(user_id=user.id)
        db.add(setting)
        db.flush()
    return setting


def sync_source_integrations(
    db: Session, user: User, connectors: dict[str, BaseConnector]
) -> dict[str, SourceIntegration]:
    existing = {
        row.source_name: row
        for row in db.scalars(select(SourceIntegration).where(SourceIntegration.user_id == user.id))
    }
    for name, conn in connectors.items():
        st = conn.get_status()
        row = existing.get(name)
        if row is None:
            row = SourceIntegration(
                user_id=user.id,
                source_name=name,
                status=st.status,
                is_enabled=st.status == "active",
                status_reason=st.reason,
            )
            db.add(row)
            existing[name] = row
        else:
            row.status = st.status
            row.is_enabled = st.status == "active"
            row.status_reason = st.reason
    db.flush()
    return existing


def list_source_statuses(
    db: Session, user: User, connectors: dict[str, BaseConnector] | None = None
) -> list[SourceStatusOut]:
    conns = connectors or all_connectors()
    rows = sync_source_integrations(db, user, conns)
    db.commit()
    out: list[SourceStatusOut] = []
    for name, conn in conns.items():
        st = conn.get_status()
        row = rows[name]
        out.append(
            SourceStatusOut(
                source_name=name,
                display_name=st.display_name,
                status=st.status,
                reason=st.reason,
                requires_board_slug=st.requires_board_slug,
                total_runs=row.total_runs,
                success_runs=row.success_runs,
                failed_runs=row.failed_runs,
                reliability_score=row.reliability_score,
                last_run_at=row.last_run_at,
                last_success_at=row.last_success_at,
                last_error=row.last_error,
            )
        )
    return out


def _record_source_run(
    row: SourceIntegration, *, success: bool, error: str | None = None
) -> None:
    now = datetime.now(timezone.utc)
    row.total_runs += 1
    row.last_run_at = now
    if success:
        row.success_runs += 1
        row.last_success_at = now
        row.last_error = None
    else:
        row.failed_runs += 1
        row.last_error = (error or "Unknown error")[:500]
    row.reliability_score = round(row.success_runs / max(row.total_runs, 1), 3)


# ---------------------------------------------------------------- upsert & expiry

def _sync_job_skills(db: Session, job: Job, required: list[str], preferred: list[str]) -> None:
    existing = {
        (s.normalized_name, s.requirement_type): s
        for s in db.scalars(select(JobSkill).where(JobSkill.job_id == job.id))
    }
    wanted: dict[tuple[str, str], str] = {}
    for s in required:
        wanted[(normalize_skill(s), "required")] = s
    for s in preferred:
        key = (normalize_skill(s), "preferred")
        if (normalize_skill(s), "required") not in wanted:
            wanted[key] = s
    for key, row in existing.items():
        if key not in wanted:
            db.delete(row)
    for (norm, req_type), name in wanted.items():
        if (norm, req_type) not in existing:
            db.add(
                JobSkill(
                    job_id=job.id,
                    skill_name=name[:120],
                    normalized_name=norm[:120],
                    requirement_type=req_type,
                )
            )


def upsert_normalized_jobs(
    db: Session,
    normalized: list[NormalizedJob],
    *,
    company_id: Any = None,
    expire_scope: tuple[str, Any] | None = None,
) -> tuple[int, int, int, int]:
    """Upsert jobs with dedup and optional expiry detection.

    Returns (new_count, updated_count, duplicates_flagged, expired_count).
    """
    now = datetime.now(timezone.utc)
    new_count = updated_count = dup_count = expired_count = 0
    seen_ids: set[str] = set()

    for nj in normalized:
        seen_ids.add(nj.source_job_id)
        required, preferred = extract_job_skills(nj.description, nj.title)
        exp_level, exp_min, exp_max = extract_experience_info(nj.title, nj.description)
        dedup_hash = compute_dedup_hash(nj.company_name, nj.title, nj.location)

        existing = db.scalar(
            select(Job).where(Job.source == nj.source, Job.source_job_id == nj.source_job_id)
        )
        if existing is not None:
            existing.title = nj.title
            existing.company_name = nj.company_name
            existing.company_id = company_id or existing.company_id
            existing.location = nj.location
            existing.work_mode = nj.work_mode
            existing.description = nj.description
            existing.required_skills = required
            existing.preferred_skills = preferred
            existing.experience_level = exp_level
            existing.experience_min_years = exp_min
            existing.experience_max_years = exp_max
            existing.salary_stipend = nj.salary_stipend
            existing.employment_type = nj.employment_type
            existing.date_posted = nj.date_posted or existing.date_posted
            existing.deadline = nj.deadline or existing.deadline
            existing.application_url = nj.application_url
            existing.dedup_hash = dedup_hash
            existing.is_active = True
            existing.expired_at = None
            existing.last_seen_at = now
            existing.raw_payload = nj.raw_payload
            db.flush()
            _sync_job_skills(db, existing, required, preferred)
            updated_count += 1
            continue

        # Cross-source duplicate check
        canonical = db.scalar(
            select(Job)
            .where(
                Job.dedup_hash == dedup_hash,
                Job.is_active.is_(True),
                Job.is_duplicate.is_(False),
                Job.source != nj.source,
            )
            .limit(1)
        )
        is_dup = canonical is not None
        if is_dup:
            dup_count += 1

        job = Job(
            company_id=company_id,
            title=nj.title,
            company_name=nj.company_name,
            location=nj.location,
            work_mode=nj.work_mode,
            description=nj.description,
            required_skills=required,
            preferred_skills=preferred,
            experience_level=exp_level,
            experience_min_years=exp_min,
            experience_max_years=exp_max,
            salary_stipend=nj.salary_stipend,
            employment_type=nj.employment_type,
            date_posted=nj.date_posted,
            deadline=nj.deadline,
            application_url=nj.application_url,
            source=nj.source,
            source_job_id=nj.source_job_id,
            dedup_hash=dedup_hash,
            is_duplicate=is_dup,
            duplicate_of_job_id=canonical.id if canonical else None,
            is_active=True,
            last_seen_at=now,
            raw_payload=nj.raw_payload,
        )
        db.add(job)
        db.flush()
        _sync_job_skills(db, job, required, preferred)
        new_count += 1

    # Expiry detection: jobs from this exact (source, company_id) missing from the new fetch
    if expire_scope is not None:
        src_name, scope_company_id = expire_scope
        active_rows = db.scalars(
            select(Job).where(
                Job.source == src_name,
                Job.company_id == scope_company_id,
                Job.is_active.is_(True),
            )
        ).all()
        for row in active_rows:
            if row.source_job_id not in seen_ids:
                row.is_active = False
                row.expired_at = now
                expired_count += 1

    return new_count, updated_count, dup_count, expired_count


# ---------------------------------------------------------------- discovery orchestration

def run_discovery(
    db: Session,
    user: User,
    payload: DiscoverRequest,
    connectors: dict[str, BaseConnector] | None = None,
) -> DiscoverResponse:
    conns = connectors or all_connectors()
    integrations = sync_source_integrations(db, user, conns)
    requested = set(s.lower() for s in payload.sources) if payload.sources else set(conns.keys())

    watchlists = db.scalars(
        select(CompanyWatchlist)
        .where(CompanyWatchlist.user_id == user.id, CompanyWatchlist.is_active.is_(True))
    ).all()
    companies_by_id = {
        c.id: c
        for c in db.scalars(
            select(Company).where(Company.id.in_([w.company_id for w in watchlists]))
        )
    } if watchlists else {}

    source_results: list[SourceRunSummary] = []
    total_new = total_updated = total_dups = total_expired = 0
    now = datetime.now(timezone.utc)

    for name, conn in conns.items():
        if name not in requested:
            continue
        st = conn.get_status()
        integration = integrations[name]

        if st.status != "active":
            source_results.append(SourceRunSummary(source=name, status=st.status, message=st.reason))
            continue

        if st.requires_board_slug:
            matching_wl = [w for w in watchlists if (w.ats_provider or "").lower() == name and w.board_slug]
            if not matching_wl:
                source_results.append(
                    SourceRunSummary(
                        source=name,
                        status="active",
                        message=f"No watched {st.display_name} companies yet. Add one on the Companies page.",
                    )
                )
                continue

            s_fetched = s_new = s_upd = s_dup = s_exp = 0
            errors: list[str] = []
            for wl in matching_wl:
                comp = companies_by_id.get(wl.company_id)
                comp_name = comp.name if comp else wl.board_slug
                try:
                    fetched = conn.fetch_jobs(
                        board_slug=wl.board_slug,
                        company_name=comp_name,
                        max_results=payload.max_per_source,
                    )
                    n, u, d, e = upsert_normalized_jobs(
                        db,
                        fetched,
                        company_id=wl.company_id,
                        expire_scope=(name, wl.company_id),
                    )
                    wl.last_checked_at = now
                    s_fetched += len(fetched)
                    s_new += n
                    s_upd += u
                    s_dup += d
                    s_exp += e
                except Exception as exc:
                    errors.append(f"{comp_name}: {exc}")

            _record_source_run(integration, success=not errors, error="; ".join(errors) or None)
            total_new += s_new
            total_updated += s_upd
            total_dups += s_dup
            total_expired += s_exp
            source_results.append(
                SourceRunSummary(
                    source=name,
                    status="error" if errors and s_fetched == 0 else "ok",
                    message="; ".join(errors) if errors else f"Checked {len(matching_wl)} company board(s)",
                    fetched=s_fetched,
                    new_jobs=s_new,
                    updated_jobs=s_upd,
                    duplicates_flagged=s_dup,
                    expired_jobs=s_exp,
                )
            )
        else:
            # Query-based connector (Adzuna)
            try:
                fetched = conn.fetch_jobs(
                    query=payload.query or "software engineer",
                    location=payload.location,
                    max_results=payload.max_per_source,
                )
                n, u, d, e = upsert_normalized_jobs(db, fetched)
                _record_source_run(integration, success=True)
                total_new += n
                total_updated += u
                total_dups += d
                total_expired += e
                source_results.append(
                    SourceRunSummary(
                        source=name,
                        status="ok",
                        message=f"Fetched {len(fetched)} job(s)",
                        fetched=len(fetched),
                        new_jobs=n,
                        updated_jobs=u,
                        duplicates_flagged=d,
                        expired_jobs=e,
                    )
                )
            except Exception as exc:
                _record_source_run(integration, success=False, error=str(exc))
                source_results.append(
                    SourceRunSummary(source=name, status="error", message=str(exc))
                )

    # Record search history
    setting = _get_or_create_automation_setting(db, user)
    history = list(setting.search_history or [])
    history.insert(
        0,
        SearchHistoryItem(
            ran_at=now.isoformat(),
            query=payload.query,
            location=payload.location,
            sources=sorted(requested),
            new_jobs=total_new,
            updated_jobs=total_updated,
            expired_jobs=total_expired,
            duplicates_flagged=total_dups,
        ).model_dump(),
    )
    setting.search_history = history[:30]
    db.commit()

    # Automatically score newly discovered jobs for this user (non-fatal)
    if total_new > 0:
        try:
            from app.services.matching_engine import score_jobs_for_user

            recent_jobs = db.scalars(
                select(Job)
                .where(Job.is_active.is_(True), Job.expired_at.is_(None), Job.is_duplicate.is_(False))
                .order_by(Job.date_discovered.desc())
                .limit(min(total_new + 10, 100))
            ).all()
            if recent_jobs:
                score_jobs_for_user(db, user, jobs=recent_jobs, force=False)
        except Exception:
            pass

    return DiscoverResponse(
        total_new=total_new,
        total_updated=total_updated,
        total_duplicates=total_dups,
        total_expired=total_expired,
        source_results=source_results,
        sources=list_source_statuses(db, user, conns),
    )


# ---------------------------------------------------------------- query jobs & companies

def _to_job_summary(job: Job, relevant: bool, match: JobMatch | None = None) -> JobSummaryOut:
    return JobSummaryOut(
        id=job.id,
        company_id=job.company_id,
        title=job.title,
        company_name=job.company_name,
        location=job.location,
        work_mode=job.work_mode,
        required_skills=list(job.required_skills or []),
        preferred_skills=list(job.preferred_skills or []),
        experience_level=job.experience_level,
        experience_min_years=job.experience_min_years,
        experience_max_years=job.experience_max_years,
        salary_stipend=job.salary_stipend,
        employment_type=job.employment_type,
        date_posted=job.date_posted,
        deadline=job.deadline,
        application_url=job.application_url,
        source=job.source,
        source_job_id=job.source_job_id,
        date_discovered=job.date_discovered,
        is_active=job.is_active,
        expired_at=job.expired_at,
        is_duplicate=job.is_duplicate,
        duplicate_of_job_id=job.duplicate_of_job_id,
        is_relevant=relevant,
        match_score=match.overall_score if match else None,
        match_class=match.match_class if match else None,
        scoring_mode=match.scoring_mode if match else None,
    )


def list_jobs(
    db: Session,
    user: User,
    *,
    source: str | None = None,
    work_mode: str | None = None,
    location: str | None = None,
    search: str | None = None,
    freshness_days: int | None = None,
    relevant_only: bool = False,
    include_expired: bool = False,
    include_duplicates: bool = False,
    company_id: Any = None,
    limit: int = 25,
    offset: int = 0,
) -> JobsListOut:
    profile = get_or_create_profile(db, user)
    stmt = select(Job).order_by(Job.date_posted.desc().nullslast(), Job.date_discovered.desc())

    if not include_expired:
        stmt = stmt.where(Job.is_active.is_(True))
    if not include_duplicates:
        stmt = stmt.where(Job.is_duplicate.is_(False))
    if source:
        stmt = stmt.where(Job.source == source.lower())
    if work_mode:
        stmt = stmt.where(Job.work_mode == work_mode.lower())
    if company_id:
        stmt = stmt.where(Job.company_id == company_id)
    if location:
        stmt = stmt.where(Job.location.ilike(f"%{location.strip()}%"))
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            Job.title.ilike(term) | Job.company_name.ilike(term) | Job.description.ilike(term)
        )
    if freshness_days is not None and freshness_days > 0:
        cutoff = datetime.now(timezone.utc) - timedelta(days=freshness_days)
        stmt = stmt.where(
            (Job.date_posted >= cutoff) | (Job.date_posted.is_(None) & (Job.date_discovered >= cutoff))
        )

    rows = db.scalars(stmt).all()
    evaluated = [(job, is_job_relevant(job, profile)) for job in rows]
    if relevant_only:
        evaluated = [(job, rel) for job, rel in evaluated if rel]

    total = len(evaluated)
    page = evaluated[offset : offset + limit]

    page_ids = [j.id for j, _ in page]
    matches_by_job = (
        {
            m.job_id: m
            for m in db.scalars(
                select(JobMatch).where(
                    JobMatch.user_id == user.id,
                    JobMatch.job_id.in_(page_ids),
                )
            )
        }
        if page_ids
        else {}
    )

    setting = _get_or_create_automation_setting(db, user)
    history = [SearchHistoryItem.model_validate(item) for item in (setting.search_history or [])[:10]]
    return JobsListOut(
        items=[_to_job_summary(j, rel, matches_by_job.get(j.id)) for j, rel in page],
        total=total,
        limit=limit,
        offset=offset,
        sources=list_source_statuses(db, user),
        search_history=history,
    )


def get_job_detail(db: Session, user: User, job_id: Any) -> JobDetailOut | None:
    job = db.get(Job, job_id)
    if job is None:
        return None
    profile = get_or_create_profile(db, user)
    match = db.scalar(
        select(JobMatch).where(JobMatch.user_id == user.id, JobMatch.job_id == job.id)
    )
    summary = _to_job_summary(job, is_job_relevant(job, profile), match)
    return JobDetailOut(**summary.model_dump(), description=job.description)


def list_watchlist_companies(db: Session, user: User) -> list[WatchlistCompanyOut]:
    watchlists = db.scalars(
        select(CompanyWatchlist)
        .where(CompanyWatchlist.user_id == user.id, CompanyWatchlist.is_active.is_(True))
        .order_by(CompanyWatchlist.created_at.desc())
    ).all()
    out: list[WatchlistCompanyOut] = []
    for wl in watchlists:
        company = db.get(Company, wl.company_id)
        if company is None:
            continue
        active_jobs = db.scalars(
            select(Job)
            .where(
                Job.company_id == company.id,
                Job.source == (wl.ats_provider or ""),
                Job.is_active.is_(True),
                Job.is_duplicate.is_(False),
            )
            .order_by(Job.date_discovered.desc())
        ).all()
        if wl.last_checked_at is None:
            new_since = len(active_jobs)
        else:
            new_since = sum(1 for j in active_jobs if j.date_discovered >= wl.last_checked_at)
        out.append(
            WatchlistCompanyOut(
                id=wl.id,
                company_id=company.id,
                name=company.name,
                source=wl.ats_provider or "",
                board_slug=wl.board_slug or "",
                category=wl.category,
                careers_url=wl.careers_url or company.careers_url,
                notes=wl.notes,
                last_checked_at=wl.last_checked_at,
                active_jobs_count=len(active_jobs),
                new_jobs_since_last_check=new_since,
                latest_jobs=[
                    CompanyJobSnippet(
                        id=j.id,
                        title=j.title,
                        location=j.location,
                        work_mode=j.work_mode,
                        date_posted=j.date_posted,
                        date_discovered=j.date_discovered,
                        application_url=j.application_url,
                    )
                    for j in active_jobs[:5]
                ],
            )
        )
    return out


def add_to_watchlist(
    db: Session, user: User, payload: WatchlistCreateRequest
) -> WatchlistCompanyOut:
    norm_name = _norm_key(payload.name)
    company = db.scalar(select(Company).where(Company.normalized_name == norm_name))
    if company is None:
        company = Company(
            name=payload.name.strip(),
            normalized_name=norm_name,
            careers_url=payload.careers_url,
            ats_provider=payload.source,
            ats_board_token=payload.board_slug.strip(),
        )
        db.add(company)
        db.flush()
    elif payload.careers_url and not company.careers_url:
        company.careers_url = payload.careers_url

    existing = db.scalar(
        select(CompanyWatchlist).where(
            CompanyWatchlist.user_id == user.id,
            CompanyWatchlist.company_id == company.id,
        )
    )
    if existing is not None:
        existing.ats_provider = payload.source
        existing.board_slug = payload.board_slug.strip()
        existing.category = payload.category
        existing.careers_url = payload.careers_url
        existing.notes = payload.notes
        existing.is_active = True
        wl = existing
    else:
        wl = CompanyWatchlist(
            user_id=user.id,
            company_id=company.id,
            ats_provider=payload.source,
            board_slug=payload.board_slug.strip(),
            category=payload.category,
            careers_url=payload.careers_url,
            notes=payload.notes,
            is_active=True,
        )
        db.add(wl)
    db.commit()
    db.refresh(wl)
    return next(item for item in list_watchlist_companies(db, user) if item.id == wl.id)


def delete_from_watchlist(db: Session, user: User, watchlist_id: Any) -> bool:
    wl = db.scalar(
        select(CompanyWatchlist).where(
            CompanyWatchlist.id == watchlist_id,
            CompanyWatchlist.user_id == user.id,
        )
    )
    if wl is None:
        return False
    db.delete(wl)
    db.commit()
    return True
