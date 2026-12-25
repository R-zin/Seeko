export async function api<T = any>(path: string, opts: RequestInit & { json?: unknown } = {}): Promise<T> {
  const { json, ...rest } = opts
  const r = await fetch('/api' + path, {
    ...rest,
    headers: json !== undefined ? { 'Content-Type': 'application/json' } : undefined,
    body: json !== undefined ? JSON.stringify(json) : rest.body,
  })
  if (!r.ok) {
    let msg = r.statusText
    try { const j = await r.json(); msg = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail ?? j) } catch {}
    throw new Error(`${r.status}: ${msg}`)
  }
  return r.json()
}

export interface Job {
  id: string; source: string; company: string; title: string; location: string; url: string
  is_easy_apply: boolean; status: string; score: number | null; tailored_summary: string
  tailored_ok: boolean; error: string; notion_page_id: string; missing_keywords: string[]; discovered_at: string; applied_at: string | null
  job_type: 'job' | 'internship'; employment_type: string; is_remote: boolean; jd_source: string; relevance: number | null
  times_seen: number; posted_at: string | null; last_seen_at: string | null; closed_at: string | null
  valid_through: string | null
  /* Your own tracking (editable here and in Notion; synced both ways) */
  application_status: string; next_step: string; next_step_date: string | null; next_step_time: string; notes: string
  notion_state: 'synced' | 'pending' | 'error' | 'deleted' | 'off'; notion_error: string
  origin: 'search' | 'user'; attempts: number; retry_at: string | null
  skip_reason: string; knows?: number   /* people you know there (lists only) */
}

export type Tracking = Partial<Pick<Job, 'application_status' | 'next_step' | 'next_step_date' | 'next_step_time' | 'notes'>> & { applied_at?: string | null }

/** Application statuses (keys as stored, labels as shown here and in Notion). A custom label made in Notion is kept as-is. */
export const APPLICATION_STATUSES: [string, string][] = [
  ['not_applied', 'Not applied'], ['applied', 'Applied'], ['assessment', 'Assessment'], ['interviewing', 'Interviewing'],
  ['offer', 'Offer'], ['accepted', 'Accepted'], ['rejected', 'Rejected'], ['withdrawn', 'Withdrawn'], ['ghosted', 'No response'],
]
export const appLabel = (k: string) => APPLICATION_STATUSES.find(([x]) => x === k)?.[1] ?? k

/** One entry of a job's history (oldest first). source "" = recorded before Seeko kept a history. */
export interface TimelineEvent { at: string; kind: 'found' | 'status' | 'next_step' | 'email' | 'referral'; old: string; new: string
  source: 'you' | 'notion' | 'email' | 'seeko' | ''; detail: string }

type JobRef = Pick<Job, 'id' | 'title' | 'company' | 'application_status'>
export interface Suggestion { id: string; received_at: string; sender: string; subject: string; snippet: string
  kind: 'confirmation' | 'assessment' | 'interview' | 'offer' | 'rejection'; suggested_status: string; sure: boolean; read_by: string
  job: JobRef | null; candidates: JobRef[]; event: { title: string; date: string; time: string } | null }
export interface InboxStatus { configured: boolean; pending: number; stored: number; paused: boolean; scanning: boolean
  last_scan_at: string | null; last_error: string; unmatched: number }

export interface NotionStatus {
  configured: boolean; connected: boolean; running: boolean; synced: number; pending: number; errors: number
  last_push_at: string | null; last_pull_at: string | null; last_error: string; backoff_until: string | null
  schema: { ok: boolean; title_property: string; mapped: string[]; missing: string[]; two_way: string[]
            wrong_type: { property: string; found: string; expected: string[] }[] } | null
}

export interface BackupStatus {
  configured: boolean; target: string; interval_s: number; running: boolean
  last_sync_at: string | null; last_full_at: string | null; last_error: string; last_copied: number; rows: Record<string, number>
}

export interface SearchRun {
  id: string; status: 'running' | 'done' | 'failed' | 'interrupted'; trigger: string
  started_at: string; finished_at: string | null; error: string
  spec: { role_titles?: string[]; sources?: string[]; job_types?: string[] }
  stats: {
    leads?: number; known?: number; new?: number; new_jobs?: number; new_internships?: number; read?: number
    deferred?: number; errors?: number; rejected?: Record<string, number>; blocked?: Record<string, string>
    closed?: number; reopened?: number; skipped_sources?: Record<string, string>
    progress?: { step: string; leads: number; read: number; sources_done: string[]; at?: string }
  }
}
export interface JobDetail extends Job { diff: string; base_tex: string; tailored_tex: string; has_pdf: boolean; has_screenshot: boolean; cover_letter: string; jd_text: string; tailor_report: TailorReport | null; questions: SavedQ[]
  fit: { reasoning: string; matched: string[]; findings: Finding[] }; freshness: { level: 'warn' | 'good' | 'info'; text: string }[]; contacts: JobContact[] }

/** Something the posting states (pay, sponsorship, seniority), with the words it came from. */
export interface Finding { key: string; level: 'break' | 'warn' | 'good' | 'info'; text: string; quote: string }
export interface Contact { id: number; name: string; company: string; role: string; relation: string; email: string; link: string; notes: string }
export interface JobContact extends Contact { state: string | null; draft: { subject: string; text: string } }

/** A form question in the answer bank. `answer` null (or not fitting `options`) = waiting for you. */
export interface SavedQ { key: string; question: string; kind: string; options: string[]; answer: string | null; source: string
  times_seen: number; fits: boolean; jobs_waiting?: number }

export interface TailorReport {
  segments: number; base_pages: number; pages?: number; engine?: string; fallback?: string
  accepted: { id: string; section: string; kind: string; before: string; after: string }[]
  rejected: { id: string; section?: string; reason: string; proposed?: string }[]
  reverted: { id: string; reason: string }[]
  passes: { pass: string; proposed?: number; accepted?: number; error?: string }[]
}

export interface Check { key: string; title: string; level: 'ok' | 'info' | 'warn' | 'error'; detail: string; fix: string; where: string; ok: boolean }
export interface Readiness { ready: boolean; errors: number; warnings: number; checks: Check[] }
