import { useEffect, useRef, useState } from 'react'
import { api, type Contact, type Finding, type JobContact, type JobDetail } from './api'
import { Check, Field, Kicker, Msg, Section, areaCls, btn2Cls, btnCls, inputCls, linkBtnCls, toast, useAction } from './ui'

/* ── Why this job: reasons, facts from the posting, freshness ─────────────── */
const MARK: Record<Finding['level'], [string, string, string]> = {   // black & white: shape, not colour
  break: ['!', 'deal-breaker', 'bg-ink text-paper'], warn: ['!', 'check this', 'border border-ink'],
  good: ['✓', 'good', ''], info: ['·', 'note', 'text-mute'],
}
const Row = ({ level, text, quote }: { level: Finding['level']; text: string; quote?: string }) => {
  const [m, label, cls] = MARK[level]
  return (
    <li className="flex gap-3 py-2 text-[14px]">
      <span aria-label={label} className={`mt-[2px] flex h-4 w-4 shrink-0 items-center justify-center rounded-full text-[10px] font-bold ${cls}`}>{m}</span>
      <span className="min-w-0"><span className={level === 'break' ? 'font-semibold' : ''}>{text}</span>
        {quote && <span className="block break-words text-[12.5px] text-mute">“{quote}”</span>}</span>
    </li>
  )
}

export function WhyPanel({ d, reload }: { d: JobDetail; reload: () => void }) {
  const a = useAction()
  const facts: { level: Finding['level']; text: string; quote?: string }[] = [...d.fit.findings, ...d.freshness]
  return (
    <section className="mt-10 border-t border-ink pt-3" aria-label="Why this job">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <Kicker>Why this job</Kicker>
        <button className={linkBtnCls} disabled={a.busy} title="Asks the model to compare the description with your base résumé again"
          onClick={() => a.run(async () => { const r = await api(`/jobs/${d.id}/score`, { method: 'POST' }); reload(); return `Scored ${r.score}.` })}>
          {a.busy ? 'Scoring…' : d.score == null ? 'Score now' : 'Score again'}</button>
      </div>
      <div className="mt-3 grid grid-cols-1 gap-x-8 gap-y-6 md:grid-cols-2">
        <div>
          <p className="text-[16px] leading-relaxed">{d.fit.reasoning || <span className="text-mute">{d.score == null ? 'Not scored yet.' : 'Scored before Seeko kept the reasons. Score it again to see them.'}</span>}</p>
          {d.fit.matched.length > 0 && <>
            <Kicker className="mt-4 block">Matches your résumé</Kicker>
            <ul className="mt-2 flex flex-wrap gap-1.5">{d.fit.matched.map(k => <li key={k} className="rounded-full border border-hair px-2.5 py-0.5 text-[12.5px]">{k}</li>)}</ul>
          </>}
        </div>
        <div>
          <Kicker>From the posting</Kicker>
          <ul aria-label="From the posting" className="mt-1 divide-y divide-hair">{facts.map((f, i) => <Row key={i} {...f} />)}</ul>
        </div>
      </div>
      <Msg m={a.msg} />
    </section>
  )
}

/* ── People you know there ────────────────────────────────────────────────── */
export const RELATIONS: [string, string][] = [['colleague', 'Worked together'], ['classmate', 'Studied together'], ['friend', 'Friend'],
  ['recruiter', 'Recruiter'], ['met', 'Met once'], ['', 'Other']]
const STATES: [string, string][] = [['', 'Not decided'], ['asked', 'Asked'], ['agreed', 'Agreed to refer'], ['referred', 'Referred you'],
  ['declined', 'Declined'], ['not_asking', 'Not asking']]

function Person({ c, job, reload }: { c: JobContact; job: string; reload: () => void }) {
  const [open, setOpen] = useState(false)
  const [text, setText] = useState(c.draft.text)
  const set = async (state: string) => {
    try { await api(`/jobs/${job}/referrals/${c.id}`, { method: 'PUT', json: { state: state || null } }); reload() } catch (e: any) { toast(e.message, false) }
  }
  const copy = async () => { try { await navigator.clipboard.writeText(text); toast('Copied. Send it yourself, then mark it as asked.') } catch { toast('Copying is blocked here: select the text instead.', false) } }
  return (
    <li className="py-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <span className="min-w-0 text-[14.5px]">
          {c.link ? <a className="font-semibold underline decoration-hair underline-offset-4 hover:decoration-ink" href={c.link} target="_blank" rel="noreferrer">{c.name}</a> : <span className="font-semibold">{c.name}</span>}
          <span className="block text-[12.5px] text-mute">{[c.role, c.relation && RELATIONS.find(r => r[0] === c.relation)?.[1]].filter(Boolean).join(' · ')}</span>
        </span>
        <span className="flex items-center gap-2">
          <button className={btn2Cls} aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Close' : 'Draft message'}</button>
          <select aria-label={`Referral from ${c.name}`} className={inputCls + ' !w-auto cursor-pointer !py-1.5 text-[13px]'} value={c.state ?? ''} onChange={e => set(e.target.value)}>
            {STATES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
          </select>
        </span>
      </div>
      {open && <div className="anim-fade mt-3">
        <textarea aria-label={`Message to ${c.name}`} className={areaCls} rows={10} value={text} onChange={e => setText(e.target.value)} />
        <div className="mt-2 flex flex-wrap items-center gap-3">
          <button className={btnCls} onClick={copy}>Copy</button>
          {c.email && <a className={btn2Cls} href={`mailto:${encodeURIComponent(c.email)}?subject=${encodeURIComponent(c.draft.subject)}&body=${encodeURIComponent(text)}`}>Open in email</a>}
          <span className="text-[12px] text-mute">Seeko never sends it.</span>
        </div>
      </div>}
    </li>
  )
}

function ContactForm({ company, onSaved }: { company?: string; onSaved: (c: Contact) => void }) {
  const blank = { name: '', company: company ?? '', role: '', relation: '', email: '', link: '' }
  const [c, setC] = useState(blank)
  const a = useAction()
  const set = (k: keyof typeof blank) => (e: { target: { value: string } }) => setC({ ...c, [k]: e.target.value })
  return (
    <form onSubmit={e => { e.preventDefault(); a.run(async () => { const r = await api<Contact>('/contacts', { method: 'POST', json: c }); setC(blank); onSaved(r); return `${r.name} added.` }) }}>
      <div className="grid grid-cols-1 gap-x-6 gap-y-4 sm:grid-cols-2 xl:grid-cols-3">
        <Field label="Name"><input required className={inputCls} value={c.name} onChange={set('name')} /></Field>
        <Field label="Company"><input required className={inputCls} value={c.company} onChange={set('company')} /></Field>
        <Field label="How you know them"><select className={inputCls + ' cursor-pointer'} value={c.relation} onChange={set('relation')}>{RELATIONS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></Field>
        <Field label="Their role"><input className={inputCls} value={c.role} onChange={set('role')} /></Field>
        <Field label="Email"><input type="email" className={inputCls} value={c.email} onChange={set('email')} /></Field>
        <Field label="Profile link"><input type="url" className={inputCls} value={c.link} placeholder="https://linkedin.com/in/…" onChange={set('link')} /></Field>
      </div>
      <button className={btn2Cls + ' mt-4'} disabled={a.busy}>Add contact</button>
      <Msg m={a.msg} />
    </form>
  )
}

export function PeoplePanel({ d, reload }: { d: JobDetail; reload: () => void }) {
  const [adding, setAdding] = useState(false)
  return (
    <section id="people" className="mt-10 scroll-mt-24 border-t border-ink pt-3" aria-label="People you know">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <Kicker>People you know at {d.company || 'this company'}</Kicker>
        <button className={linkBtnCls} aria-expanded={adding} onClick={() => setAdding(!adding)}>{adding ? 'Close' : 'Add someone'}</button>
      </div>
      {d.contacts.length ? <ul className="mt-1 divide-y divide-hair">{d.contacts.map(c => <Person key={c.id} c={c} job={d.id} reload={reload} />)}</ul>
        : !adding && <p className="mt-3 text-[14px] text-mute">Nobody yet. Add someone, or import your LinkedIn connections under <a className="text-ink underline underline-offset-4" href="#setup">Setup → Contacts</a>.</p>}
      {adding && <div className="anim-fade mt-4"><ContactForm company={d.company} onSaved={() => { setAdding(false); reload() }} /></div>}
    </section>
  )
}

/* ── Setup 04: deal-breakers ──────────────────────────────────────────────── */
const LEVELS: [string, string][] = [['intern', 'Internship'], ['junior', 'Junior'], ['mid', 'Mid-level'], ['senior', 'Senior'], ['lead', 'Lead / staff / principal'], ['manager', 'Manager']]

export function DealBreakers({ v, set, needsSponsorship, phrases }: { v: any; set: (v: any) => void; needsSponsorship: boolean; phrases: React.ReactNode }) {
  const num = (k: string) => (e: { target: { value: string } }) => set({ ...v, [k]: Math.max(0, Math.round(+e.target.value)) })
  return <>
    <Kicker className="mt-10 block border-b border-ink pb-2">Deal-breakers</Kicker>
    <p className="mt-2 max-w-[72ch] text-[13px] text-mute">Jobs that cross one of these are skipped before the model reads them, with the reason shown. Only what a posting states counts: no salary listed is never a problem. You can bring any job back with Retry, and jobs you add yourself are never skipped.</p>
    <div className="mt-5 grid grid-cols-1 gap-x-8 gap-y-6 sm:grid-cols-2">
      <div className="grid grid-cols-[1fr_7rem] gap-x-4">
        <Field label="Minimum pay, a year" hint="Compared with the top of the range. 0 = off."><input type="number" min={0} step={1000} className={inputCls + ' tabular-nums'} value={v.min_salary} onChange={num('min_salary')} /></Field>
        <Field label="Currency"><select className={inputCls + ' cursor-pointer'} value={v.salary_currency} onChange={e => set({ ...v, salary_currency: e.target.value })}>
          {['USD', 'EUR', 'GBP', 'INR', 'CAD', 'AUD', 'SGD', 'CHF'].map(c => <option key={c}>{c}</option>)}</select></Field>
      </div>
      <Field label="Most years of experience asked" hint="Skip jobs that require more. 0 = off."><input type="number" min={0} max={50} className={inputCls + ' tabular-nums'} value={v.max_years} onChange={num('max_years')} /></Field>
      <fieldset><legend><Kicker>Levels to avoid</Kicker></legend>
        <div className="mt-3 flex flex-wrap gap-x-6 gap-y-2">{LEVELS.map(([k, l]) => (
          <Check key={k} checked={v.avoid_levels.includes(k)} onChange={on => set({ ...v, avoid_levels: on ? [...v.avoid_levels, k] : v.avoid_levels.filter((x: string) => x !== k) })}>{l}</Check>))}</div>
      </fieldset>
      <Field label="Words to avoid" hint="Comma-separated, e.g. security clearance, on-call.">{phrases}</Field>
      <div><Check checked={v.no_sponsorship} onChange={on => set({ ...v, no_sponsorship: on })}>Skip when the posting rules out visa sponsorship</Check>
        {v.no_sponsorship && !needsSponsorship && <p className="mt-1 text-[12px] text-mute">Works only with “Needs visa sponsorship” ticked under Candidate.</p>}</div>
    </div>
  </>
}

/* ── Setup 11: contacts ───────────────────────────────────────────────────── */
export function ContactsSection() {
  const [q, setQ] = useState('')
  const [r, setR] = useState<{ total: number; contacts: Contact[] } | null>(null)
  const file = useRef<HTMLInputElement>(null)
  const a = useAction()
  const load = () => api('/contacts?limit=50&q=' + encodeURIComponent(q)).then(setR).catch(() => {})
  useEffect(() => { const t = setTimeout(load, 200); return () => clearTimeout(t) }, [q])   // eslint-disable-line react-hooks/exhaustive-deps
  const upload = (f?: File) => f && a.run(async () => {
    const body = new FormData(); body.append('file', f)
    const x = await api('/contacts/import', { method: 'POST', body }); load(); if (file.current) file.current.value = ''
    return `${x.added} added, ${x.updated} updated${x.skipped ? `, ${x.skipped} without a company skipped` : ''}.`
  })
  return (
    <Section n="11" title="Contacts" note="People you know at companies. When a job is at one of them, Seeko suggests asking for a referral first. Contacts stay in your database: they are never sent to the model, Notion or anyone else.">
      <div className="flex flex-wrap items-center gap-4">
        <input ref={file} type="file" accept=".csv,text/csv" aria-label="LinkedIn Connections.csv" className="hidden" onChange={e => upload(e.target.files?.[0])} />
        <button className={btnCls} disabled={a.busy} onClick={() => file.current?.click()}>{a.busy ? 'Importing…' : 'Import LinkedIn connections'}</button>
        <span className="max-w-[60ch] text-[12px] text-mute">Choose Connections.csv from your own data export: LinkedIn → Settings → Data privacy → Get a copy of your data → Connections.</span>
      </div>
      <Msg m={a.msg} />
      <details className="mt-6"><summary className="cursor-pointer text-[14px] font-medium">Add one by hand</summary><div className="mt-4"><ContactForm onSaved={load} /></div></details>
      <div className="mt-6"><input className={inputCls} type="search" aria-label="Search contacts" placeholder="Search name, company or role" value={q} onChange={e => setQ(e.target.value)} /></div>
      <ul aria-label="Contacts" className="mt-3 max-h-[420px] divide-y divide-hair overflow-auto">
        {r?.contacts.map(c => (
          <li key={c.id} className="flex items-center justify-between gap-4 py-2.5 text-[14px]">
            <span className="min-w-0"><span className="font-semibold">{c.name}</span> <span className="text-mute">{[c.role, c.company].filter(Boolean).join(' · ')}</span></span>
            <button className={linkBtnCls + ' shrink-0'} aria-label={`Delete ${c.name}`} onClick={() => confirm(`Delete ${c.name}?`) && api(`/contacts/${c.id}`, { method: 'DELETE' }).then(load).catch(e => toast(e.message, false))}>Delete</button>
          </li>))}
      </ul>
      {r && <p className="mt-3 text-[12px] text-mute">{r.total ? `${r.total} contact${r.total === 1 ? '' : 's'}${r.total > r.contacts.length ? `, first ${r.contacts.length} shown` : ''}` : q ? 'No match.' : 'No contacts yet.'}</p>}
    </Section>
  )
}
