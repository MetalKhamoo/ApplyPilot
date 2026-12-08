import { FormEvent, useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  Briefcase,
  Building2,
  CheckCircle2,
  Clock,
  ExternalLink,
  Filter,
  Loader2,
  Radar,
  RefreshCw,
  Search,
  ShieldOff,
  Sparkles,
  X,
} from 'lucide-react';
import {
  ApiError,
  DiscoverResponse,
  fetchJobDetail,
  fetchJobs,
  JobDetail,
  JobsListResponse,
  JobSummary,
  SourceStatus,
  triggerDiscovery,
} from './lib/api';

interface DiscoverPageProps {
  token: string;
  onNavigateCompanies: () => void;
}

const cardCls = 'rounded-2xl border border-slate-800 bg-[#11192e]/90 p-5 shadow-xl backdrop-blur';
const inputCls =
  'rounded-xl border border-slate-700/80 bg-[#0b1122] px-3 py-2 text-xs text-slate-100 placeholder-slate-500 outline-none transition focus:border-indigo-500';

export default function DiscoverPage({ token, onNavigateCompanies }: DiscoverPageProps) {
  const [data, setData] = useState<JobsListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [relevantOnly, setRelevantOnly] = useState(false);
  const [search, setSearch] = useState('');
  const [source, setSource] = useState('');
  const [workMode, setWorkMode] = useState('');
  const [location, setLocation] = useState('');
  const [freshnessDays, setFreshnessDays] = useState<string>('');
  const [offset, setOffset] = useState(0);
  const limit = 20;

  // Discovery run state
  const [discovering, setDiscovering] = useState(false);
  const [discoverQuery, setDiscoverQuery] = useState('');
  const [discoverLocation, setDiscoverLocation] = useState('');
  const [discoverResult, setDiscoverResult] = useState<DiscoverResponse | null>(null);
  const [discoverError, setDiscoverError] = useState<string | null>(null);

  // Job detail drawer
  const [selectedJob, setSelectedJob] = useState<JobDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const loadJobs = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchJobs(token, {
        source: source || undefined,
        work_mode: workMode || undefined,
        location: location.trim() || undefined,
        search: search.trim() || undefined,
        freshness_days: freshnessDays ? Number(freshnessDays) : undefined,
        relevant_only: relevantOnly,
        limit,
        offset,
      });
      setData(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load discovered jobs.');
    } finally {
      setLoading(false);
    }
  }, [token, source, workMode, location, search, freshnessDays, relevantOnly, offset]);

  useEffect(() => {
    void loadJobs();
  }, [loadJobs]);

  async function handleDiscover(e: FormEvent) {
    e.preventDefault();
    setDiscovering(true);
    setDiscoverError(null);
    setDiscoverResult(null);
    try {
      const res = await triggerDiscovery(token, {
        query: discoverQuery.trim() || undefined,
        location: discoverLocation.trim() || undefined,
      });
      setDiscoverResult(res);
      setOffset(0);
      await loadJobs();
    } catch (err) {
      setDiscoverError(err instanceof ApiError ? err.message : 'Discovery run failed.');
    } finally {
      setDiscovering(false);
    }
  }

  async function openDetail(job: JobSummary) {
    setDetailLoading(true);
    try {
      const detail = await fetchJobDetail(token, job.id);
      setSelectedJob(detail);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not load job details.');
    } finally {
      setDetailLoading(false);
    }
  }

  return (
    <div className="w-full space-y-6 pb-10">
      {/* Header + Run Discovery */}
      <section className={cardCls}>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-indigo-400/30 bg-indigo-500/15 text-indigo-300">
              <Radar className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-xl font-semibold text-white">Discover Jobs</h1>
              <p className="mt-0.5 text-xs text-slate-400">
                Fetch real postings from watched Greenhouse, Lever, and Ashby boards plus Adzuna. Descriptions are sanitized as untrusted data.
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onNavigateCompanies}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-800/80 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-700 cursor-pointer"
          >
            <Building2 className="h-3.5 w-3.5" /> Manage Watchlist
          </button>
        </div>

        <form onSubmit={handleDiscover} className="mt-4 flex flex-wrap items-center gap-3">
          <input
            type="text"
            value={discoverQuery}
            onChange={(e) => setDiscoverQuery(e.target.value)}
            placeholder="Optional Adzuna query (e.g. software engineer intern)"
            className={`${inputCls} min-w-[230px] flex-1`}
          />
          <input
            type="text"
            value={discoverLocation}
            onChange={(e) => setDiscoverLocation(e.target.value)}
            placeholder="Optional Adzuna location (e.g. Mumbai)"
            className={`${inputCls} w-52`}
          />
          <button
            type="submit"
            disabled={discovering}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-indigo-600 to-blue-600 px-4 py-2 text-xs font-medium text-white shadow-lg shadow-indigo-950/50 transition hover:from-indigo-500 hover:to-blue-500 disabled:opacity-60 cursor-pointer"
          >
            {discovering ? <Loader2 className="h-4 w-4 animate-spin" /> : <Radar className="h-4 w-4" />}
            {discovering ? 'Running discovery...' : 'Run discovery'}
          </button>
        </form>

        {discoverError && (
          <div className="mt-4 flex items-start gap-2 rounded-xl border border-rose-500/40 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-200">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
            <span>{discoverError}</span>
          </div>
        )}

        {discoverResult && (
          <div className="mt-4 space-y-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3.5 text-xs text-emerald-200">
            <div className="flex items-center gap-2 font-medium">
              <CheckCircle2 className="h-4 w-4 text-emerald-400" />
              <span>
                Discovery complete: {discoverResult.total_new} new, {discoverResult.total_updated} updated,{' '}
                {discoverResult.total_duplicates} cross-source duplicates flagged, {discoverResult.total_expired} expired.
              </span>
            </div>
            <div className="grid gap-1.5 sm:grid-cols-2">
              {discoverResult.source_results.map((sr) => (
                <div key={sr.source} className="rounded-lg bg-[#0b1122]/70 px-2.5 py-1.5 text-[11px] text-slate-300">
                  <span className="font-semibold capitalize text-white">{sr.source}</span> ({sr.status}): {sr.message}
                </div>
              ))}
            </div>
          </div>
        )}
      </section>

      {/* Source Status Panel */}
      {data && (
        <section className={cardCls}>
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Source Connectors &amp; Reliability</h2>
            <span className="text-[11px] text-slate-400">
              {data.sources.filter((s) => s.status === 'active').length} active &middot;{' '}
              {data.sources.filter((s) => s.status === 'not_configured').length} not configured &middot;{' '}
              {data.sources.filter((s) => s.status === 'unavailable').length} disabled
            </span>
          </div>
          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
            {data.sources.map((s) => (
              <SourceCard key={s.source_name} source={s} />
            ))}
          </div>
        </section>
      )}

      {/* Filters & Relevance Toggle */}
      <section className={cardCls}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Filter className="h-4 w-4 text-indigo-400" />
            <div className="inline-flex rounded-lg border border-slate-800 bg-[#0b1122] p-0.5 text-xs">
              <button
                type="button"
                onClick={() => {
                  setRelevantOnly(false);
                  setOffset(0);
                }}
                className={`rounded-md px-3 py-1 font-medium transition cursor-pointer ${
                  !relevantOnly ? 'bg-indigo-600/90 text-white' : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                All jobs
              </button>
              <button
                type="button"
                onClick={() => {
                  setRelevantOnly(true);
                  setOffset(0);
                }}
                className={`inline-flex items-center gap-1 rounded-md px-3 py-1 font-medium transition cursor-pointer ${
                  relevantOnly ? 'bg-indigo-600/90 text-white' : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                <Sparkles className="h-3 w-3" /> Relevant only
              </button>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-500" />
              <input
                type="text"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setOffset(0);
                }}
                placeholder="Search title, company..."
                className={`${inputCls} w-48 pl-8`}
              />
            </div>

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

            <select
              value={workMode}
              onChange={(e) => {
                setWorkMode(e.target.value);
                setOffset(0);
              }}
              className={inputCls}
            >
              <option value="">Any work mode</option>
              <option value="remote">Remote</option>
              <option value="hybrid">Hybrid</option>
              <option value="onsite">Onsite</option>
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

            <select
              value={freshnessDays}
              onChange={(e) => {
                setFreshnessDays(e.target.value);
                setOffset(0);
              }}
              className={inputCls}
            >
              <option value="">Any age</option>
              <option value="1">Last 24h</option>
              <option value="7">Last 7 days</option>
              <option value="14">Last 14 days</option>
              <option value="30">Last 30 days</option>
            </select>
          </div>
        </div>

        {/* Jobs List */}
        <div className="mt-5">
          {loading ? (
            <div className="flex items-center justify-center gap-2 py-12 text-sm text-slate-400">
              <Loader2 className="h-5 w-5 animate-spin text-indigo-400" />
              Loading jobs...
            </div>
          ) : error ? (
            <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-5 text-center text-xs text-rose-200">
              <p>{error}</p>
              <button
                type="button"
                onClick={() => void loadJobs()}
                className="mt-3 inline-flex items-center gap-1.5 rounded-lg border border-rose-400/40 px-3 py-1.5 text-rose-100 hover:bg-rose-500/20 cursor-pointer"
              >
                <RefreshCw className="h-3.5 w-3.5" /> Retry
              </button>
            </div>
          ) : !data || data.items.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-700 bg-[#0b1122] p-8 text-center">
              <Briefcase className="mx-auto mb-2 h-7 w-7 text-slate-500" />
              <p className="text-sm font-medium text-slate-200">No jobs found</p>
              <p className="mt-1 text-xs text-slate-400">
                Add companies on the Companies page (Greenhouse, Lever, Ashby) or configure Adzuna in .env, then click Run discovery.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {data.items.map((job) => (
                <div
                  key={job.id}
                  onClick={() => void openDetail(job)}
                  className="rounded-xl border border-slate-800 bg-[#0b1122] p-4 transition hover:border-indigo-500/50 cursor-pointer"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <h3 className="text-sm font-semibold text-white">{job.title}</h3>
                      <p className="mt-0.5 text-xs text-slate-400">
                        {job.company_name}
                        {job.location ? ` · ${job.location}` : ''}
                        {job.work_mode ? ` · ${job.work_mode}` : ''}
                      </p>
                    </div>
                    <div className="flex items-center gap-1.5 text-[11px]">
                      {job.match_score !== null && (
                        <span
                          className={`rounded-full border px-2 py-0.5 font-semibold ${
                            job.match_class === 'Excellent'
                              ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300'
                              : job.match_class === 'Good'
                                ? 'border-blue-500/40 bg-blue-500/15 text-blue-300'
                                : job.match_class === 'Moderate'
                                  ? 'border-amber-500/40 bg-amber-500/15 text-amber-300'
                                  : 'border-rose-500/40 bg-rose-500/15 text-rose-300'
                          }`}
                        >
                          {Math.round(job.match_score)} · {job.match_class}
                        </span>
                      )}
                      {job.is_relevant && (
                        <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-emerald-300">
                          Relevant
                        </span>
                      )}
                      <span className="rounded-full border border-slate-700 bg-slate-800 px-2 py-0.5 capitalize text-slate-300">
                        {job.source}
                      </span>
                    </div>
                  </div>

                  <div className="mt-2.5 flex flex-wrap items-center gap-2 text-[11px] text-slate-400">
                    {job.employment_type && <span>{job.employment_type}</span>}
                    {job.salary_stipend && <span className="text-emerald-300">{job.salary_stipend}</span>}
                    {job.date_posted && (
                      <span className="inline-flex items-center gap-1">
                        <Clock className="h-3 w-3" /> Posted {new Date(job.date_posted).toLocaleDateString()}
                      </span>
                    )}
                  </div>

                  {job.required_skills.length > 0 && (
                    <div className="mt-2.5 flex flex-wrap gap-1.5">
                      {job.required_skills.slice(0, 8).map((s) => (
                        <span
                          key={s}
                          className="rounded-full border border-indigo-500/25 bg-indigo-500/10 px-2 py-0.5 text-[11px] text-indigo-200"
                        >
                          {s}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              ))}

              {/* Pagination */}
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

      {/* Job Detail Modal */}
      {(selectedJob || detailLoading) && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
          <div className="max-h-[85vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-slate-700 bg-[#11192e] p-6 shadow-2xl">
            {detailLoading || !selectedJob ? (
              <div className="flex items-center justify-center gap-2 py-12 text-sm text-slate-300">
                <Loader2 className="h-5 w-5 animate-spin text-indigo-400" /> Loading job details...
              </div>
            ) : (
              <div className="space-y-4">
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <h2 className="text-lg font-semibold text-white">{selectedJob.title}</h2>
                    <p className="mt-0.5 text-xs text-slate-400">
                      {selectedJob.company_name}
                      {selectedJob.location ? ` · ${selectedJob.location}` : ''}
                      {selectedJob.work_mode ? ` · ${selectedJob.work_mode}` : ''}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setSelectedJob(null)}
                    className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-white cursor-pointer"
                  >
                    <X className="h-5 w-5" />
                  </button>
                </div>

                <div className="flex flex-wrap gap-2 text-xs">
                  <span className="rounded-full border border-slate-700 bg-slate-800 px-2.5 py-0.5 capitalize text-slate-200">
                    Source: {selectedJob.source}
                  </span>
                  {selectedJob.employment_type && (
                    <span className="rounded-full border border-slate-700 bg-slate-800 px-2.5 py-0.5 text-slate-200">
                      {selectedJob.employment_type}
                    </span>
                  )}
                  {selectedJob.salary_stipend && (
                    <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-emerald-300">
                      {selectedJob.salary_stipend}
                    </span>
                  )}
                  <a
                    href={selectedJob.application_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="ml-auto inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1 text-xs font-medium text-white hover:bg-indigo-500"
                  >
                    Open posting <ExternalLink className="h-3.5 w-3.5" />
                  </a>
                </div>

                {(selectedJob.required_skills.length > 0 || selectedJob.preferred_skills.length > 0) && (
                  <div className="space-y-2 rounded-xl border border-slate-800 bg-[#0b1122] p-3 text-xs">
                    {selectedJob.required_skills.length > 0 && (
                      <div>
                        <span className="text-slate-400">Extracted skills: </span>
                        <span className="text-indigo-200">{selectedJob.required_skills.join(', ')}</span>
                      </div>
                    )}
                    {selectedJob.preferred_skills.length > 0 && (
                      <div>
                        <span className="text-slate-400">Preferred skills: </span>
                        <span className="text-slate-300">{selectedJob.preferred_skills.join(', ')}</span>
                      </div>
                    )}
                  </div>
                )}

                <div className="rounded-xl border border-slate-800 bg-[#0b1122] p-4">
                  <p className="mb-2 text-[11px] font-medium uppercase tracking-wider text-slate-500">
                    Sanitized Job Description (untrusted text)
                  </p>
                  <pre className="whitespace-pre-wrap font-sans text-xs leading-relaxed text-slate-200">
                    {selectedJob.description || 'No description provided by source.'}
                  </pre>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function SourceCard({ source }: { source: SourceStatus }) {
  const badge =
    source.status === 'active'
      ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
      : source.status === 'not_configured'
        ? 'border-amber-500/30 bg-amber-500/10 text-amber-300'
        : 'border-slate-700 bg-slate-800/80 text-slate-400';

  return (
    <div className="rounded-xl border border-slate-800 bg-[#0b1122] p-3 text-xs">
      <div className="flex items-center justify-between gap-2">
        <span className="font-semibold text-slate-100">{source.display_name}</span>
        <span className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] ${badge}`}>
          {source.status === 'unavailable' && <ShieldOff className="h-2.5 w-2.5" />}
          {source.status.replace('_', ' ')}
        </span>
      </div>
      <p className="mt-1.5 line-clamp-2 text-[11px] text-slate-400">{source.reason}</p>
      {source.total_runs > 0 && (
        <p className="mt-1.5 text-[10px] text-slate-500">
          Runs: {source.success_runs}/{source.total_runs} ok ({Math.round(source.reliability_score * 100)}%)
        </p>
      )}
    </div>
  );
}
