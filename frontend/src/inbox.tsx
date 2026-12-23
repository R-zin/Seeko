import { useCallback, useEffect, useState } from 'react'
import { api, appLabel, type InboxStatus, type Suggestion } from './api'
import { Check, Field, Kicker, Msg, Section, btn2Cls, btnCls, inputCls, useAction } from './ui'

const SAYS: Record<Suggestion['kind'], string> = { confirmation: 'Application received', assessment: 'Assessment', interview: 'Interview',
  offer: 'Offer', rejection: 'Rejected' }
const day = (iso: string) => new Date(iso + 'Z').toLocaleDateString(undefined, { day: 'numeric', month: 'short' })

/** One email that may change an application. Nothing changes until it is accepted. */
function Card({ s, done }: { s: Suggestion; done: (note: string) => void }) {
  const [job, setJob] = useState(s.job?.id ?? '')
  const [date, setDate] = useState(s.event?.date ?? '')
  const [time, setTime] = useState(s.event?.time ?? '')
  const a = useAction()
  const dated = s.kind === 'interview' || s.kind === 'assessment'
  const target = s.job ?? s.candidates.find(c => c.id === job)
  const accept = () => a.run(async () => {
    await api(`/inbox/suggestions/${s.id}/accept`, { method: 'POST', json: { job_id: job || null, ...(dated && date ? { next_step_date: date, next_step_time: time } : {}) } })
    done(`${target?.title}: ${appLabel(s.suggested_status).toLowerCase()}.`)
  })
  const dismiss = () => a.run(async () => { await api(`/inbox/suggestions/${s.id}/dismiss`, { method: 'POST' }); done('Dismissed. The job was not changed.') })
  return (
    <li className="py-4" aria-label={`Email: ${s.subject}`}>
      <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
        <div className="min-w-0 flex-1 basis-[320px]">
          <p className="text-[14.5px]">
            <span className="font-semibold">{s.sure ? '' : 'Maybe: '}{SAYS[s.kind]}</span>
            {s.job && <> — {s.job.title} <span className="text-mute">at {s.job.company}</span></>}
          </p>
          <p className="mt-1 break-words text-[13px] text-ink-2">“{s.snippet}”</p>
          <p className="mt-1 break-words font-mono text-[11px] text-mute">{day(s.received_at)} · {s.sender} · {s.subject}{s.read_by === 'model' ? ' · sorted by the model' : ''}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button className={btnCls} disabled={a.busy || !job} onClick={accept}>
            {target && target.application_status === s.suggested_status ? 'Save next step' : `Mark ${appLabel(s.suggested_status).toLowerCase()}`}</button>
          <button className={btn2Cls} disabled={a.busy} onClick={dismiss}>Dismiss</button>
        </div>
      </div>
      {(!s.job || dated) && (
        <div className="mt-3 flex flex-wrap gap-4">
          {!s.job && <Field label="Which job?">
            <select className={inputCls + ' cursor-pointer'} value={job} onChange={e => setJob(e.target.value)}>
              <option value="">Choose…</option>{s.candidates.map(c => <option key={c.id} value={c.id}>{c.title} — {c.company}</option>)}
            </select></Field>}
          {dated && <>
            <Field label={s.kind === 'interview' ? 'Date' : 'Due'}><input type="date" className={inputCls + ' tabular-nums'} value={date} onChange={e => setDate(e.target.value)} /></Field>
            <Field label="Time"><input type="time" className={inputCls + ' tabular-nums'} value={time} disabled={!date} onChange={e => setTime(e.target.value)} /></Field>
          </>}
        </div>
      )}
      <Msg m={a.msg?.ok ? null : a.msg} />
    </li>
  )
}

/** Tracker: emails waiting for a yes or no. Takes no space when there are none. */
export function InboxSuggestions({ onChange }: { onChange: () => void }) {
  const [list, setList] = useState<Suggestion[]>([])
  const [note, setNote] = useState('')
  const load = useCallback(() => api<Suggestion[]>('/inbox/suggestions').then(setList).catch(() => {}), [])
  useEffect(() => { load(); const t = setInterval(load, 15000); return () => clearInterval(t) }, [load])
  if (!list.length) return note ? <div className="mb-4"><Msg m={{ ok: true, text: note }} /></div> : null
  return (
    <div role="region" aria-label="From your inbox" className="anim-in mb-4 rounded-xl border border-ink p-5">
      <div className="flex items-center justify-between"><Kicker className="text-ink">From your inbox</Kicker>
        <span className="rounded-md border border-hair bg-paper-2 px-2 py-0.5 font-mono text-[11px]">{list.length}</span></div>
      <ul className="divide-y divide-hair">{list.map(s => <Card key={s.id} s={s} done={n => { setNote(n); load(); onChange() }} />)}</ul>
      {note && <Msg m={{ ok: true, text: note }} />}
    </div>
  )
}

/* Setup 10 — Inbox ---------------------------------------------------------- */
const KEYS = ['imap_host', 'imap_port', 'imap_user', 'imap_password', 'imap_folder', 'inbox_interval_min', 'inbox_lookback_days', 'inbox_use_model']

export function InboxSection() {
  const [s, setS] = useState<any>(null)
  const [st, setSt] = useState<InboxStatus | null>(null)
  const a = useAction()
  const load = () => api<InboxStatus>('/inbox').then(setSt).catch(() => {})
  useEffect(() => { api('/settings').then(setS); load(); const t = setInterval(load, 5000); return () => clearInterval(t) }, [])
  const set = (k: string, num = false) => (e: { target: { value: string } }) => setS({ ...s, [k]: num ? +e.target.value : e.target.value })
  const save = () => api('/settings', { method: 'PUT', json: Object.fromEntries(KEYS.map(k => [k, s[k]])) })
  const scan = (again: boolean) => a.run(async () => {
    const r = await api(`/inbox/scan${again ? '?again=true' : ''}`, { method: 'POST' }); load()
    return `Opened ${r.read} email${r.read === 1 ? '' : 's'}: ${r.suggestions} to review in the Tracker${r.unmatched ? `, ${r.unmatched} about jobs that are not in Seeko` : ''}.`
  })
  return (
    <Section n="10" title="Inbox" note="Seeko finds replies from companies in your email and suggests the change; you accept it in the Tracker. It can only read: it never sends, moves, deletes or marks anything as read.">
      {!s ? <div className="h-32 bg-paper" /> : <>
        <div className="grid grid-cols-1 gap-x-8 gap-y-6 sm:grid-cols-2">
          <Field label="Email address"><input className={inputCls} type="email" autoComplete="off" value={s.imap_user} placeholder="you@gmail.com" onChange={set('imap_user')} /></Field>
          <Field label="App password" hint="Not your normal password. Gmail: turn on 2-Step Verification, then create one at myaccount.google.com/apppasswords.">
            <input className={inputCls + ' font-mono text-[13px]'} type="password" autoComplete="new-password" value={s.imap_password} onChange={set('imap_password')} /></Field>
          <Field label="IMAP server" hint="Gmail: imap.gmail.com · iCloud: imap.mail.me.com · Fastmail: imap.fastmail.com">
            <input className={inputCls + ' font-mono text-[13px]'} value={s.imap_host} onChange={set('imap_host')} /></Field>
          <div className="grid grid-cols-2 gap-x-4">
            <Field label="Port"><input type="number" className={inputCls + ' tabular-nums'} value={s.imap_port} onChange={set('imap_port', true)} /></Field>
            <Field label="Folder"><input className={inputCls} value={s.imap_folder} onChange={set('imap_folder')} /></Field>
          </div>
          <Field label="Check every, minutes" hint="0 = only when you press Check now."><input type="number" min={0} max={1440} className={inputCls + ' tabular-nums'} value={s.inbox_interval_min} onChange={set('inbox_interval_min', true)} /></Field>
          <Field label="First read goes back, days"><input type="number" min={1} max={365} className={inputCls + ' tabular-nums'} value={s.inbox_lookback_days} onChange={set('inbox_lookback_days', true)} /></Field>
        </div>
        <div className="mt-6">
          <Check checked={s.inbox_use_model} onChange={v => setS({ ...s, inbox_use_model: v })}>Let the model read unclear emails</Check>
          <p className="mt-1 max-w-[72ch] text-[12px] text-mute">Off: emails are sorted by rules on this computer. On: when the rules are unsure about an email that matches one of your jobs, its sender, subject and text go to the model from section 01.</p>
        </div>
        {st?.configured && <p className="mt-6 font-mono text-[12px] text-ink-2">
          {st.scanning ? 'Reading…' : st.last_scan_at ? `Last read ${new Date(st.last_scan_at + 'Z').toLocaleString()}` : 'Not read yet'} · {st.pending} to review · {st.stored} extract{st.stored === 1 ? '' : 's'} stored</p>}
        {st?.last_error && <Msg m={{ ok: false, text: st.last_error + (st.paused ? ' Not trying again until you change it.' : '') }} />}
        <div className="mt-6 flex flex-wrap gap-3">
          <button className={btnCls} disabled={a.busy || !s.imap_user || !s.imap_password} onClick={() => a.run(async () => {
            await save(); const r = await api('/inbox/test', { method: 'POST' }); load(); return `Connected: “${r.folder}” opened read-only.` })}>Save &amp; test</button>
          <button className={btn2Cls} disabled={a.busy || !st?.configured} onClick={() => scan(false)}>Check now</button>
          <button className={btn2Cls} disabled={a.busy || !st?.configured} title="Use after adding jobs you applied to earlier" onClick={() => scan(true)}>Read the last {st ? s.inbox_lookback_days : ''} days again</button>
          <button className={btn2Cls} disabled={a.busy || !st?.configured} onClick={() => confirm('Forget the app password and delete every stored email extract? Changes you accepted stay.') && a.run(async () => {
            const r = await api('/inbox/disconnect', { method: 'POST' }); setS({ ...s, imap_password: '' }); load(); return `Disconnected. ${r.deleted} extract(s) deleted. Remove the app password at your email provider too.` })}>Disconnect</button>
        </div>
        <Msg m={a.msg} />
      </>}
    </Section>
  )
}
