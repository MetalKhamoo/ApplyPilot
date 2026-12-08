import { FormEvent, useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  Building2,
  CheckCircle2,
  ExternalLink,
  Loader2,
  Plus,
  RefreshCw,
  Trash2,
} from 'lucide-react';
import {
  addWatchlistCompany,
  ApiError,
  fetchWatchlistCompanies,
  removeWatchlistCompany,
  WatchlistCompany,
} from './lib/api';

interface CompaniesPageProps {
  token: string;
}

const CATEGORIES = [
  { value: 'product', label: 'Product' },
  { value: 'it_services', label: 'IT Services' },
  { value: 'startup', label: 'Startup' },
  { value: 'fintech', label: 'Fintech' },
  { value: 'saas', label: 'SaaS' },
  { value: 'consulting', label: 'Consulting' },
  { value: 'other', label: 'Other' },
];

const cardCls = 'rounded-2xl border border-slate-800 bg-[#11192e]/90 p-5 shadow-xl backdrop-blur';
const inputCls =
  'w-full rounded-xl border border-slate-700/80 bg-[#0b1122] px-3 py-2 text-xs text-slate-100 placeholder-slate-500 outline-none transition focus:border-indigo-500';

export default function CompaniesPage({ token }: CompaniesPageProps) {
  const [companies, setCompanies] = useState<WatchlistCompany[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const [name, setName] = useState('');
  const [source, setSource] = useState<'greenhouse' | 'lever' | 'ashby'>('greenhouse');
  const [boardSlug, setBoardSlug] = useState('');
  const [category, setCategory] = useState('product');
  const [careersUrl, setCareersUrl] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setCompanies(await fetchWatchlistCompanies(token));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load watched companies.');
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleAdd(e: FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    setSuccess(null);
    try {
      const created = await addWatchlistCompany(token, {
        name: name.trim(),
        source,
        board_slug: boardSlug.trim(),
        category,
        careers_url: careersUrl.trim() || undefined,
      });
      setName('');
      setBoardSlug('');
      setCareersUrl('');
      setSuccess(`Added ${created.name} (${created.source}/${created.board_slug}) to your watchlist.`);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not add company to watchlist.');
    } finally {
      setSubmitting(false);
    }
  }

  async function handleRemove(id: string, companyName: string) {
    setError(null);
    setSuccess(null);
    try {
      await removeWatchlistCompany(token, id);
      setCompanies((prev) => prev.filter((c) => c.id !== id));
      setSuccess(`Removed ${companyName} from your watchlist.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not remove company.');
    }
  }

  return (
    <div className="w-full space-y-6 pb-10">
      <section className={cardCls}>
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-indigo-400/30 bg-indigo-500/15 text-indigo-300">
            <Building2 className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-xl font-semibold text-white">Company Watchlist</h1>
            <p className="mt-0.5 text-xs text-slate-400">
              Add companies hosted on Greenhouse, Lever, or Ashby using their public board slug. Run discovery on the Discover Jobs page to pull their openings.
            </p>
          </div>
        </div>

        <form onSubmit={handleAdd} className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <input
            type="text"
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Company name (e.g. Stripe)"
            className={inputCls}
          />
          <select
            value={source}
            onChange={(e) => setSource(e.target.value as 'greenhouse' | 'lever' | 'ashby')}
            className={inputCls}
          >
            <option value="greenhouse">Greenhouse</option>
            <option value="lever">Lever</option>
            <option value="ashby">Ashby</option>
          </select>
          <input
            type="text"
            required
            value={boardSlug}
            onChange={(e) => setBoardSlug(e.target.value)}
            placeholder="Board slug (e.g. stripe)"
            className={inputCls}
          />
          <select value={category} onChange={(e) => setCategory(e.target.value)} className={inputCls}>
            {CATEGORIES.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </select>
          <div className="flex gap-2">
            <input
              type="url"
              value={careersUrl}
              onChange={(e) => setCareersUrl(e.target.value)}
              placeholder="Careers URL (optional)"
              className={inputCls}
            />
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex shrink-0 items-center gap-1 rounded-xl bg-gradient-to-r from-indigo-600 to-blue-600 px-3.5 py-2 text-xs font-medium text-white hover:from-indigo-500 hover:to-blue-500 disabled:opacity-60 cursor-pointer"
            >
              {submitting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Plus className="h-3.5 w-3.5" />}
              Add
            </button>
          </div>
        </form>

        {error && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-rose-500/40 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-200">
            <AlertCircle className="h-4 w-4 text-rose-400" /> {error}
          </div>
        )}
        {success && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3.5 py-2.5 text-xs text-emerald-200">
            <CheckCircle2 className="h-4 w-4 text-emerald-400" /> {success}
          </div>
        )}
      </section>

      <section className={cardCls}>
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-white">Watched Companies ({companies.length})</h2>
          <button
            type="button"
            onClick={() => void load()}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1 text-xs text-slate-300 hover:bg-slate-800 cursor-pointer"
          >
            <RefreshCw className="h-3 w-3" /> Refresh
          </button>
        </div>

        {loading ? (
          <div className="flex items-center justify-center gap-2 py-10 text-sm text-slate-400">
            <Loader2 className="h-5 w-5 animate-spin text-indigo-400" /> Loading watchlist...
          </div>
        ) : companies.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-700 bg-[#0b1122] p-8 text-center text-xs text-slate-400">
            No watched companies yet. Add a company above using its Greenhouse, Lever, or Ashby board slug.
          </div>
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {companies.map((c) => (
              <div key={c.id} className="rounded-xl border border-slate-800 bg-[#0b1122] p-4 space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-sm font-semibold text-white">{c.name}</h3>
                      <span className="rounded-full border border-indigo-500/30 bg-indigo-500/10 px-2 py-0.5 text-[10px] capitalize text-indigo-200">
                        {c.category.replace('_', ' ')}
                      </span>
                      <span className="rounded-full border border-slate-700 bg-slate-800 px-2 py-0.5 text-[10px] text-slate-300">
                        {c.source}/{c.board_slug}
                      </span>
                    </div>
                    <p className="mt-1 text-[11px] text-slate-400">
                      {c.active_jobs_count} active opening(s)
                      {c.new_jobs_since_last_check > 0 && (
                        <span className="ml-2 rounded-full bg-emerald-500/15 px-2 py-0.5 text-emerald-300">
                          +{c.new_jobs_since_last_check} new since last check
                        </span>
                      )}
                    </p>
                  </div>
                  <div className="flex items-center gap-1">
                    {c.careers_url && (
                      <a
                        href={c.careers_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-indigo-300"
                        title="Open careers page"
                      >
                        <ExternalLink className="h-4 w-4" />
                      </a>
                    )}
                    <button
                      type="button"
                      onClick={() => void handleRemove(c.id, c.name)}
                      className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-rose-400 cursor-pointer"
                      title="Remove from watchlist"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>

                {c.latest_jobs.length > 0 && (
                  <div className="space-y-1.5 border-t border-slate-800 pt-2.5">
                    <p className="text-[10px] font-medium uppercase tracking-wider text-slate-500">
                      Latest openings
                    </p>
                    {c.latest_jobs.map((job) => (
                      <a
                        key={job.id}
                        href={job.application_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="flex items-center justify-between gap-2 rounded-lg px-2 py-1 text-xs text-slate-300 hover:bg-slate-800/70 hover:text-white"
                      >
                        <span className="truncate">{job.title}</span>
                        <span className="shrink-0 text-[10px] text-slate-500">{job.location || ''}</span>
                      </a>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
