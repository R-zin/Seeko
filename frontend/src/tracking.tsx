import { useEffect, useState } from 'react'
import { APPLICATION_STATUSES, api, appLabel, type Job, type TimelineEvent, type Tracking } from './api'
import { Field, Kicker, Msg, areaCls, btnCls, inputCls, linkBtnCls, useAction } from './ui'

const selectCls = inputCls + ' cursor-pointer pr-6'

/** Application status picker. A custom status created in Notion stays selectable. */
export function ApplicationSelect({ value, onChange, className = '', label }: { value: string; onChange: (v: string) => void; className?: string; label?: string }) {
  const known = APPLICATION_STATUSES.some(([k]) => k === value)
  return (
    <select aria-label={label ?? 'Application status'} className={`${selectCls} ${className}`} value={value} onChange={e => onChange(e.target.value)}>
      {!known && <option value={value}>{value}</option>}
      {APPLICATION_STATUSES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
    </select>
  )
}

/** Is this job's Notion page up to date? */
export function NotionMark({ j }: { j: Pick<Job, 'notion_state' | 'notion_error'> }) {
  const tone: Record<Job['notion_state'], [string, string]> = {
    synced: ['synced', 'text-ink-2'], pending: ['pending', 'text-mute'], error: ['error', 'text-accent'],
    deleted: ['deleted', 'text-warn'], off: ['—', 'text-mute'],
  }
  const [t, c] = tone[j.notion_state] ?? ['—', 'text-mute']
  const title = j.notion_state === 'error' ? j.notion_error
    : j.notion_state === 'deleted' ? 'The page was deleted in Notion. Setup → Notion → Resync all recreates it.'
    : j.notion_state === 'pending' ? 'Waiting to be pushed to Notion' : undefined
  return <span className={`font-mono text-[12px] ${c}`} title={title}>{t}</span>
}

const BY: Record<TimelineEvent['source'], string> = { you: 'by you', notion: 'in Notion', email: 'from email', seeko: 'by Seeko', '': '' }
const ASK: Record<string, string> = { asked: 'asked for', agreed: 'agreed', referred: 'made', declined: 'declined' }
const MAIL: Record<string, string> = { confirmation: 'application received', assessment: 'assessment', interview: 'interview', offer: 'offer', rejection: 'rejection' }

/** What happened with this application, newest first. */
function Timeline({ id, version }: { id: string; version: number }) {
  const [ev, setEv] = useState<TimelineEvent[]>([])
  useEffect(() => { let on = true; api<TimelineEvent[]>(`/jobs/${id}/timeline`).then(e => on && setEv(e)).catch(() => {}); return () => { on = false } }, [id, version])
  if (!ev.length) return null
  const say = (e: TimelineEvent) =>
    e.kind === 'found' ? (e.source === 'you' ? 'Added' : 'Found')
    : e.kind === 'status' ? <><span className="font-semibold">{appLabel(e.new)}</span>{e.old !== 'not_applied' && <span className="text-mute"> · was {appLabel(e.old).toLowerCase()}</span>}</>
    : e.kind === 'referral' ? <>Referral {ASK[e.new] ?? e.new}</>
    : e.kind === 'email' ? <>Email: {MAIL[e.new] ?? e.new}</>
    : e.new ? <>Next step: {e.new}</> : 'Next step cleared'
  return (
    <div className="mt-8">
      <Kicker>Timeline</Kicker>
      <ol aria-label="Timeline" className="ml-[5px] mt-3 border-l border-hair">
        {[...ev].reverse().map((e, i) => (
          <li key={i} className="relative pb-4 pl-5 text-[14px] last:pb-0">
            <span aria-hidden className={`absolute -left-[5px] top-[7px] h-[9px] w-[9px] rounded-full border ${e.kind === 'status' ? 'border-ink bg-ink' : 'border-mute bg-paper'}`} />
            <span className="break-words">{say(e)}</span>
            <span className="block break-words font-mono text-[11px] text-mute">
              {new Date(e.at + 'Z').toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })}
              {e.kind !== 'found' && e.kind !== 'email' && BY[e.source] ? ` · ${BY[e.source]}` : ''}{e.detail ? ` · ${e.detail}` : ''}</span>
          </li>
        ))}
      </ol>
    </div>
  )
}

/** Your own tracking of one job: status after applying, dates, next step, notes. Saved changes reach Notion within seconds. */
export function TrackingPanel({ job, onSaved }: { job: Job; onSaved?: (j: Job) => void }) {
  const init = () => ({ application_status: job.application_status, applied_at: job.applied_at?.slice(0, 10) ?? '',
    next_step: job.next_step, next_step_date: job.next_step_date ?? '', next_step_time: job.next_step_time, notes: job.notes })
  const [t, setT] = useState(init)
  const [saved, setSaved] = useState(0)
  const a = useAction()
  useEffect(() => setT(init()), [job.id])   // eslint-disable-line react-hooks/exhaustive-deps

  const save = () => a.run(async () => {
    const body: Tracking = { application_status: t.application_status, next_step: t.next_step, notes: t.notes,
      next_step_date: t.next_step_date || null, next_step_time: t.next_step_date ? t.next_step_time : '', applied_at: t.applied_at || null }
    const j = await api<Job>(`/jobs/${job.id}`, { method: 'PATCH', json: body })
    setT({ ...t, applied_at: j.applied_at?.slice(0, 10) ?? '', next_step_time: j.next_step_time }); setSaved(n => n + 1); onSaved?.(j)
    return `Saved — ${appLabel(j.application_status).toLowerCase()}. ${j.notion_state === 'off' ? '' : 'Notion updates in a few seconds.'}`
  })

  return (
    <section className="mt-10 border-t border-ink pt-3" aria-label="Your tracking">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <Kicker>Your tracking</Kicker>
        <span className="text-[12px] text-mute">Also editable in Notion — edits there come back here.</span>
      </div>
      <div className="mt-4 grid grid-cols-1 gap-x-8 gap-y-5 sm:grid-cols-2 xl:grid-cols-6">
        <Field label="Application"><ApplicationSelect value={t.application_status} onChange={v => setT({ ...t, application_status: v })} /></Field>
        <Field label="Applied on"><input type="date" className={inputCls + ' tabular-nums'} value={t.applied_at} onChange={e => setT({ ...t, applied_at: e.target.value })} /></Field>
        <Field label="Next step" className="xl:col-span-2"><input className={inputCls} value={t.next_step} maxLength={300} placeholder="e.g. Technical interview" onChange={e => setT({ ...t, next_step: e.target.value })} /></Field>
        <Field label="Next step date"><input type="date" className={inputCls + ' tabular-nums'} value={t.next_step_date} onChange={e => setT({ ...t, next_step_date: e.target.value })} /></Field>
        <Field label="Time"><input type="time" className={inputCls + ' tabular-nums'} disabled={!t.next_step_date} value={t.next_step_time} onChange={e => setT({ ...t, next_step_time: e.target.value })} /></Field>
      </div>
      <Field label="Notes" className="mt-5">
        <textarea className={areaCls} rows={3} maxLength={20000} value={t.notes} placeholder="Recruiter, referral, salary range, what was asked…" onChange={e => setT({ ...t, notes: e.target.value })} />
      </Field>
      <div className="mt-4 flex flex-wrap items-center gap-4">
        <button className={btnCls} disabled={a.busy} onClick={save}>{a.busy ? 'Saving…' : 'Save tracking'}</button>
        {job.next_step_date && <a className={linkBtnCls} href={`/api/jobs/${job.id}/calendar.ics`}>Add to calendar</a>}
        <span className="text-[12px] text-mute">Marking a job applied, interviewing or rejected also stops Seeko from applying to it.</span>
      </div>
      <Msg m={a.msg} />
      <Timeline id={job.id} version={saved} />
    </section>
  )
}
