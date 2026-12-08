import { FormEvent, useEffect, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  KeyRound,
  Loader2,
  LogOut,
  Mail,
  ShieldCheck,
  Sparkles,
  User as UserIcon,
} from 'lucide-react';
import {
  ApiError,
  fetchCurrentUser,
  fetchHealth,
  HealthResponse,
  loginUser,
  registerUser,
  User,
} from './lib/api';
import ProfilePage from './ProfilePage';
import DiscoverPage from './DiscoverPage';
import CompaniesPage from './CompaniesPage';
import MatchesPage from './MatchesPage';

const TOKEN_STORAGE_KEY = 'applypilot_access_token';

type AuthMode = 'login' | 'register';

export default function App() {
  const [mode, setMode] = useState<AuthMode>('login');
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');

  const [token, setToken] = useState<string | null>(() => localStorage.getItem(TOKEN_STORAGE_KEY));
  const [user, setUser] = useState<User | null>(null);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [view, setView] = useState<'home' | 'profile' | 'discover' | 'matches' | 'companies'>('home');

  const [isInitializing, setIsInitializing] = useState<boolean>(Boolean(token));
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  useEffect(() => {
    fetchHealth()
      .then(setHealth)
      .catch(() => setHealth(null));
  }, []);

  useEffect(() => {
    if (!token) {
      setIsInitializing(false);
      setUser(null);
      return;
    }

    let cancelled = false;
    setIsInitializing(true);
    fetchCurrentUser(token)
      .then((currentUser) => {
        if (!cancelled) {
          setUser(currentUser);
          setErrorMessage(null);
        }
      })
      .catch(() => {
        if (!cancelled) {
          localStorage.removeItem(TOKEN_STORAGE_KEY);
          setToken(null);
          setUser(null);
        }
      })
      .finally(() => {
        if (!cancelled) {
          setIsInitializing(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [token]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setErrorMessage(null);
    setStatusMessage(null);
    setIsSubmitting(true);

    try {
      const response =
        mode === 'register'
          ? await registerUser({
              email: email.trim(),
              password,
              full_name: fullName.trim(),
            })
          : await loginUser({
              email: email.trim(),
              password,
            });

      localStorage.setItem(TOKEN_STORAGE_KEY, response.access_token);
      setToken(response.access_token);
      setUser(response.user);
      setPassword('');
      setStatusMessage(
        mode === 'register'
          ? 'Account created and authenticated.'
          : 'Signed in successfully.'
      );
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMessage(err.message);
      } else {
        setErrorMessage('Unable to reach the ApplyPilot API server.');
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  function handleLogout() {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    setToken(null);
    setUser(null);
    setView('home');
    setStatusMessage('Signed out.');
    setErrorMessage(null);
  }

  function switchMode(nextMode: AuthMode) {
    setMode(nextMode);
    setErrorMessage(null);
    setStatusMessage(null);
  }

  return (
    <div className="min-h-screen bg-[#0b1020] text-slate-100 flex flex-col justify-between relative overflow-hidden">
      {/* Subtle navy/purple radial glow */}
      <div className="pointer-events-none fixed inset-0 overflow-hidden">
        <div className="absolute -top-40 -left-32 h-96 w-96 rounded-full bg-indigo-600/15 blur-3xl" />
        <div className="absolute bottom-0 right-0 h-96 w-96 rounded-full bg-blue-600/10 blur-3xl" />
      </div>

      <header className="relative z-10 border-b border-slate-800/80 bg-[#0f172a]/70 backdrop-blur-md">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-4 sm:px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-500/20 border border-indigo-400/30 text-indigo-300">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <span className="text-lg font-semibold tracking-tight text-white">ApplyPilot</span>
              <span className="ml-2 rounded-full border border-indigo-400/30 bg-indigo-500/10 px-2 py-0.5 text-[11px] font-medium text-indigo-300">
                Phase 4
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3 text-xs text-slate-400">
            {user && (
              <nav className="flex items-center gap-1 rounded-lg border border-slate-800 bg-[#0b1122] p-0.5">
                {(
                  [
                    ['home', 'Home'],
                    ['profile', 'Profile'],
                    ['discover', 'Discover Jobs'],
                    ['matches', 'AI Matches'],
                    ['companies', 'Companies'],
                  ] as const
                ).map(([item, label]) => (
                  <button
                    key={item}
                    type="button"
                    onClick={() => setView(item)}
                    className={`rounded-md px-3 py-1.5 text-xs font-medium transition cursor-pointer ${
                      view === item ? 'bg-indigo-600/90 text-white' : 'text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </nav>
            )}
            {health ? (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 text-emerald-300">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                API Connected
              </span>
            ) : (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-1 text-amber-300">
                <span className="h-1.5 w-1.5 rounded-full bg-amber-400" />
                API Offline
              </span>
            )}
          </div>
        </div>
      </header>

      <main
        className={`relative z-10 mx-auto flex w-full max-w-5xl flex-1 justify-center px-4 py-10 sm:px-6 ${
          user && view !== 'home' ? 'items-start' : 'items-center'
        }`}
      >
        {isInitializing ? (
          <div className="flex flex-col items-center gap-3 rounded-2xl border border-slate-800 bg-[#11192e]/90 p-8 shadow-2xl">
            <Loader2 className="h-7 w-7 animate-spin text-indigo-400" />
            <p className="text-sm text-slate-300">Verifying session...</p>
          </div>
        ) : user && view === 'profile' && token ? (
          <ProfilePage token={token} />
        ) : user && view === 'discover' && token ? (
          <DiscoverPage token={token} onNavigateCompanies={() => setView('companies')} />
        ) : user && view === 'matches' && token ? (
          <MatchesPage token={token} />
        ) : user && view === 'companies' && token ? (
          <CompaniesPage token={token} />
        ) : user ? (
          <section className="w-full max-w-lg rounded-2xl border border-slate-800 bg-[#11192e]/90 p-6 sm:p-8 shadow-2xl backdrop-blur">
            <div className="flex items-start justify-between gap-4">
              <div className="flex items-center gap-3">
                <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-indigo-500/20 border border-indigo-400/30 text-indigo-300">
                  <ShieldCheck className="h-6 w-6" />
                </div>
                <div>
                  <h1 className="text-xl font-semibold text-white">Authenticated Session</h1>
                  <p className="text-sm text-slate-400">Protected endpoint /api/auth/me verified</p>
                </div>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-2 text-xs font-medium text-slate-200 transition hover:border-slate-600 hover:bg-slate-700/80 cursor-pointer"
              >
                <LogOut className="h-3.5 w-3.5" />
                Sign out
              </button>
            </div>

            {statusMessage && (
              <div className="mt-5 flex items-center gap-2 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3.5 py-2.5 text-sm text-emerald-300">
                <CheckCircle2 className="h-4 w-4 shrink-0" />
                <span>{statusMessage}</span>
              </div>
            )}

            <div className="mt-6 space-y-3 rounded-xl border border-slate-800 bg-[#0b1122] p-4 text-sm">
              <div className="flex items-center justify-between gap-4">
                <span className="text-slate-400">Name</span>
                <span className="font-medium text-slate-100">{user.full_name}</span>
              </div>
              <div className="flex items-center justify-between gap-4">
                <span className="text-slate-400">Email</span>
                <span className="font-medium text-slate-100">{user.email}</span>
              </div>
              <div className="flex items-center justify-between gap-4">
                <span className="text-slate-400">User ID</span>
                <span className="font-mono text-xs text-slate-300">{user.id}</span>
              </div>
              <div className="flex items-center justify-between gap-4">
                <span className="text-slate-400">Gemini API</span>
                <span className="text-xs font-medium text-amber-300">
                  {health?.gemini_configured ? 'Configured' : 'Not configured'}
                </span>
              </div>
            </div>

            <p className="mt-5 text-xs leading-relaxed text-slate-400">
              Authentication, resume upload, editable profile, job discovery connectors, and company
              watchlist are active. Matching and tailoring will be added in upcoming phases.
            </p>
            <div className="mt-4 grid grid-cols-2 gap-2.5">
              <button
                type="button"
                onClick={() => setView('profile')}
                className="rounded-xl bg-gradient-to-r from-indigo-600 to-blue-600 px-4 py-2.5 text-sm font-medium text-white transition hover:from-indigo-500 hover:to-blue-500 cursor-pointer"
              >
                Open profile
              </button>
              <button
                type="button"
                onClick={() => setView('discover')}
                className="rounded-xl border border-indigo-400/40 bg-indigo-500/15 px-4 py-2.5 text-sm font-medium text-indigo-200 transition hover:bg-indigo-500/25 cursor-pointer"
              >
                Discover jobs
              </button>
            </div>
          </section>
        ) : (
          <section className="w-full max-w-md rounded-2xl border border-slate-800 bg-[#11192e]/90 p-6 sm:p-8 shadow-2xl backdrop-blur">
            <div className="mb-6">
              <h1 className="text-2xl font-semibold tracking-tight text-white">
                {mode === 'login' ? 'Sign in to ApplyPilot' : 'Create your account'}
              </h1>
              <p className="mt-1.5 text-sm text-slate-400">
                {mode === 'login'
                  ? 'Access your personal job discovery and application workspace.'
                  : 'Set up your private ApplyPilot workspace backed by PostgreSQL.'}
              </p>
            </div>

            <div className="mb-6 grid grid-cols-2 rounded-xl border border-slate-800 bg-[#0b1122] p-1">
              <button
                type="button"
                onClick={() => switchMode('login')}
                className={`rounded-lg py-2 text-sm font-medium transition cursor-pointer ${
                  mode === 'login'
                    ? 'bg-indigo-600/90 text-white shadow'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                Sign in
              </button>
              <button
                type="button"
                onClick={() => switchMode('register')}
                className={`rounded-lg py-2 text-sm font-medium transition cursor-pointer ${
                  mode === 'register'
                    ? 'bg-indigo-600/90 text-white shadow'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                Register
              </button>
            </div>

            {errorMessage && (
              <div className="mb-4 flex items-start gap-2 rounded-lg border border-rose-500/40 bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-300">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{errorMessage}</span>
              </div>
            )}

            {statusMessage && (
              <div className="mb-4 flex items-center gap-2 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3.5 py-2.5 text-sm text-emerald-300">
                <CheckCircle2 className="h-4 w-4 shrink-0" />
                <span>{statusMessage}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              {mode === 'register' && (
                <div>
                  <label htmlFor="full-name" className="mb-1.5 block text-xs font-medium text-slate-300">
                    Full name
                  </label>
                  <div className="relative">
                    <UserIcon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                    <input
                      id="full-name"
                      type="text"
                      required
                      minLength={2}
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      placeholder="Aarav Sharma"
                      className="w-full rounded-xl border border-slate-700/80 bg-[#0b1122] py-2.5 pl-10 pr-3.5 text-sm text-slate-100 placeholder-slate-500 outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20"
                    />
                  </div>
                </div>
              )}

              <div>
                <label htmlFor="email" className="mb-1.5 block text-xs font-medium text-slate-300">
                  Email address
                </label>
                <div className="relative">
                  <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                  <input
                    id="email"
                    type="email"
                    required
                    autoComplete="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="you@example.com"
                    className="w-full rounded-xl border border-slate-700/80 bg-[#0b1122] py-2.5 pl-10 pr-3.5 text-sm text-slate-100 placeholder-slate-500 outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="password" className="mb-1.5 block text-xs font-medium text-slate-300">
                  Password
                </label>
                <div className="relative">
                  <KeyRound className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                  <input
                    id="password"
                    type="password"
                    required
                    minLength={mode === 'register' ? 8 : 1}
                    autoComplete={mode === 'register' ? 'new-password' : 'current-password'}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder={mode === 'register' ? 'Min 8 chars, letters & digits' : 'Enter password'}
                    className="w-full rounded-xl border border-slate-700/80 bg-[#0b1122] py-2.5 pl-10 pr-3.5 text-sm text-slate-100 placeholder-slate-500 outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={isSubmitting}
                className="mt-2 flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-indigo-600 to-blue-600 px-4 py-2.5 text-sm font-medium text-white shadow-lg shadow-indigo-950/50 transition hover:from-indigo-500 hover:to-blue-500 disabled:cursor-not-allowed disabled:opacity-60 cursor-pointer"
              >
                {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
                {mode === 'login' ? 'Sign in' : 'Create account'}
              </button>
            </form>
          </section>
        )}
      </main>

      <footer className="relative z-10 border-t border-slate-800/60 py-4 text-center text-xs text-slate-500">
        ApplyPilot &middot; Human-in-the-loop job application assistant
      </footer>
    </div>
  );
}
