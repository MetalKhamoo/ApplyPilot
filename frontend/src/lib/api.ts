const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') ?? '';

export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  created_at: string;
  last_login_at: string | null;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface HealthResponse {
  status: string;
  app: string;
  environment: string;
  gemini_configured: boolean;
}

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const url = `${API_BASE_URL}${path}`;
  const response = await fetch(url, {
    ...options,
    headers: {
      ...(options.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(options.headers ?? {}),
    },
  });

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const data = (await response.json()) as { detail?: string | Array<{ msg?: string }> };
      if (typeof data.detail === 'string') {
        message = data.detail;
      } else if (Array.isArray(data.detail) && data.detail.length > 0) {
        message = data.detail.map((item) => item.msg ?? 'Validation error').join('; ');
      }
    } catch {
      // Keep default error message when response body is not JSON
    }
    throw new ApiError(message, response.status);
  }

  return (await response.json()) as T;
}

export function registerUser(payload: {
  email: string;
  password: string;
  full_name: string;
}): Promise<AuthResponse> {
  return request<AuthResponse>('/api/auth/register', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function loginUser(payload: {
  email: string;
  password: string;
}): Promise<AuthResponse> {
  return request<AuthResponse>('/api/auth/login', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function fetchCurrentUser(token: string): Promise<User> {
  return request<User>('/api/auth/me', {
    headers: {
      Authorization: `Bearer ${token}`,
    },
  });
}

export function fetchHealth(): Promise<HealthResponse> {
  return request<HealthResponse>('/api/health');
}

// ---------------------------------------------------------------- Profile (Phase 2)

export interface EducationItem { degree: string; institution: string; start_year: number | null; end_year: number | null; gpa: string }
export interface ExperienceItem { title: string; company: string; location: string; start_date: string; end_date: string; description: string[] }
export interface ProjectItem { name: string; description: string; technologies: string[]; url: string }
export interface CertificationItem { name: string; issuer: string; year: string }
export interface SkillOut { id: string; name: string; verified: boolean; source: string }

export interface Profile {
  full_name: string; email: string; phone: string; headline: string; summary: string;
  education: EducationItem[]; skills: SkillOut[]; projects: ProjectItem[];
  experience: ExperienceItem[]; internships: ExperienceItem[]; certifications: CertificationItem[];
  achievements: string[]; target_titles: string[]; preferred_locations: string[];
  experience_level: string; links: Record<string, string>;
  resume: { id: string; filename: string; mime_type: string | null; size_bytes: number | null; uploaded_at: string } | null;
  llm: { configured: boolean; message: string };
  is_seeded: boolean;
}

export type ProfileUpdate = Partial<Omit<Profile, 'skills' | 'resume' | 'llm' | 'links' | 'is_seeded'>> & {
  skills?: { name: string }[];
};

export interface ResumeUploadResult {
  profile: Profile; applied_fields: string[]; verified_skills: string[];
  extracted_counts: Record<string, number>; llm_status: string;
}

const authHeader = (token: string) => ({ Authorization: `Bearer ${token}` });

export function fetchProfile(token: string): Promise<Profile> {
  return request<Profile>('/api/profile', { headers: authHeader(token) });
}

export function saveProfile(token: string, payload: ProfileUpdate): Promise<Profile> {
  return request<Profile>('/api/profile', {
    method: 'PUT',
    headers: authHeader(token),
    body: JSON.stringify(payload),
  });
}

export function uploadResume(token: string, file: File, overwrite = false): Promise<ResumeUploadResult> {
  const form = new FormData();
  form.append('file', file);
  // No Content-Type header: the browser sets the multipart boundary.
  const query = overwrite ? '?overwrite=true' : '';
  return request<ResumeUploadResult>(`/api/profile/resume${query}`, {
    method: 'POST',
    headers: authHeader(token),
    body: form,
  });
}

// ---------------------------------------------------------------- Discovery & Companies (Phase 3)

export interface SourceStatus {
  source_name: string;
  display_name: string;
  status: 'active' | 'not_configured' | 'unavailable';
  reason: string;
  requires_board_slug: boolean;
  total_runs: number;
  success_runs: number;
  failed_runs: number;
  reliability_score: number;
  last_run_at: string | null;
  last_success_at: string | null;
  last_error: string | null;
}

export interface JobSummary {
  id: string;
  company_id: string | null;
  title: string;
  company_name: string;
  location: string | null;
  work_mode: string | null;
  required_skills: string[];
  preferred_skills: string[];
  experience_level: string | null;
  experience_min_years: number | null;
  experience_max_years: number | null;
  salary_stipend: string | null;
  employment_type: string | null;
  date_posted: string | null;
  deadline: string | null;
  application_url: string;
  source: string;
  source_job_id: string;
  date_discovered: string;
  is_active: boolean;
  expired_at: string | null;
  is_duplicate: boolean;
  duplicate_of_job_id: string | null;
  is_relevant: boolean;
  match_score: number | null;
  match_class: string | null;
  scoring_mode: string | null;
}

export interface JobDetail extends JobSummary {
  description: string;
}

export interface SearchHistoryItem {
  ran_at: string;
  query: string;
  location: string;
  sources: string[];
  new_jobs: number;
  updated_jobs: number;
  expired_jobs: number;
  duplicates_flagged: number;
}

export interface JobsListResponse {
  items: JobSummary[];
  total: number;
  limit: number;
  offset: number;
  sources: SourceStatus[];
  search_history: SearchHistoryItem[];
}

export interface SourceRunSummary {
  source: string;
  status: string;
  message: string;
  fetched: number;
  new_jobs: number;
  updated_jobs: number;
  duplicates_flagged: number;
  expired_jobs: number;
}

export interface DiscoverResponse {
  total_new: number;
  total_updated: number;
  total_duplicates: number;
  total_expired: number;
  source_results: SourceRunSummary[];
  sources: SourceStatus[];
}

export interface WatchlistCompany {
  id: string;
  company_id: string;
  name: string;
  source: string;
  board_slug: string;
  category: string;
  careers_url: string | null;
  notes: string | null;
  last_checked_at: string | null;
  active_jobs_count: number;
  new_jobs_since_last_check: number;
  latest_jobs: {
    id: string;
    title: string;
    location: string | null;
    work_mode: string | null;
    date_posted: string | null;
    date_discovered: string;
    application_url: string;
  }[];
}

export function fetchJobs(
  token: string,
  params: {
    source?: string;
    work_mode?: string;
    location?: string;
    search?: string;
    freshness_days?: number;
    relevant_only?: boolean;
    limit?: number;
    offset?: number;
  } = {}
): Promise<JobsListResponse> {
  const q = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== '' && v !== false) q.set(k, String(v));
  });
  const suffix = q.toString() ? `?${q.toString()}` : '';
  return request<JobsListResponse>(`/api/jobs${suffix}`, { headers: authHeader(token) });
}

export function fetchJobDetail(token: string, jobId: string): Promise<JobDetail> {
  return request<JobDetail>(`/api/jobs/${jobId}`, { headers: authHeader(token) });
}

export function triggerDiscovery(
  token: string,
  payload: { query?: string; location?: string; sources?: string[] } = {}
): Promise<DiscoverResponse> {
  return request<DiscoverResponse>('/api/jobs/discover', {
    method: 'POST',
    headers: authHeader(token),
    body: JSON.stringify(payload),
  });
}

export function fetchWatchlistCompanies(token: string): Promise<WatchlistCompany[]> {
  return request<WatchlistCompany[]>('/api/companies', { headers: authHeader(token) });
}

export function addWatchlistCompany(
  token: string,
  payload: {
    name: string;
    source: 'greenhouse' | 'lever' | 'ashby';
    board_slug: string;
    category: string;
    careers_url?: string;
    notes?: string;
  }
): Promise<WatchlistCompany> {
  return request<WatchlistCompany>('/api/companies/watchlist', {
    method: 'POST',
    headers: authHeader(token),
    body: JSON.stringify(payload),
  });
}

export async function removeWatchlistCompany(token: string, watchlistId: string): Promise<void> {
  const url = `${API_BASE_URL}/api/companies/watchlist/${watchlistId}`;
  const response = await fetch(url, { method: 'DELETE', headers: authHeader(token) });
  if (!response.ok) {
    throw new ApiError(`Failed to remove company (${response.status})`, response.status);
  }
}

// ---------------------------------------------------------------- AI Matches (Phase 4)

export interface MatchingWeights {
  skills: number;
  experience: number;
  education: number;
  title: number;
  location: number;
}

export interface WeightsResponse {
  weights: MatchingWeights;
  is_default: boolean;
  rescored: number;
}

export interface RelevantProject {
  name: string;
  technologies: string[];
  matched_terms: string[];
}

export interface JobMatch {
  id: string;
  job_id: string;
  title: string;
  company_name: string;
  location: string | null;
  work_mode: string | null;
  source: string;
  application_url: string;
  date_posted: string | null;
  salary_stipend: string | null;
  employment_type: string | null;
  overall_score: number;
  match_class: 'Excellent' | 'Good' | 'Moderate' | 'Low';
  skills_score: number;
  experience_score: number;
  education_score: number;
  title_score: number;
  location_score: number;
  semantic_similarity: number | null;
  scoring_mode: 'hybrid' | 'rule_based_only';
  scoring_note: string | null;
  weights_used: Record<string, number>;
  matching_skills: string[];
  missing_skills: string[];
  relevant_projects: RelevantProject[];
  experience_fit: string;
  why_recommended: string;
  eligibility_concerns: string[];
  scored_at: string | null;
}

export interface MatchesListResponse {
  items: JobMatch[];
  total: number;
  limit: number;
  offset: number;
  weights: MatchingWeights;
  gemini_configured: boolean;
  has_rule_based_only: boolean;
}

export interface RescoreResponse {
  total_active_jobs: number;
  scored: number;
  skipped_fresh: number;
  profile_embedding_cached: boolean;
  job_embeddings_cached: number;
  job_embeddings_computed: number;
  scoring_mode: string;
  scoring_note: string | null;
}

export function fetchMatches(
  token: string,
  params: {
    match_class?: string;
    min_score?: number;
    source?: string;
    location?: string;
    search?: string;
    sort_by?: string;
    limit?: number;
    offset?: number;
  } = {}
): Promise<MatchesListResponse> {
  const q = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== '') q.set(k, String(v));
  });
  const suffix = q.toString() ? `?${q.toString()}` : '';
  return request<MatchesListResponse>(`/api/jobs/matches${suffix}`, { headers: authHeader(token) });
}

export function triggerRescore(
  token: string,
  payload: { force?: boolean; limit?: number } = {}
): Promise<RescoreResponse> {
  return request<RescoreResponse>('/api/matches/rescore', {
    method: 'POST',
    headers: authHeader(token),
    body: JSON.stringify(payload),
  });
}

export function fetchMatchWeights(token: string): Promise<WeightsResponse> {
  return request<WeightsResponse>('/api/matches/weights', { headers: authHeader(token) });
}

export function updateMatchWeights(
  token: string,
  payload: Partial<MatchingWeights> & { reset?: boolean }
): Promise<WeightsResponse> {
  return request<WeightsResponse>('/api/matches/weights', {
    method: 'PUT',
    headers: authHeader(token),
    body: JSON.stringify(payload),
  });
}
