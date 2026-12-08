import { ChangeEvent, FormEvent, useCallback, useEffect, useRef, useState } from 'react';
import {
  AlertCircle,
  Award,
  BadgeCheck,
  Briefcase,
  CheckCircle2,
  FileText,
  FolderGit2,
  GraduationCap,
  Loader2,
  MapPin,
  Plus,
  RefreshCw,
  Save,
  ShieldAlert,
  Sparkles,
  Trash2,
  Upload,
  User as UserIcon,
  Wrench,
} from 'lucide-react';
import {
  ApiError,
  CertificationItem,
  EducationItem,
  ExperienceItem,
  fetchProfile,
  Profile,
  ProfileUpdate,
  ProjectItem,
  ResumeUploadResult,
  saveProfile,
  uploadResume,
} from './lib/api';

interface ProfilePageProps {
  token: string;
}

const inputCls =
  'w-full rounded-xl border border-slate-700/80 bg-[#0b1122] px-3.5 py-2 text-sm text-slate-100 placeholder-slate-500 outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20';

const labelCls = 'mb-1 block text-xs font-medium text-slate-300';

const cardCls = 'rounded-2xl border border-slate-800 bg-[#11192e]/90 p-5 sm:p-6 shadow-xl backdrop-blur';

function formatBytes(bytes: number | null): string {
  if (!bytes) return '0 B';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export default function ProfilePage({ token }: ProfilePageProps) {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [overwriteOnUpload, setOverwriteOnUpload] = useState(false);
  const [dirty, setDirty] = useState(false);

  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [uploadSummary, setUploadSummary] = useState<ResumeUploadResult | null>(null);

  // Quick-add inputs
  const [newSkill, setNewSkill] = useState('');
  const [newTitle, setNewTitle] = useState('');
  const [newLocation, setNewLocation] = useState('');
  const [newAchievement, setNewAchievement] = useState('');

  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const data = await fetchProfile(token);
      setProfile(data);
      setOverwriteOnUpload(Boolean(data.resume));
      setDirty(false);
    } catch (err) {
      setLoadError(err instanceof ApiError ? err.message : 'Failed to load profile.');
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void load();
  }, [load]);

  function updateField<K extends keyof Profile>(key: K, value: Profile[K]) {
    setProfile((prev) => (prev ? { ...prev, [key]: value } : prev));
    setDirty(true);
    setSuccessMsg(null);
  }

  async function handleSave(e?: FormEvent) {
    if (e) e.preventDefault();
    if (!profile) return;
    setSaving(true);
    setErrorMsg(null);
    setSuccessMsg(null);

    const payload: ProfileUpdate = {
      full_name: profile.full_name,
      email: profile.email,
      phone: profile.phone,
      headline: profile.headline,
      summary: profile.summary,
      education: profile.education,
      skills: profile.skills.map((s) => ({ name: s.name })),
      projects: profile.projects,
      experience: profile.experience,
      internships: profile.internships,
      certifications: profile.certifications,
      achievements: profile.achievements,
      target_titles: profile.target_titles,
      preferred_locations: profile.preferred_locations,
      experience_level: profile.experience_level,
    };

    try {
      const updated = await saveProfile(token, payload);
      setProfile(updated);
      setDirty(false);
      setSuccessMsg('Profile saved to database.');
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.message : 'Failed to save profile.');
    } finally {
      setSaving(false);
    }
  }

  async function handleFileChange(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;

    setUploading(true);
    setErrorMsg(null);
    setSuccessMsg(null);
    setUploadSummary(null);

    try {
      const result = await uploadResume(token, file, overwriteOnUpload);
      setProfile(result.profile);
      setUploadSummary(result);
      setOverwriteOnUpload(true);
      setDirty(false);
      setSuccessMsg(`Resume "${result.profile.resume?.filename ?? file.name}" uploaded and parsed.`);
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.message : 'Resume upload failed.');
    } finally {
      setUploading(false);
    }
  }

  // Tag list helpers
  function addTag(key: 'target_titles' | 'preferred_locations' | 'achievements', value: string, clear: () => void) {
    const trimmed = value.trim();
    if (!trimmed || !profile) return;
    if (profile[key].some((item) => item.toLowerCase() === trimmed.toLowerCase())) {
      clear();
      return;
    }
    updateField(key, [...profile[key], trimmed]);
    clear();
  }

  function removeTag(key: 'target_titles' | 'preferred_locations' | 'achievements', index: number) {
    if (!profile) return;
    updateField(
      key,
      profile[key].filter((_, idx) => idx !== index)
    );
  }

  function addSkill() {
    const trimmed = newSkill.trim();
    if (!trimmed || !profile) return;
    if (profile.skills.some((s) => s.name.toLowerCase() === trimmed.toLowerCase())) {
      setNewSkill('');
      return;
    }
    updateField('skills', [
      ...profile.skills,
      { id: `temp-${Date.now()}`, name: trimmed, verified: false, source: 'manual' },
    ]);
    setNewSkill('');
  }

  function removeSkill(index: number) {
    if (!profile) return;
    updateField(
      'skills',
      profile.skills.filter((_, idx) => idx !== index)
    );
  }

  if (loading) {
    return (
      <div className="w-full space-y-5">
        <div className="flex items-center gap-3 rounded-2xl border border-slate-800 bg-[#11192e]/90 p-6">
          <Loader2 className="h-5 w-5 animate-spin text-indigo-400" />
          <span className="text-sm text-slate-300">Loading your candidate profile...</span>
        </div>
        <div className="grid gap-5 md:grid-cols-2">
          <div className="h-44 animate-pulse rounded-2xl border border-slate-800 bg-[#11192e]/60" />
          <div className="h-44 animate-pulse rounded-2xl border border-slate-800 bg-[#11192e]/60" />
        </div>
      </div>
    );
  }

  if (loadError || !profile) {
    return (
      <div className="w-full max-w-lg rounded-2xl border border-rose-500/40 bg-rose-500/10 p-6 text-center">
        <AlertCircle className="mx-auto mb-3 h-7 w-7 text-rose-400" />
        <p className="text-sm text-rose-200">{loadError ?? 'Could not load profile.'}</p>
        <button
          type="button"
          onClick={() => void load()}
          className="mt-4 inline-flex items-center gap-2 rounded-xl border border-rose-400/40 bg-rose-500/20 px-4 py-2 text-xs font-medium text-rose-100 hover:bg-rose-500/30 cursor-pointer"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Retry
        </button>
      </div>
    );
  }

  const verifiedCount = profile.skills.filter((s) => s.verified).length;

  return (
    <form onSubmit={handleSave} className="w-full space-y-6 pb-10">
      {/* Top Action Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-800 bg-[#11192e]/95 px-5 py-4 shadow-xl">
        <div>
          <h1 className="text-xl font-semibold text-white">Candidate Profile</h1>
          <p className="text-xs text-slate-400">
            Seeded preferences are editable. Skills are marked{' '}
            <span className="text-emerald-300">Verified</span> only when found in your uploaded resume.
          </p>
        </div>
        <div className="flex items-center gap-3">
          {dirty && (
            <span className="rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-1 text-xs text-amber-300">
              Unsaved changes
            </span>
          )}
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-indigo-600 to-blue-600 px-4 py-2 text-sm font-medium text-white shadow-lg shadow-indigo-950/50 transition hover:from-indigo-500 hover:to-blue-500 disabled:opacity-60 cursor-pointer"
          >
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
            {saving ? 'Saving...' : 'Save profile'}
          </button>
        </div>
      </div>

      {/* Feedback Banners */}
      {errorMsg && (
        <div className="flex items-start gap-2.5 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
          <span className="flex-1">{errorMsg}</span>
        </div>
      )}

      {successMsg && (
        <div className="flex items-start gap-2.5 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-200">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
          <div className="flex-1 space-y-1">
            <p>{successMsg}</p>
            {uploadSummary && (
              <p className="text-xs text-emerald-300/80">
                Applied: {uploadSummary.applied_fields.length ? uploadSummary.applied_fields.join(', ') : 'none (existing fields kept)'} &middot;{' '}
                Verified skills: {uploadSummary.verified_skills.length} &middot;{' '}
                LLM: {uploadSummary.llm_status === 'not_configured' ? 'Not configured (rule-based only)' : uploadSummary.llm_status}
              </p>
            )}
          </div>
        </div>
      )}

      {/* Resume Upload Card */}
      <section className={cardCls}>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-indigo-400/30 bg-indigo-500/15 text-indigo-300">
              <FileText className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-white">Resume Upload &amp; Verification</h2>
              <p className="mt-0.5 text-xs text-slate-400">
                Upload a real PDF or DOCX (max 5 MB). Empty profile fields are filled from your resume without inventing anything.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs ${
                profile.llm.configured
                  ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
                  : 'border-amber-500/30 bg-amber-500/10 text-amber-300'
              }`}
            >
              <Sparkles className="h-3 w-3" />
              Gemini: {profile.llm.configured ? 'Configured' : 'Not configured'}
            </span>
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-dashed border-slate-700 bg-[#0b1122] p-4">
          <div className="text-xs text-slate-300">
            {profile.resume ? (
              <div className="space-y-0.5">
                <p className="font-medium text-slate-100">{profile.resume.filename}</p>
                <p className="text-slate-400">
                  {formatBytes(profile.resume.size_bytes)} &middot; Uploaded{' '}
                  {new Date(profile.resume.uploaded_at).toLocaleString()}
                </p>
              </div>
            ) : (
              <p className="text-slate-400">No resume uploaded yet. Upload one to verify your skills.</p>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <label className="inline-flex items-center gap-2 text-xs text-slate-300 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={overwriteOnUpload}
                onChange={(e) => setOverwriteOnUpload(e.target.checked)}
                className="h-3.5 w-3.5 rounded border-slate-600 bg-[#0b1122] accent-indigo-500"
              />
              Overwrite existing sections
            </label>
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
              onChange={handleFileChange}
              className="hidden"
            />
            <button
              type="button"
              disabled={uploading}
              onClick={() => fileInputRef.current?.click()}
              className="inline-flex items-center gap-2 rounded-xl border border-indigo-400/40 bg-indigo-600/20 px-4 py-2 text-xs font-medium text-indigo-200 transition hover:bg-indigo-600/30 disabled:opacity-60 cursor-pointer"
            >
              {uploading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />}
              {uploading ? 'Parsing resume...' : profile.resume ? 'Replace resume' : 'Upload PDF / DOCX'}
            </button>
          </div>
        </div>
      </section>

      {/* Personal Details */}
      <section className={cardCls}>
        <div className="mb-4 flex items-center gap-2">
          <UserIcon className="h-4 w-4 text-indigo-400" />
          <h2 className="text-base font-semibold text-white">Personal Details</h2>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className={labelCls}>Full Name</label>
            <input
              type="text"
              value={profile.full_name}
              onChange={(e) => updateField('full_name', e.target.value)}
              placeholder="Your full name"
              className={inputCls}
            />
          </div>
          <div>
            <label className={labelCls}>Email</label>
            <input
              type="email"
              value={profile.email}
              onChange={(e) => updateField('email', e.target.value)}
              placeholder="you@example.com"
              className={inputCls}
            />
          </div>
          <div>
            <label className={labelCls}>Phone</label>
            <input
              type="text"
              value={profile.phone}
              onChange={(e) => updateField('phone', e.target.value)}
              placeholder="+91 ..."
              className={inputCls}
            />
          </div>
          <div>
            <label className={labelCls}>Headline</label>
            <input
              type="text"
              value={profile.headline}
              onChange={(e) => updateField('headline', e.target.value)}
              placeholder="e.g. CS Undergrad & Software Developer"
              className={inputCls}
            />
          </div>
          <div className="sm:col-span-2">
            <label className={labelCls}>Summary</label>
            <textarea
              rows={3}
              value={profile.summary}
              onChange={(e) => updateField('summary', e.target.value)}
              placeholder="Short summary (optional, stays empty unless you add it or it is in your resume)"
              className={inputCls}
            />
          </div>
        </div>
      </section>

      {/* Skills */}
      <section className={cardCls}>
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Wrench className="h-4 w-4 text-indigo-400" />
            <h2 className="text-base font-semibold text-white">Skills</h2>
            <span className="rounded-full border border-slate-700 bg-slate-800 px-2 py-0.5 text-xs text-slate-300">
              {verifiedCount}/{profile.skills.length} verified
            </span>
          </div>
          <div className="flex items-center gap-2">
            <input
              type="text"
              value={newSkill}
              onChange={(e) => setNewSkill(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault();
                  addSkill();
                }
              }}
              placeholder="Add skill (e.g. Docker)"
              className="w-44 rounded-lg border border-slate-700/80 bg-[#0b1122] px-3 py-1.5 text-xs text-slate-100 placeholder-slate-500 outline-none focus:border-indigo-500"
            />
            <button
              type="button"
              onClick={addSkill}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700 cursor-pointer"
            >
              <Plus className="h-3.5 w-3.5" /> Add
            </button>
          </div>
        </div>

        {profile.skills.length === 0 ? (
          <p className="text-xs text-slate-400">No skills added yet.</p>
        ) : (
          <div className="flex flex-wrap gap-2">
            {profile.skills.map((skill, idx) => (
              <div
                key={skill.id}
                title={skill.verified ? 'Verified in uploaded resume' : 'Unverified (not found in resume)'}
                className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs ${
                  skill.verified
                    ? 'border-emerald-500/35 bg-emerald-500/10 text-emerald-200'
                    : 'border-amber-500/30 bg-amber-500/10 text-amber-200'
                }`}
              >
                {skill.verified ? (
                  <BadgeCheck className="h-3.5 w-3.5 text-emerald-400" />
                ) : (
                  <ShieldAlert className="h-3.5 w-3.5 text-amber-400" />
                )}
                <span className="font-medium">{skill.name}</span>
                <span className="text-[10px] opacity-75">
                  {skill.verified ? 'Verified' : 'Unverified'}
                </span>
                <button
                  type="button"
                  onClick={() => removeSkill(idx)}
                  aria-label={`Remove ${skill.name}`}
                  className="ml-0.5 rounded-full p-0.5 opacity-60 hover:opacity-100 cursor-pointer"
                >
                  <Trash2 className="h-3 w-3" />
                </button>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Target Roles, Locations & Experience Level */}
      <section className={cardCls}>
        <div className="mb-4 flex items-center gap-2">
          <MapPin className="h-4 w-4 text-indigo-400" />
          <h2 className="text-base font-semibold text-white">Target Roles, Locations &amp; Level</h2>
        </div>

        <div className="space-y-5">
          <div>
            <label className={labelCls}>Experience Level</label>
            <input
              type="text"
              value={profile.experience_level}
              onChange={(e) => updateField('experience_level', e.target.value)}
              placeholder="e.g. Internships, freshers, graduate roles (0-2 years)"
              className={inputCls}
            />
          </div>

          <TagEditor
            label="Target Job Titles"
            items={profile.target_titles}
            inputValue={newTitle}
            onInputChange={setNewTitle}
            onAdd={() => addTag('target_titles', newTitle, () => setNewTitle(''))}
            onRemove={(i) => removeTag('target_titles', i)}
            placeholder="Add target title"
          />

          <TagEditor
            label="Preferred Locations"
            items={profile.preferred_locations}
            inputValue={newLocation}
            onInputChange={setNewLocation}
            onAdd={() => addTag('preferred_locations', newLocation, () => setNewLocation(''))}
            onRemove={(i) => removeTag('preferred_locations', i)}
            placeholder="Add location (e.g. Remote)"
          />
        </div>
      </section>

      {/* Education */}
      <section className={cardCls}>
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <GraduationCap className="h-4 w-4 text-indigo-400" />
            <h2 className="text-base font-semibold text-white">Education</h2>
          </div>
          <button
            type="button"
            onClick={() =>
              updateField('education', [
                ...profile.education,
                { degree: '', institution: '', start_year: null, end_year: null, gpa: '' },
              ])
            }
            className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700 cursor-pointer"
          >
            <Plus className="h-3.5 w-3.5" /> Add education
          </button>
        </div>

        {profile.education.length === 0 ? (
          <p className="text-xs text-slate-400">No education entries.</p>
        ) : (
          <div className="space-y-4">
            {profile.education.map((edu, idx) => (
              <div key={idx} className="rounded-xl border border-slate-800 bg-[#0b1122] p-4 space-y-3">
                <div className="flex justify-between items-center">
                  <span className="text-xs font-medium text-slate-400">Entry #{idx + 1}</span>
                  <button
                    type="button"
                    onClick={() =>
                      updateField(
                        'education',
                        profile.education.filter((_, i) => i !== idx)
                      )
                    }
                    className="text-xs text-rose-400 hover:text-rose-300 cursor-pointer"
                  >
                    Remove
                  </button>
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <input
                    type="text"
                    placeholder="Degree"
                    value={edu.degree}
                    onChange={(e) => updateListItem<EducationItem>(profile.education, idx, { degree: e.target.value }, (v) => updateField('education', v))}
                    className={inputCls}
                  />
                  <input
                    type="text"
                    placeholder="Institution"
                    value={edu.institution}
                    onChange={(e) => updateListItem<EducationItem>(profile.education, idx, { institution: e.target.value }, (v) => updateField('education', v))}
                    className={inputCls}
                  />
                  <input
                    type="number"
                    placeholder="Start year"
                    value={edu.start_year ?? ''}
                    onChange={(e) =>
                      updateListItem<EducationItem>(
                        profile.education,
                        idx,
                        { start_year: e.target.value ? Number(e.target.value) : null },
                        (v) => updateField('education', v)
                      )
                    }
                    className={inputCls}
                  />
                  <div className="grid grid-cols-2 gap-2">
                    <input
                      type="number"
                      placeholder="Graduation year"
                      value={edu.end_year ?? ''}
                      onChange={(e) =>
                        updateListItem<EducationItem>(
                          profile.education,
                          idx,
                          { end_year: e.target.value ? Number(e.target.value) : null },
                          (v) => updateField('education', v)
                        )
                      }
                      className={inputCls}
                    />
                    <input
                      type="text"
                      placeholder="GPA / %"
                      value={edu.gpa}
                      onChange={(e) => updateListItem<EducationItem>(profile.education, idx, { gpa: e.target.value }, (v) => updateField('education', v))}
                      className={inputCls}
                    />
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Projects */}
      <section className={cardCls}>
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <FolderGit2 className="h-4 w-4 text-indigo-400" />
            <h2 className="text-base font-semibold text-white">Projects</h2>
          </div>
          <button
            type="button"
            onClick={() =>
              updateField('projects', [
                ...profile.projects,
                { name: '', description: '', technologies: [], url: '' },
              ])
            }
            className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700 cursor-pointer"
          >
            <Plus className="h-3.5 w-3.5" /> Add project
          </button>
        </div>

        {profile.projects.length === 0 ? (
          <p className="text-xs text-slate-400">No projects yet. Upload a resume or add one manually.</p>
        ) : (
          <div className="space-y-4">
            {profile.projects.map((proj, idx) => (
              <div key={idx} className="rounded-xl border border-slate-800 bg-[#0b1122] p-4 space-y-3">
                <div className="flex justify-between items-center">
                  <span className="text-xs font-medium text-slate-400">Project #{idx + 1}</span>
                  <button
                    type="button"
                    onClick={() =>
                      updateField(
                        'projects',
                        profile.projects.filter((_, i) => i !== idx)
                      )
                    }
                    className="text-xs text-rose-400 hover:text-rose-300 cursor-pointer"
                  >
                    Remove
                  </button>
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <input
                    type="text"
                    placeholder="Project name"
                    value={proj.name}
                    onChange={(e) => updateListItem<ProjectItem>(profile.projects, idx, { name: e.target.value }, (v) => updateField('projects', v))}
                    className={inputCls}
                  />
                  <input
                    type="text"
                    placeholder="Technologies (comma-separated)"
                    value={proj.technologies.join(', ')}
                    onChange={(e) =>
                      updateListItem<ProjectItem>(
                        profile.projects,
                        idx,
                        {
                          technologies: e.target.value
                            .split(',')
                            .map((t) => t.trim())
                            .filter(Boolean),
                        },
                        (v) => updateField('projects', v)
                      )
                    }
                    className={inputCls}
                  />
                </div>
                <textarea
                  rows={2}
                  placeholder="Description"
                  value={proj.description}
                  onChange={(e) => updateListItem<ProjectItem>(profile.projects, idx, { description: e.target.value }, (v) => updateField('projects', v))}
                  className={inputCls}
                />
                <input
                  type="text"
                  placeholder="Project URL (optional)"
                  value={proj.url}
                  onChange={(e) => updateListItem<ProjectItem>(profile.projects, idx, { url: e.target.value }, (v) => updateField('projects', v))}
                  className={inputCls}
                />
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Work Experience & Internships */}
      <ExperienceSection
        title="Work Experience"
        emptyText="No work experience entries yet."
        items={profile.experience}
        onChange={(items) => updateField('experience', items)}
      />
      <ExperienceSection
        title="Internships"
        emptyText="No internships yet."
        items={profile.internships}
        onChange={(items) => updateField('internships', items)}
      />

      {/* Certifications & Achievements */}
      <div className="grid gap-6 md:grid-cols-2">
        <section className={cardCls}>
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Award className="h-4 w-4 text-indigo-400" />
              <h2 className="text-base font-semibold text-white">Certifications</h2>
            </div>
            <button
              type="button"
              onClick={() =>
                updateField('certifications', [...profile.certifications, { name: '', issuer: '', year: '' }])
              }
              className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs font-medium text-slate-200 hover:bg-slate-700 cursor-pointer"
            >
              <Plus className="h-3.5 w-3.5" /> Add
            </button>
          </div>
          {profile.certifications.length === 0 ? (
            <p className="text-xs text-slate-400">No certifications yet.</p>
          ) : (
            <div className="space-y-3">
              {profile.certifications.map((cert, idx) => (
                <div key={idx} className="rounded-xl border border-slate-800 bg-[#0b1122] p-3 space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <input
                      type="text"
                      placeholder="Certification name"
                      value={cert.name}
                      onChange={(e) => updateListItem<CertificationItem>(profile.certifications, idx, { name: e.target.value }, (v) => updateField('certifications', v))}
                      className={inputCls}
                    />
                    <button
                      type="button"
                      onClick={() =>
                        updateField(
                          'certifications',
                          profile.certifications.filter((_, i) => i !== idx)
                        )
                      }
                      className="text-rose-400 hover:text-rose-300 cursor-pointer p-1"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    <input
                      type="text"
                      placeholder="Issuer"
                      value={cert.issuer}
                      onChange={(e) => updateListItem<CertificationItem>(profile.certifications, idx, { issuer: e.target.value }, (v) => updateField('certifications', v))}
                      className={inputCls}
                    />
                    <input
                      type="text"
                      placeholder="Year"
                      value={cert.year}
                      onChange={(e) => updateListItem<CertificationItem>(profile.certifications, idx, { year: e.target.value }, (v) => updateField('certifications', v))}
                      className={inputCls}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className={cardCls}>
          <div className="mb-4 flex items-center gap-2">
            <Award className="h-4 w-4 text-indigo-400" />
            <h2 className="text-base font-semibold text-white">Achievements</h2>
          </div>
          <TagEditor
            label="Awards & Achievements"
            items={profile.achievements}
            inputValue={newAchievement}
            onInputChange={setNewAchievement}
            onAdd={() => addTag('achievements', newAchievement, () => setNewAchievement(''))}
            onRemove={(i) => removeTag('achievements', i)}
            placeholder="Add achievement"
          />
        </section>
      </div>
    </form>
  );
}

function updateListItem<T>(list: T[], idx: number, patch: Partial<T>, setList: (next: T[]) => void) {
  setList(list.map((item, i) => (i === idx ? { ...item, ...patch } : item)));
}

function TagEditor({
  label,
  items,
  inputValue,
  onInputChange,
  onAdd,
  onRemove,
  placeholder,
}: {
  label: string;
  items: string[];
  inputValue: string;
  onInputChange: (v: string) => void;
  onAdd: () => void;
  onRemove: (idx: number) => void;
  placeholder: string;
}) {
  return (
    <div>
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <span className="text-xs font-medium text-slate-300">{label}</span>
        <div className="flex items-center gap-2">
          <input
            type="text"
            value={inputValue}
            onChange={(e) => onInputChange(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                e.preventDefault();
                onAdd();
              }
            }}
            placeholder={placeholder}
            className="w-48 rounded-lg border border-slate-700/80 bg-[#0b1122] px-3 py-1.5 text-xs text-slate-100 placeholder-slate-500 outline-none focus:border-indigo-500"
          />
          <button
            type="button"
            onClick={onAdd}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800 px-2.5 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700 cursor-pointer"
          >
            <Plus className="h-3.5 w-3.5" /> Add
          </button>
        </div>
      </div>
      {items.length === 0 ? (
        <p className="text-xs text-slate-500">None added yet.</p>
      ) : (
        <div className="flex flex-wrap gap-2">
          {items.map((item, idx) => (
            <span
              key={`${item}-${idx}`}
              className="inline-flex items-center gap-1.5 rounded-full border border-slate-700 bg-[#0b1122] px-3 py-1 text-xs text-slate-200"
            >
              {item}
              <button
                type="button"
                onClick={() => onRemove(idx)}
                aria-label={`Remove ${item}`}
                className="opacity-60 hover:opacity-100 cursor-pointer"
              >
                <Trash2 className="h-3 w-3" />
              </button>
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

function ExperienceSection({
  title,
  emptyText,
  items,
  onChange,
}: {
  title: string;
  emptyText: string;
  items: ExperienceItem[];
  onChange: (next: ExperienceItem[]) => void;
}) {
  return (
    <section className={cardCls}>
      <div className="mb-4 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Briefcase className="h-4 w-4 text-indigo-400" />
          <h2 className="text-base font-semibold text-white">{title}</h2>
        </div>
        <button
          type="button"
          onClick={() =>
            onChange([
              ...items,
              { title: '', company: '', location: '', start_date: '', end_date: '', description: [] },
            ])
          }
          className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700 cursor-pointer"
        >
          <Plus className="h-3.5 w-3.5" /> Add
        </button>
      </div>

      {items.length === 0 ? (
        <p className="text-xs text-slate-400">{emptyText}</p>
      ) : (
        <div className="space-y-4">
          {items.map((exp, idx) => (
            <div key={idx} className="rounded-xl border border-slate-800 bg-[#0b1122] p-4 space-y-3">
              <div className="flex justify-between items-center">
                <span className="text-xs font-medium text-slate-400">#{idx + 1}</span>
                <button
                  type="button"
                  onClick={() => onChange(items.filter((_, i) => i !== idx))}
                  className="text-xs text-rose-400 hover:text-rose-300 cursor-pointer"
                >
                  Remove
                </button>
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <input
                  type="text"
                  placeholder="Role / Title"
                  value={exp.title}
                  onChange={(e) => updateListItem(items, idx, { title: e.target.value }, onChange)}
                  className={inputCls}
                />
                <input
                  type="text"
                  placeholder="Company"
                  value={exp.company}
                  onChange={(e) => updateListItem(items, idx, { company: e.target.value }, onChange)}
                  className={inputCls}
                />
                <input
                  type="text"
                  placeholder="Start date (e.g. Jan 2025)"
                  value={exp.start_date}
                  onChange={(e) => updateListItem(items, idx, { start_date: e.target.value }, onChange)}
                  className={inputCls}
                />
                <input
                  type="text"
                  placeholder="End date (e.g. Mar 2025 or Present)"
                  value={exp.end_date}
                  onChange={(e) => updateListItem(items, idx, { end_date: e.target.value }, onChange)}
                  className={inputCls}
                />
              </div>
              <textarea
                rows={3}
                placeholder="Bullet points (one per line)"
                value={exp.description.join('\n')}
                onChange={(e) =>
                  updateListItem(
                    items,
                    idx,
                    {
                      description: e.target.value
                        .split('\n')
                        .map((line) => line.trim())
                        .filter(Boolean),
                    },
                    onChange
                  )
                }
                className={inputCls}
              />
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
