import { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  FolderGit2,
  Loader2,
  RefreshCw,
  RotateCcw,
  Search,
  SlidersHorizontal,
  Sparkles,
  Target,
} from 'lucide-react';
import {
  ApiError,
  fetchMatches,
  JobMatch,
  MatchesListResponse,
  MatchingWeights,
  RescoreResponse,
  triggerRescore,
  updateMatchWeights,
} from './lib/api';

interface MatchesPageProps {
  token: string;
}

const cardCls = 'rounded-2xl border border-slate-800 bg-[#11192e]/90 p-5 shadow-xl backdrop-blur';
const inputCls =
  'rounded-xl border border-slate-700/80 bg-[#0b1122] px-3 py-2 text-xs text-slate-100 placeholder-slate-500 outline-none transition focus:border-indigo-500';

const CLASS_STYLES: Record<string, string> = {
  Excellent: 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300',
  Good: 'border-blue-500/40 bg-blue-500/15 text-blue-300',
  Moderate: 'border-amber-500/40 bg-amber-500/15 text-amber-300',
  Low: 'border-rose-500/40 bg-rose-500/15 text-rose-300',
};

const WEIGHT_LABELS: { key: keyof MatchingWeights; label: string }[] = [
  { key: 'skills', label: 'Skills' },
  { key: 'experience', label: 'Experience & Semantic' },
  { key: 'education', label: 'Education' },
  { key: 'title', label: 'Title Relevance' },
  { key: 'location', label: 'Location & Work Mode' },
];

export default function MatchesPage({ token }: MatchesPageProps) {
  const [data, setData] = useState<MatchesListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [matchClass, setMatchClass] = useState('');
  const [minScore, setMinScore] = useState('');
  const [source, setSource] = useState('');
  const [location, setLocation] = useState('');
  const [search, setSearch] = useState('');
  const [sortBy, setSortBy] = useState('score_desc');
  const [offset, setOffset] = useState(0);
  const limit = 20;

  // Rescore state
  const [rescoring, setRescoring] = useState(false);
  const [rescoreResult, setRescoreResult] = useState<RescoreResponse | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  // Weights editor
  const [showWeights, setShowWeights] = useState(false);
  const [weights, setWeights] = useState<MatchingWeights>({
    skills: 35,
    experience: 25,
    education: 15,
    title: 15,
    location: 10,
  });
  const [savingWeights, setSavingWeights] = useState(false);
  const [weightsMsg, setWeightsMsg] = useState<string | null>(null);

  const loadMatches = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchMatches(token, {
        match_class: matchClass || undefined,
        min_score: minScore ? Number(minScore) : undefined,
        source: source || undefined,
        location: location.trim() || undefined,
        search: search.trim() || undefined,
        sort_by: sortBy,
        limit,
        offset,
      });
      setData(res);
      setWeights(res.weights);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load AI matches.');
    } finally {
      setLoading(false);
    }
  }, [token, matchClass, minScore, source, location, search, sortBy, offset]);

  useEffect(() => {
    void loadMatches();
  }, [loadMatches]);

  async function handleRescore(force = false) {
    setRescoring(true);
    setActionError(null);
    setRescoreResult(null);
    try {
      const res = await triggerRescore(token, { force });
      setRescoreResult(res);
      setOffset(0);
      await loadMatches();
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : 'Rescore failed.');
    } finally {
      setRescoring(false);
    }
  }

  const weightsTotal = Math.round(
    weights.skills + weights.experience + weights.education + weights.title + weights.location
  );

  async function handleSaveWeights() {
    if (weightsTotal !== 100) return;
    setSavingWeights(true);
    setActionError(null);
    setWeightsMsg(null);
    try {
      const res = await updateMatchWeights(token, weights);
      setWeights(res.weights);
      setWeightsMsg(`Weights saved. Rescored ${res.rescored} job(s).`);
      await loadMatches();
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : 'Could not update weights.');
    } finally {
      setSavingWeights(false);
    }
  }

  async function handleResetWeights() {
    setSavingWeights(true);
    setActionError(null);
    setWeightsMsg(null);
    try {
      const res = await updateMatchWeights(token, { reset: true });
      setWeights(res.weights);
      setWeightsMsg(`Weights reset to defaults (35/25/15/15/10). Rescored ${res.rescored} job(s).`);
      await loadMatches();
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : 'Could not reset weights.');
    } finally {
      setSavingWeights(false);
    }
  }

  return (
    <div className="w-full space-y-6 pb-10">
      {/* Header + Rescore + Weights Toggle */}
      <section className={cardCls}>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-indigo-400/30 bg-indigo-500/15 text-indigo-300">
              <Target className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-xl font-semibold text-white">AI Matches</h1>
              <p className="mt-0.5 text-xs text-slate-400">
                Jobs ranked 0–100 against your saved profile using rule-based matching + cached Gemini embeddings.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setShowWeights((v) => !v)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-800/80 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-700 cursor-pointer"
            >
              <SlidersHorizontal className="h-3.5 w-3.5" />
              {showWeights ? 'Hide weights' : 'Adjust weights'}
            </button>
            <button
              type="button"
              disabled={rescoring}
              onClick={() => void handleRescore(false)}
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-indigo-600 to-blue-600 px-4 py-2 text-xs font-medium text-white shadow-lg shadow-indigo-950/50 transition hover:from-indigo-500 hover:to-blue-500 disabled:opacity-60 cursor-pointer"
            >
              {rescoring ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
              {rescoring ? 'Scoring jobs...' : 'Rescore'}
            </button>
          </div>
        </div>

        {/* Rule-based fallback notice */}
        {data && (!data.gemini_configured || data.has_rule_based_only) && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-amber-500/35 bg-amber-500/10 px-3.5 py-2.5 text-xs text-amber-200">
            <AlertTriangle className="h-4 w-4 shrink-0 text-amber-400" />
            <span>
              {data.gemini_configured
                ? 'Some matches below are marked rule-based only (semantic scoring unavailable). Click Rescore to compute Gemini embeddings.'
                : 'rule-based only (semantic scoring unavailable) — set GEMINI_API_KEY in .env for hybrid semantic matching.'}
            </span>
          </div>
        )}

        {actionError && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-rose-500/40 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-200">
            <AlertCircle className="h-4 w-4 shrink-0 text-rose-400" />
            <span>{actionError}</span>
          </div>
        )}

        {rescoreResult && (
          <div className="mt-4 flex items-start gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3.5 py-2.5 text-xs text-emerald-200">
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
            <div>
              <p className="font-medium">
                Scored {rescoreResult.scored} job(s) ({rescoreResult.skipped_fresh} already up-to-date) &middot; Mode:{' '}
                {rescoreResult.scoring_mode === 'rule_based_only'
                  ? 'rule-based only (semantic scoring unavailable)'
                  : rescoreResult.scoring_mode}
              </p>
              <p className="mt-0.5 text-[11px] text-emerald-300/80">
                Embeddings cache: profile {rescoreResult.profile_embedding_cached ? 'reused' : 'computed'} &middot; jobs{' '}
                {rescoreResult.job_embeddings_cached} cached, {rescoreResult.job_embeddings_computed} newly computed.
              </p>
            </div>
          </div>
        )}

        {/* Weights Editor */}
        {showWeights && (
          <div className="mt-4 rounded-xl border border-slate-800 bg-[#0b1122] p-4 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-sm font-semibold text-white">Scoring Weights</h2>
                <p className="text-[11px] text-slate-400">Sliders must total exactly 100 before saving.</p>
              </div>
              <span
                className={`rounded-full border px-2.5 py-0.5 text-xs font-medium ${
                  weightsTotal === 100
                    ? 'border-emerald-500/35 bg-emerald-500/10 text-emerald-300'
                    : 'border-rose-500/40 bg-rose-500/10 text-rose-300'
                }`}
              >
                Total: {weightsTotal} / 100
              </span>
            </div>

            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
              {WEIGHT_LABELS.map(({ key, label }) => (
                <div key={key} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-slate-300">{label}</span>
                    <span className="font-mono font-semibold text-indigo-300">{weights[key]}</span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={100}
                    step={1}
                    value={weights[key]}
                    onChange={(e) => setWeights((prev) => ({ ...prev, [key]: Number(e.target.value) }))}
                    className="w-full accent-indigo-500"
                  />
                </div>
              ))}
            </div>

            {weightsMsg && <p className="text-xs text-emerald-300">{weightsMsg}</p>}

            <div className="flex flex-wrap items-center justify-end gap-2">
              <button
                type="button"
                disabled={savingWeights}
                onClick={() => void handleResetWeights()}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 px-3 py-1.5 text-xs text-slate-300 hover:bg-slate-800 cursor-pointer"
              >
                <RotateCcw className="h-3.5 w-3.5" /> Reset defaults
              </button>
              <button
                type="button"
                disabled={savingWeights || weightsTotal !== 100}
                onClick={() => void handleSaveWeights()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-indigo-500 disabled:opacity-40 cursor-pointer"
              >
                {savingWeights && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                Save &amp; Rescore
              </button>
            </div>
          </div>
        )}
      </section>

      {/* Filters & Ranked Cards */}
      <section className={cardCls}>
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-500" />
            <input
              type="text"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setOffset(0);
              }}
              placeholder="Search title or company..."
              className={`${inputCls} w-full pl-8`}
            />
          </div>
          <select
            value={matchClass}
            onChange={(e) => {
              setMatchClass(e.target.value);
              setOffset(0);
            }}
            className={inputCls}
          >
            <option value="">All classes</option>
            <option value="Excellent">Excellent (85+)</option>
            <option value="Good">Good (70–84)</option>
            <option value="Moderate">Moderate (55–69)</option>
            <option value="Low">Low (&lt;55)</option>
          </select>
          <input
            type="number"
            min={0}
            max={100}
            value={minScore}
            onChange={(e) => {
              setMinScore(e.target.value);
              setOffset(0);
            }}
            placeholder="Min score"
            className={`${inputCls} w-28`}
          />
          <select
            value={source}
            onChange={(e) => {
              setSource(e.target.value);
              setOffset(0);
            }}
            className={inputCls}
          >
            <option value="">All sources</option>
            <option value="greenhouse">Greenhouse</option>
            <option value="lever">Lever</option>
            <option value="ashby">Ashby</option>
            <option value="adzuna">Adzuna</option>
          </select>
          <input
            type="text"
            value={location}
            onChange={(e) => {
              setLocation(e.target.value);
              setOffset(0);
            }}
            placeholder="Location"
            className={`${inputCls} w-32`}
          />
          <select value={sortBy} onChange={(e) => setSortBy(e.target.value)} className={inputCls}>
            <option value="score_desc">Highest score</option>
            <option value="score_asc">Lowest score</option>
            <option value="recent">Most recent</option>
          </select>
        </div>

        <div className="mt-5">
          {loading ? (
            <div className="flex items-center justify-center gap-2 py-12 text-sm text-slate-400">
              <Loader2 className="h-5 w-5 animate-spin text-indigo-400" /> Loading matches...
            </div>
          ) : error ? (
            <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-6 text-center text-xs text-rose-200">
              <p>{error}</p>
              <button
                type="button"
                onClick={() => void loadMatches()}
                className="mt-3 inline-flex items-center gap-1.5 rounded-lg border border-rose-400/40 px-3 py-1.5 cursor-pointer"
              >
                <RefreshCw className="h-3.5 w-3.5" /> Retry
              </button>
            </div>
          ) : !data || data.items.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-700 bg-[#0b1122] p-8 text-center">
              <Target className="mx-auto mb-2 h-7 w-7 text-slate-500" />
              <p className="text-sm font-medium text-slate-200">No scored matches yet</p>
              <p className="mt-1 text-xs text-slate-400">
                Click <strong className="text-indigo-300">Rescore</strong> above to evaluate active discovered jobs against your profile.
              </p>
            </div>
          ) : (
            <div className="space-y-4">
              {data.items.map((m) => (
                <MatchCard key={m.id} match={m} />
              ))}

              <div className="flex items-center justify-between pt-2 text-xs text-slate-400">
                <span>
                  Showing {offset + 1}–{Math.min(offset + limit, data.total)} of {data.total}
                </span>
                <div className="flex gap-2">
                  <button
                    type="button"
                    disabled={offset === 0}
                    onClick={() => setOffset(Math.max(0, offset - limit))}
                    className="rounded-lg border border-slate-700 px-3 py-1 disabled:opacity-40 cursor-pointer"
                  >
                    Previous
                  </button>
                  <button
                    type="button"
                    disabled={offset + limit >= data.total}
                    onClick={() => setOffset(offset + limit)}
                    className="rounded-lg border border-slate-700 px-3 py-1 disabled:opacity-40 cursor-pointer"
                  >
                    Next
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}

function MatchCard({ match }: { match: JobMatch }) {
  const badgeCls = CLASS_STYLES[match.match_class] ?? CLASS_STYLES.Low;
  return (
    <div className="rounded-xl border border-slate-800 bg-[#0b1122] p-4 space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-sm font-semibold text-white">{match.title}</h3>
            <span className="rounded-full border border-slate-700 bg-slate-800 px-2 py-0.5 text-[10px] capitalize text-slate-300">
              {match.source}
            </span>
            {match.scoring_mode === 'rule_based_only' && (
              <span className="rounded-full border border-amber-500/35 bg-amber-500/10 px-2 py-0.5 text-[10px] text-amber-300">
                rule-based only (semantic scoring unavailable)
              </span>
            )}
          </div>
          <p className="mt-0.5 text-xs text-slate-400">
            {match.company_name}
            {match.location ? ` · ${match.location}` : ''}
            {match.work_mode ? ` · ${match.work_mode}` : ''}
            {match.salary_stipend ? ` · ${match.salary_stipend}` : ''}
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div className={`rounded-xl border px-3 py-1.5 text-center ${badgeCls}`}>
            <div className="text-base font-bold leading-none">{Math.round(match.overall_score)}</div>
            <div className="mt-0.5 text-[10px] font-medium">{match.match_class}</div>
          </div>
          <a
            href={match.application_url}
            target="_blank"
            rel="noopener noreferrer"
            className="rounded-lg border border-slate-700 p-2 text-slate-300 hover:border-indigo-500 hover:text-white"
            title="Open job posting"
          >
            <ExternalLink className="h-4 w-4" />
          </a>
        </div>
      </div>

      {/* Component Breakdown */}
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
        {[
          ['Skills', match.skills_score],
          ['Experience', match.experience_score],
          ['Education', match.education_score],
          ['Title', match.title_score],
          ['Location', match.location_score],
        ].map(([label, score]) => (
          <div key={label as string} className="rounded-lg border border-slate-800/80 bg-[#11192e]/60 p-2">
            <div className="flex items-center justify-between text-[10px] text-slate-400">
              <span>{label}</span>
              <span className="font-mono text-slate-200">{Math.round(score as number)}</span>
            </div>
            <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
              <div
                className="h-full rounded-full bg-indigo-500"
                style={{ width: `${Math.max(0, Math.min(100, score as number))}%` }}
              />
            </div>
          </div>
        ))}
      </div>

      {/* Why Recommended */}
      <p className="text-xs leading-relaxed text-slate-300">{match.why_recommended}</p>

      {/* Skills Pills */}
      {(match.matching_skills.length > 0 || match.missing_skills.length > 0) && (
        <div className="flex flex-wrap gap-1.5 text-[11px]">
          {match.matching_skills.map((s) => (
            <span key={s} className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-emerald-300">
              ✓ {s}
            </span>
          ))}
          {match.missing_skills.slice(0, 8).map((s) => (
            <span key={s} className="rounded-full border border-slate-700 bg-slate-800/70 px-2 py-0.5 text-slate-400">
              Missing: {s}
            </span>
          ))}
        </div>
      )}

      {/* Relevant Projects from Profile */}
      {match.relevant_projects.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 text-[11px] text-indigo-200">
          <FolderGit2 className="h-3.5 w-3.5 text-indigo-400" />
          <span className="text-slate-400">Relevant profile projects:</span>
          {match.relevant_projects.map((p) => (
            <span key={p.name} className="rounded-md border border-indigo-500/30 bg-indigo-500/10 px-2 py-0.5">
              {p.name}
            </span>
          ))}
        </div>
      )}

      {/* Eligibility Warnings */}
      {match.eligibility_concerns.length > 0 && (
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-[11px] text-amber-200 space-y-0.5">
          {match.eligibility_concerns.map((c, idx) => (
            <div key={idx} className="flex items-start gap-1.5">
              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
              <span>{c}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
