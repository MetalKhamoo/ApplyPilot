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
