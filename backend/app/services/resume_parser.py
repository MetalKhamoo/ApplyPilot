"""Rule-based resume parser.

Resume text is UNTRUSTED DATA. This module only runs regexes over it; it never
evaluates, executes, or forwards it as instructions. Anything not found stays empty.
"""

from __future__ import annotations

import re
from typing import Any

# ---------------------------------------------------------------- skill vocabulary

# canonical name -> regex alternatives (matched case-insensitively with strict boundaries)
SKILL_PATTERNS: dict[str, list[str]] = {
    "Python": [r"python"],
    "Java": [r"java"],
    "C++": [r"c\+\+"],
    "C": [r"c"],
    "JavaScript": [r"javascript", r"ecmascript"],
    "TypeScript": [r"typescript"],
    "React": [r"React(?:\.?js|JS)?"],  # case-sensitive: avoid the verb "react"
    "Spring Boot": [r"spring\s?boot"],
    "FastAPI": [r"fastapi", r"fast\s?api"],
    "MySQL": [r"mysql"],
    "PostgreSQL": [r"postgresql", r"postgres"],
    "SQL": [r"sql"],
    "REST APIs": [r"rest\s?apis?", r"restful(?:\s+apis?)?"],
    "Git": [r"git"],
    "HTML": [r"html5?"],
    "CSS": [r"css3?"],
    # extra vocabulary (added as skills only when present in the resume)
    "Node.js": [r"node\.?js", r"node"],
    "Express": [r"express(?:\.js)?"],
    "Django": [r"django"],
    "Flask": [r"flask"],
    "Spring": [r"spring"],
    "Hibernate": [r"hibernate"],
    "MongoDB": [r"mongodb", r"mongo"],
    "Redis": [r"redis"],
    "Docker": [r"docker"],
    "Kubernetes": [r"kubernetes", r"k8s"],
    "AWS": [r"aws", r"amazon web services"],
    "GCP": [r"gcp", r"google cloud"],
    "Azure": [r"azure"],
    "Linux": [r"linux"],
    "GitHub": [r"github"],
    "Tailwind CSS": [r"tailwind(?:\s?css)?"],
    "Redux": [r"redux"],
    "Next.js": [r"next\.?js"],
    "Vue": [r"vue(?:\.?js)?"],
    "Angular": [r"angular"],
    "GraphQL": [r"graphql"],
    "TensorFlow": [r"tensorflow"],
    "PyTorch": [r"pytorch"],
    "scikit-learn": [r"scikit-?learn", r"sklearn"],
    "Pandas": [r"pandas"],
    "NumPy": [r"numpy"],
    "Machine Learning": [r"machine learning"],
    "Data Structures": [r"data structures?"],
    "Algorithms": [r"algorithms?"],
    "OOP": [r"oop", r"object[- ]oriented"],
    "CI/CD": [r"ci/cd"],
    "Postman": [r"postman"],
    "Figma": [r"figma"],
    "Kotlin": [r"kotlin"],
    "Go": [r"golang", r"Go"],
    "Rust": [r"rust"],
    "PHP": [r"php"],
    "C#": [r"c#"],
}

SEED_SKILLS = [
    "Python", "Java", "C++", "JavaScript", "React", "Spring Boot", "FastAPI",
    "MySQL", "PostgreSQL", "SQL", "REST APIs", "Git", "HTML", "CSS",
]

# Ambiguous one/two-letter or common-word names are only trusted inside a Skills section.
_SECTION_ONLY = {"C", "Go", "Rust", "Express", "Node.js", "Spring", "Vue"}
# Compiled without IGNORECASE because the lowercase form is also an ordinary English word.
_CASE_SENSITIVE = {"React"}


def _compile(canonical: str) -> re.Pattern[str]:
    alts = "|".join(SKILL_PATTERNS[canonical])
    flags = 0 if canonical in _CASE_SENSITIVE else re.IGNORECASE
    return re.compile(rf"(?<![A-Za-z0-9+#.]){'(?:' + alts + ')'}(?![A-Za-z0-9+#]|\.[A-Za-z0-9])", flags)


_COMPILED = {name: _compile(name) for name in SKILL_PATTERNS}


def skill_in_text(canonical: str, text: str) -> bool:
    pattern = _COMPILED.get(canonical)
    if pattern is None:
        pattern = re.compile(
            rf"(?<![A-Za-z0-9+#]){re.escape(canonical)}(?![A-Za-z0-9+#])", re.IGNORECASE
        )
    return bool(pattern.search(text))


def normalize_skill(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip().lower())


# ---------------------------------------------------------------- sections

SECTION_ALIASES: dict[str, str] = {
    "education": "education", "academic background": "education", "academics": "education",
    "educational qualifications": "education", "education and qualifications": "education",
    "skills": "skills", "technical skills": "skills", "key skills": "skills",
    "core competencies": "skills", "skills and tools": "skills", "technologies": "skills",
    "tech stack": "skills",
    "projects": "projects", "academic projects": "projects", "personal projects": "projects",
    "key projects": "projects", "selected projects": "projects",
    "experience": "experience", "work experience": "experience",
    "professional experience": "experience", "employment": "experience",
    "employment history": "experience", "work history": "experience",
    "internships": "internships", "internship": "internships", "internship experience": "internships",
    "certifications": "certifications", "certification": "certifications",
    "certificates": "certifications", "licenses and certifications": "certifications",
    "courses": "certifications",
    "achievements": "achievements", "awards": "achievements", "honors": "achievements",
    "honours": "achievements", "accomplishments": "achievements",
    "awards and achievements": "achievements", "achievements and awards": "achievements",
    "summary": "summary", "professional summary": "summary", "objective": "summary",
    "career objective": "summary", "profile": "summary", "about me": "summary",
    "interests": "other", "hobbies": "other", "languages": "other", "references": "other",
    "extracurricular activities": "other", "extracurriculars": "other",
    "positions of responsibility": "other", "declaration": "other",
}

BULLET_RE = re.compile(r"^\s*(?:[-•*●▪◦‣·–—\uf0b7\u2023\u25e6\u25a0\u27a2]|\d+[.)])\s+")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?<![\d])(\+?\d[\d\s().-]{8,17}\d)(?![\d])")
URL_RE = re.compile(r"(?:https?://)?(?:www\.)?((?:linkedin\.com/in|github\.com)/[A-Za-z0-9_\-./]+)", re.IGNORECASE)
YEAR_RE = re.compile(r"\b(19[89]\d|20[0-4]\d)\b")
MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?"
DATE_TOKEN = rf"(?:{MONTH}\s+)?(?:19|20)\d{{2}}"
DATE_RANGE_RE = re.compile(
    rf"({DATE_TOKEN})\s*(?:-|–|—|to)\s*({DATE_TOKEN}|Present|Current|Ongoing|Now)",
    re.IGNORECASE,
)
DEGREE_RE = re.compile(
    r"\b(b\.?\s?tech|m\.?\s?tech|b\.?\s?e\b|m\.?\s?e\b|b\.?\s?sc|m\.?\s?sc|bca|mca|mba|bachelor|master|diploma|ph\.?d|"
    r"hsc|ssc|higher secondary|secondary school|class (?:x|xii|10|12)|12th|10th|intermediate)",
    re.IGNORECASE,
)
INSTITUTION_RE = re.compile(
    r"\b(university|institute|college|school|academy|nmims|iit|nit|iiit|polytechnic)\b", re.IGNORECASE
)
GPA_RE = re.compile(r"\b(?:cgpa|gpa|percentage|aggregate)\s*[:\-]?\s*([0-9]+(?:\.[0-9]+)?\s*(?:/\s*[0-9.]+|%)?)", re.IGNORECASE)


def _clean(line: str) -> str:
    return re.sub(r"\s+", " ", line.replace("\u00a0", " ")).strip()


def _tidy(text: str) -> str:
    """Clean whitespace, drop empty parentheses left by removed dates, trim separators."""
    text = re.sub(r"\(\s*\)", "", text)
    return _clean(text).strip(" |,-–—")


def _heading_key(line: str) -> str | None:
    stripped = _clean(line).strip(":-–—_=*# ").lower()
    stripped = re.sub(r"\s*&\s*", " and ", stripped)
    if 2 < len(stripped) <= 40:
        return SECTION_ALIASES.get(stripped)
    return None


def split_sections(text: str) -> tuple[list[str], dict[str, list[str]]]:
    """Return (header_lines, {section: lines}). Repeated headings are concatenated."""
    header: list[str] = []
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for raw in text.splitlines():
        key = _heading_key(raw)
        if key:
            current = key
            sections.setdefault(current, [])
            continue
        if current is None:
            header.append(raw)
        else:
            sections[current].append(raw)
    return header, sections


_TECH_HINT_RE = re.compile(
    r"\b(?:api|apis|sdk|ml|ai|llm|llama|android|ios|sqlite|xml|json|jwt|oauth|firebase|supabase|"
    r"prisma|vite|webpack|flutter|swift|dart|opencv|nlp|lstm|mlp|cnn|bert|gpt|gemini|openai|"
    r"langchain|streamlit|gradio|spark|hadoop|kafka|nginx|websocket|bootstrap|jest|pytest|"
    r"playwright|selenium|cypress|terraform|jenkins|vercel|netlify|heroku|render|google maps|"
    r"android studio|scikit|pandas|numpy|pytorch|tensorflow)\b",
    re.IGNORECASE,
)


def _is_tech_stack_line(line: str) -> bool:
    """Detect an unlabeled comma/pipe-separated tech stack line (e.g. 'React.js, FastAPI, Python')."""
    cleaned = _tidy(DATE_RANGE_RE.sub("", line))
    if not cleaned or cleaned.endswith(".") or len(cleaned) > 180:
        return False
    tokens = [t.strip() for t in re.split(r"[,|•·]", cleaned) if t.strip()]
    if len(tokens) < 2 or len(tokens) > 15:
        return False
    if any(len(t) > 35 or len(t.split()) > 4 for t in tokens):
        return False
    # Reject lines that read like sentence clauses
    if re.search(r"\b(?:built|developed|implemented|created|designed|integrated|enabling|using|that|which|with)\b", cleaned, re.IGNORECASE):
        return False
    return any(
        _TECH_HINT_RE.search(t) or any(skill_in_text(s, t) for s in SKILL_PATTERNS)
        for t in tokens
    )


def _looks_like_entry_header(cur: str, prev: str, nxt: str, nxt_is_bullet: bool) -> bool:
    """Decide whether a non-bullet line after a bullet starts a new entry vs wraps the bullet."""
    if not cur:
        return False
    if DATE_RANGE_RE.search(cur) or (nxt and DATE_RANGE_RE.search(nxt)):
        return True
    if cur[0].islower():
        return False
    if not prev.rstrip().endswith((".", "!", "?")):
        return False
    if cur.endswith("."):
        return False
    if re.search(r"\s+(?:\||–|—|-|at|@)\s+", cur):
        return True
    if nxt and (_is_tech_stack_line(nxt) or nxt_is_bullet) and len(cur) <= 90:
        return True
    return False


def _merge_wrapped_bullets(lines: list[str]) -> list[str]:
    """Re-join PDF-wrapped continuation lines onto the bullet they belong to."""
    out: list[str] = []
    in_bullet = False
    for i, raw in enumerate(lines):
        if not raw.strip():
            out.append(raw)
            in_bullet = False
            continue
        if BULLET_RE.match(raw):
            out.append(raw)
            in_bullet = True
            continue
        if in_bullet and out:
            cur = _clean(raw)
            nxt_raw = next((l for l in lines[i + 1:] if l.strip()), "")
            nxt = _clean(nxt_raw)
            if not _looks_like_entry_header(cur, out[-1], nxt, bool(BULLET_RE.match(nxt_raw))):
                out[-1] = f"{out[-1].rstrip()} {cur}"
                continue
        out.append(raw)
        in_bullet = False
    return out


def _blocks(lines: list[str], merge_bullets: bool = False) -> list[list[str]]:
    """Group lines into entries: blank-line separated, else a new non-bullet line after bullets."""
    if merge_bullets:
        lines = _merge_wrapped_bullets(lines)
    blocks: list[list[str]] = []
    cur: list[str] = []
    prev_bullet = False
    for raw in lines:
        if not raw.strip():
            if cur:
                blocks.append(cur)
                cur = []
            prev_bullet = False
            continue
        is_bullet = bool(BULLET_RE.match(raw))
        if cur and not is_bullet and prev_bullet:
            blocks.append(cur)
            cur = []
        cur.append(raw)
        prev_bullet = is_bullet
    if cur:
        blocks.append(cur)
    return blocks


def _strip_bullet(line: str) -> str:
    return _clean(BULLET_RE.sub("", line))


# ---------------------------------------------------------------- field extractors

def extract_email(text: str) -> str:
    match = EMAIL_RE.search(text)
    return match.group(0) if match else ""


def extract_phone(text: str) -> str:
    for match in PHONE_RE.finditer(text):
        candidate = _clean(match.group(1))
        digits = re.sub(r"\D", "", candidate)
        if 10 <= len(digits) <= 13 and not DATE_RANGE_RE.search(candidate):
            return candidate
    return ""


def extract_name(header_lines: list[str]) -> str:
    for raw in header_lines[:6]:
        line = _clean(raw)
        if not line or "@" in line or re.search(r"\d", line) or "http" in line.lower():
            continue
        words = line.split(" ")
        if 2 <= len(words) <= 5 and all(re.fullmatch(r"[A-Za-z][A-Za-z.'\-]*", w) for w in words):
            return line.title() if line.isupper() else line
    return ""


def extract_links(text: str) -> dict[str, str]:
    links: dict[str, str] = {}
    for match in URL_RE.finditer(text):
        path = match.group(1).rstrip("./")
        key = "linkedin" if path.lower().startswith("linkedin") else "github"
        links.setdefault(key, f"https://{path}")
    return links


def _date_fields(text: str) -> tuple[str, str, str]:
    match = DATE_RANGE_RE.search(text)
    if match:
        remainder = _tidy(text[: match.start()] + " " + text[match.end():])
        return match.group(1), match.group(2), remainder
    return "", "", _clean(text)


def parse_education(lines: list[str]) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    blocks: list[list[str]] = []
    for base in _blocks(lines):
        cur: list[str] = []
        for raw in base:  # a second degree line starts a new entry even without a blank line
            if cur and DEGREE_RE.search(raw) and any(DEGREE_RE.search(c) for c in cur):
                blocks.append(cur)
                cur = []
            cur.append(raw)
        if cur:
            blocks.append(cur)
    for block in blocks:
        joined = " | ".join(_clean(l) for l in block)
        degree = institution = ""
        for raw in block:
            line = _strip_bullet(raw)
            if not degree and DEGREE_RE.search(line):
                degree = _tidy(GPA_RE.sub("", DATE_RANGE_RE.sub("", line)))
            if not institution and INSTITUTION_RE.search(line) and line != degree:
                institution = _tidy(GPA_RE.sub("", DATE_RANGE_RE.sub("", line)))
        if not degree and not institution:
            continue
        years = [int(y) for y in YEAR_RE.findall(joined)]
        gpa = GPA_RE.search(joined)
        entries.append(
            {
                "degree": degree,
                "institution": institution,
                "start_year": min(years) if len(years) > 1 else None,
                "end_year": max(years) if years else None,
                "gpa": _clean(gpa.group(1)) if gpa else "",
            }
        )
    return entries


def parse_experience(lines: list[str]) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for block in _blocks(lines, merge_bullets=True):
        non_bullets = [l for l in block if not BULLET_RE.match(l)]
        bullets = [_strip_bullet(l) for l in block if BULLET_RE.match(l)]
        if not non_bullets:
            continue
        header_text = " | ".join(_clean(l) for l in non_bullets[:3])
        start, end, remainder = _date_fields(header_text)
        parts = [p.strip() for p in re.split(r"\s+\|\s+|\s+@\s+|\s+at\s+|\s+[–—]\s+|,\s+", remainder) if p.strip()]
        title = parts[0] if parts else ""
        company = parts[1] if len(parts) > 1 else ""
        if not title:
            continue
        entries.append(
            {
                "title": title,
                "company": company,
                "location": "",
                "start_date": start,
                "end_date": end,
                "description": bullets[:15],
            }
        )
    return entries


def parse_projects(lines: list[str]) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for block in _blocks(lines, merge_bullets=True):
        non_bullets = [_clean(l) for l in block if not BULLET_RE.match(l)]
        bullets = [_strip_bullet(l) for l in block if BULLET_RE.match(l)]
        if not non_bullets:
            continue
        header = non_bullets[0]
        name, techs = header, []
        if "|" in header:
            name, _, tail = header.partition("|")
            tail_clean = _tidy(DATE_RANGE_RE.sub("", tail))
            if tail_clean:
                techs = [t.strip() for t in re.split(r"[,/]", tail_clean) if t.strip()]
        elif re.search(r"\((?:[^)]*[,/][^)]*)\)\s*$", header):
            name = re.sub(r"\s*\(.*\)\s*$", "", header)
            techs = [t.strip() for t in re.split(r"[,/]", header[header.rfind("(") + 1:].rstrip(")")) if t.strip()]
        name = _tidy(DATE_RANGE_RE.sub("", name))

        desc_lines: list[str] = []
        for line in non_bullets[1:]:
            tech_match = re.match(r"(?:tech(?:nologies)?|tech stack|built with|tools)\s*[:\-]\s*(.+)", line, re.IGNORECASE)
            if tech_match:
                techs += [t.strip() for t in re.split(r"[,/|]", tech_match.group(1)) if t.strip()]
                continue
            without_date = _tidy(DATE_RANGE_RE.sub("", line))
            if not without_date:
                continue  # standalone date range line (e.g. "Feb 2026 – Apr 2026")
            if _is_tech_stack_line(without_date):
                techs += [t.strip() for t in re.split(r"[,|•·]", without_date) if t.strip()]
                continue
            desc_lines.append(line)

        for line in bullets:
            tech_match = re.match(r"(?:tech(?:nologies)?|tech stack|built with|tools)\s*[:\-]\s*(.+)", line, re.IGNORECASE)
            if tech_match:
                techs += [t.strip() for t in re.split(r"[,/|]", tech_match.group(1)) if t.strip()]
            else:
                desc_lines.append(line)

        # Deduplicate technologies while preserving order
        seen_tech: set[str] = set()
        unique_techs: list[str] = []
        for t in techs:
            if t and t.lower() not in seen_tech:
                seen_tech.add(t.lower())
                unique_techs.append(t)

        url_match = re.search(r"https?://\S+", " ".join(block))
        entries.append(
            {
                "name": name.strip(" -–—:"),
                "description": " ".join(desc_lines)[:1500],
                "technologies": unique_techs[:20],
                "url": url_match.group(0).rstrip(".,)") if url_match else "",
            }
        )
    return entries


def parse_certifications(lines: list[str]) -> list[dict[str, Any]]:
    out = []
    for raw in lines:
        line = _strip_bullet(raw)
        if len(line) < 3:
            continue
        year = YEAR_RE.search(line)
        out.append({"name": line[:255], "issuer": "", "year": year.group(1) if year else ""})
    return out


def parse_achievements(lines: list[str]) -> list[str]:
    items: list[str] = []
    for raw in lines:
        if not raw.strip():
            continue
        if BULLET_RE.match(raw) or not items:
            items.append(_strip_bullet(raw))
        else:  # wrapped continuation line
            items[-1] = f"{items[-1]} {_clean(raw)}"
    return [i[:500] for i in items if len(i) >= 3]


def parse_skills_section(lines: list[str]) -> list[str]:
    skills: list[str] = []
    for raw in lines:
        line = _strip_bullet(raw)
        if ":" in line:  # "Languages: Python, Java"
            line = line.split(":", 1)[1]
        for token in re.split(r"[,;|•·/]|\s{2,}", line):
            token = token.strip(" .-–—")
            if 1 <= len(token) <= 40 and len(token.split()) <= 4 and not token.lower().startswith(("and ", "etc")):
                skills.append(token)
    return skills


def extract_skills(text: str, skills_section: list[str]) -> list[str]:
    """Skills found in the resume. Ambiguous names only count inside the Skills section."""
    section_text = "\n".join(skills_section)
    found: dict[str, str] = {}
    for canonical in SKILL_PATTERNS:
        in_section = skill_in_text(canonical, section_text)
        if canonical in _SECTION_ONLY:
            if in_section:
                found[normalize_skill(canonical)] = canonical
        elif in_section or skill_in_text(canonical, text):
            found[normalize_skill(canonical)] = canonical
    for token in parse_skills_section(skills_section):
        found.setdefault(normalize_skill(token), token)
    return list(found.values())[:80]


# ---------------------------------------------------------------- top level

def parse_resume(text: str) -> dict[str, Any]:
    """Deterministic extraction. Missing fields are '' / []."""
    header_lines, sections = split_sections(text)
    experience_all = parse_experience(sections.get("experience", []))
    internships = parse_experience(sections.get("internships", []))
    work = []
    for entry in experience_all:
        (internships if re.search(r"\bintern", f"{entry['title']} {entry['company']}", re.IGNORECASE) else work).append(entry)

    return {
        "name": extract_name(header_lines),
        "email": extract_email(text),
        "phone": extract_phone(text),
        "links": extract_links(text),
        "summary": " ".join(_clean(l) for l in sections.get("summary", []) if l.strip())[:1000],
        "education": parse_education(sections.get("education", [])),
        "skills": extract_skills(text, sections.get("skills", [])),
        "projects": parse_projects(sections.get("projects", [])),
        "experience": work,
        "internships": internships,
        "certifications": parse_certifications(sections.get("certifications", [])),
        "achievements": parse_achievements(sections.get("achievements", [])),
    }
