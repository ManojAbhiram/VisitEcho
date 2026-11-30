import { useEffect, useRef, useState } from 'react'
import { ArrowLeft, ArrowRight, CalendarClock, ChevronRight, CircleAlert, ClipboardCheck, ListFilter, LogOut, Plus, Stethoscope, Users } from 'lucide-react'
import { api, linkFor, message } from '../api.js'
import { Button, CopyLink, Dialog, Feedback, Header, Loading, languages } from '../components/ui.jsx'
import { useSnapshot } from '../lib/use-snapshot.js'

const statusLabels = {
  invited: 'Invitation sent', intake: 'In intake', urgent: 'Nurse review',
  consult: 'Ready for consult', teach_back: 'Teach-back', review: 'Teach-back review',
  complete: 'Complete', declined: 'Declined', deleted: 'Deleted',
}

function Status({ value }) {
  return <span className={`badge status status-${value}`}><i />{statusLabels[value] || 'Waiting'}</span>
}

function SignIn({ config, onSignIn }) {
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event) {
    event.preventDefault()
    setError('')
    setBusy(true)
    try {
      onSignIn(await api('/staff/login', { body: { password } }))
    } catch (problem) {
      setError(message(problem))
    } finally {
      setBusy(false)
    }
  }

  return <><Header config={config} section="Staff workspace" /><main className="single login">
    <form className="panel form" onSubmit={submit}>
      <span className="panel-icon"><Stethoscope size={23} /></span>
      <h1>Clinic staff sign-in</h1>
      <p className="muted">Create patient links, review intake, and confirm care plans.</p>
      <label>Staff password<input type="password" autoComplete="current-password" required value={password} onChange={event => setPassword(event.target.value)} /></label>
      <Feedback error>{error}</Feedback>
      <button className="button primary" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}<ArrowRight size={19} /></button>
    </form>
  </main></>
}

const blankItem = () => ({ id: crypto.randomUUID(), title: '', source: '', text: '', dose: '', timing: '', follow_up: '', critical: false })

function PlanEditor({ visit, run, busy, canConfirm }) {
  const initial = visit.draft || visit.plan
  const [items, setItems] = useState(() => initial?.items?.length ? initial.items : [blankItem()])
  const [language, setLanguage] = useState(initial?.language || visit.language || 'en')
  const dirty = useRef(false)
  const baseline = useRef(initial?.version)
  useEffect(() => {
    if (!dirty.current && baseline.current !== initial?.version) {
      baseline.current = initial?.version
      setItems(initial?.items?.length ? initial.items : [blankItem()])
      setLanguage(initial?.language || visit.language || 'en')
    }
  }, [initial, visit.language])
  function change(index, key, value) {
    dirty.current = true
    setItems(old => old.map((item, position) => position === index ? { ...item, [key]: value } : item))
  }
  async function save(event) {
    event.preventDefault()
    const result = await run('/plan', { action: 'save', items, language, version: baseline.current })
    if (result) {
      baseline.current = result.draft?.version
      setItems(result.draft?.items || items)
      dirty.current = false
    }
  }
  async function confirm() {
    const result = await run('/plan', { action: 'confirm', version: visit.draft.version })
    if (result) {
      baseline.current = result.plan?.version
      dirty.current = false
    }
  }
  return <section className="detail-section">
    <div className="detail-heading"><div><h3>Care plan</h3><p>Review the exact wording the patient will receive.</p></div>{visit.plan && <span className="badge status-complete">Confirmed v{visit.plan.version}</span>}</div>
    <form className="form" onSubmit={save}>
      <label>Plan language<select value={language} onChange={event => { dirty.current = true; setLanguage(event.target.value) }}>{Object.entries(languages).map(([key, name]) => <option key={key} value={key}>{name}</option>)}</select></label>
      {items.map((item, index) => <fieldset key={item.id} className="plan-item">
        <legend>{items.length === 1 ? 'Instruction' : 'Instruction ' + (index + 1)}</legend>
        <label>Instruction title<input required value={item.title} onChange={event => change(index, 'title', event.target.value)} /></label>
        <div className="comparison">
          <label>Clinician’s source wording<textarea value={item.source || ''} onChange={event => change(index, 'source', event.target.value)} rows="3" /></label>
          <label>Patient-facing instruction<textarea required value={item.text} onChange={event => change(index, 'text', event.target.value)} rows="3" /></label>
        </div>
        <div className="three-fields">{[['dose', 'Dose'], ['timing', 'Timing'], ['follow_up', 'Follow-up']].map(([key, name]) => <label key={key}>{name}<input value={item[key] || ''} onChange={event => change(index, key, event.target.value)} /></label>)}</div>
        <label className="check"><input type="checkbox" checked={Boolean(item.critical)} onChange={event => change(index, 'critical', event.target.checked)} /> Critical detail</label>
        {items.length > 1 && <Button variant="subtle" onClick={() => { dirty.current = true; setItems(old => old.filter((_, i) => i !== index)) }}>Remove instruction</Button>}
      </fieldset>)}
      <div className="actions">
        <Button icon={Plus} onClick={() => { dirty.current = true; setItems(old => [...old, blankItem()]) }}>Add instruction</Button>
        <button className="button secondary" disabled={busy}>Save draft</button>
        {visit.draft && canConfirm && <Button variant="primary" icon={ClipboardCheck} disabled={busy || dirty.current} onClick={confirm}>Confirm plan v{visit.draft.version}</Button>}
      </div>
    </form>
  </section>
}

function VisitDetail({ visit, run, busy, error, canConfirm, onBack, onReturning }) {
  const [reason, setReason] = useState('')
  const [replacement, setReplacement] = useState('')
  const summarySlots = Object.entries(visit.doctor_summary?.slots || {})
  return <article className="panel visit-detail" aria-label="Visit details">
    <div className="detail-top">
      <Button className="button subtle back-to-queue" icon={ArrowLeft} onClick={onBack}>Back to queue</Button>
      <div className="detail-heading"><div><span className="overline">VISIT {visit.reference}</span><h2>{visit.name || 'Clinic visit'}</h2></div><Status value={visit.status} /></div>
      {visit.consent && <p className="muted">Consent recorded · {languages[visit.language] || 'English'}</p>}
      <Feedback error>{error}</Feedback>
    </div>
    {visit.alert && visit.alert.status !== 'resolved' && <section className="detail-section urgent-section"><div className="detail-heading"><div><h3><CircleAlert size={19} /> Nurse review required</h3><p>{visit.alert.reason}</p></div></div>
      <div className="actions">{visit.alert.status !== 'acknowledged' && <Button disabled={busy} onClick={() => run('/handoff', { action: 'acknowledge' })}>Acknowledge</Button>}<Button disabled={busy} onClick={() => run('/handoff', { action: 'resume' })}>Resume intake</Button><Button variant="danger" disabled={busy} onClick={() => run('/handoff', { action: 'consult' })}>Move to consultation</Button></div></section>}
    <section className="detail-section">
      <div><h3>Patient-reported intake</h3><p>{visit.doctor_summary?.disclaimer || 'Patient-reported information, not a diagnosis.'}</p></div>
      {summarySlots.length ? <dl className="intake-list">{summarySlots.map(([field, slot]) => <div key={field}>
        <dt>{slot.label}</dt>
        <dd><strong lang={slot.language}>{slot.text}</strong>
          {slot.uncertain && <span>Needs confirmation</span>}
          {slot.transcript && <span>{slot.source === 'verbatim' ? 'Verbatim transcript' : 'Speech service transcript'} · <span className="inline-text" lang={slot.language}>{slot.transcript}</span></span>}
          {slot.translation && <span lang="en">{slot.translation_scope === 'answer' ? 'Full answer translation' : 'Translation'} · {slot.translation}</span>}
          {visit.assisted && slot.speaker && <span>{slot.speaker === 'caregiver' ? 'Answered by caregiver' : 'Answered by patient'}</span>}
        </dd>
      </div>)}</dl> : <p className="muted">No intake answers yet.</p>}
    </section>
    {visit.staff_question && <section className="detail-section"><h3>Patient question</h3><p>{visit.staff_question.text}</p><div className="actions"><Button disabled={busy} onClick={() => run('/resolve', { target: 'question', reason: 'Addressed by clinic staff.', version: visit.plan?.version })}>Mark question addressed</Button></div></section>}
    {visit.consent && !['intake', 'urgent'].includes(visit.status) && <PlanEditor visit={visit} run={run} busy={busy} canConfirm={canConfirm} />}
    {visit.plan && <section className="detail-section">
      <div className="detail-heading"><div><h3>Teach-back</h3><p>Compare each response with the confirmed instruction.</p></div></div>
      {visit.teach_back?.results?.length ? <div className="answers">{visit.teach_back.results.map((item, i) => <div className="answer" key={item.item_id + i}>
        <strong>{visit.plan.items.find(instruction => instruction.id === item.item_id)?.title || 'Instruction'}</strong>
        <span className="badge">{String(item.status).replaceAll('_', ' ')}</span>
        <p lang={item.language}>“{item.quote}”</p><span className="help">{item.reason}</span>
        {visit.assisted && <p className="help">{item.speaker === 'caregiver' ? 'Answered by caregiver' : 'Answered by patient'}</p>}
      </div>)}</div> : <p className="muted">No teach-back answers yet.</p>}
      {visit.status === 'review' && <form className="form review-form" onSubmit={async event => { event.preventDefault(); if (await run('/resolve', { reason, outcome: 'manual', version: visit.plan.version })) setReason('') }}>
        <label>Resolution or corrected response<textarea value={reason} onChange={event => setReason(event.target.value)} required rows="2" /></label>
        <button className="button primary" disabled={busy}>Record resolution <ClipboardCheck size={18} /></button>
      </form>}
    </section>}
    {visit.consent && <section className="detail-section">
      <h3>Visit access</h3><div className="actions"><Button disabled={busy} onClick={async () => {
        const result = await run('/replace', {})
        if (result?.patient_url) setReplacement(linkFor(result.patient_url))
      }}>Replace patient link</Button><Button onClick={onReturning}>Create returning visit</Button></div>
      {replacement && <CopyLink url={replacement} label="Replacement patient link" />}
    </section>}
  </article>
}

function Workspace({ config, session, onSignOut }) {
  const [selected, setSelected] = useState(null)
  const [open, setOpen] = useState(false)
  const [assisted, setAssisted] = useState(false)
  const [invitation, setInvitation] = useState('')
  const [filter, setFilter] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [inviteError, setInviteError] = useState('')
  const [lookupOpen, setLookupOpen] = useState(false)
  const [lookupReference, setLookupReference] = useState('')
  const [lookupResult, setLookupResult] = useState(undefined)
  const [lookupError, setLookupError] = useState('')
  const [lookingUp, setLookingUp] = useState(false)
  const queue = useSnapshot('/staff/visits', { token: session.token, interval: 2000 })
  const detail = useSnapshot(selected ? '/staff/visits/' + selected : null, { token: session.token, interval: 2000 })
  const selectedRow = useRef(null)
  const queueScroll = useRef(0)
  const queueRef = useRef(null)
  const visits = queue.data?.visits || []
  const filtered = visits.filter(visit => [visit.name, visit.reference, statusLabels[visit.status]].join(' ').toLowerCase().includes(filter.trim().toLowerCase()))
  const urgentCount = visits.filter(visit => visit.status === 'urgent').length
  useEffect(() => {
    if (queue.error?.status === 401 || detail.error?.status === 401) onSignOut()
  }, [queue.error, detail.error, onSignOut])

  function newInvitation() {
    setAssisted(false)
    setInvitation('')
    setInviteError('')
    setOpen(true)
  }

  function selectVisit(id) {
    queueScroll.current = queueRef.current.scrollTop
    setError('')
    setSelected(id)
  }

  async function findReturningVisit(event) {
    event.preventDefault()
    setLookingUp(true)
    setLookupError('')
    setLookupResult(undefined)
    try {
      const result = await api('/staff/patients?reference=' + encodeURIComponent(lookupReference.trim()), { token: session.token })
      setLookupResult(result.patients[0] || null)
    } catch (problem) {
      setLookupError(message(problem))
    } finally {
      setLookingUp(false)
    }
  }

  async function create(event) {
    event.preventDefault()
    setBusy(true)
    setInviteError('')
    try {
      const visit = await api('/staff/visits', { token: session.token, body: { assisted } })
      setInvitation(linkFor(visit.patient_url || '/visit/' + visit.patient_token))
      queue.refresh()
    } catch (problem) {
      setInviteError(message(problem))
    } finally {
      setBusy(false)
    }
  }

  async function run(path, body) {
    setBusy(true)
    setError('')
    try {
      const next = await api('/staff/visits/' + selected + path, { token: session.token, body })
      detail.update(next)
      queue.refresh()
      return next
    } catch (problem) {
      setError(message(problem))
      if (problem.status === 409) detail.refresh()
    } finally {
      setBusy(false)
    }
  }

  return <>
    <Header config={config} section="Staff workspace"><Button variant="subtle" icon={LogOut} onClick={() => { api('/staff/logout', { token: session.token, body: {} }).catch(() => {}); onSignOut() }}>Sign out</Button></Header>
    <main className="shell workspace">
      <div className="workspace-title"><div><span className="overline"><Users size={16} /> CLINIC WORKSPACE</span><h1>Visit queue</h1><p className="muted">Review patient intake, confirm plans, and resolve teach-back.</p></div><Button variant="primary" icon={Plus} onClick={() => newInvitation()}>Create visit link</Button></div>
      <div className="queue-summary" aria-label="Queue overview"><span><Users size={17} /> <strong>{visits.length}</strong> visits</span><span><CircleAlert size={17} /> <strong>{urgentCount}</strong> urgent</span><span><CalendarClock size={17} /> <strong>{visits.filter(visit => visit.status === 'review').length}</strong> teach-back reviews</span></div>
      <div className={'workspace-grid ' + (selected ? 'show-detail' : '')}>
        <section className="panel queue-panel" aria-label="Visit queue">
          <div className="queue-head"><h2>Visits</h2><label className="queue-filter"><ListFilter size={17} /><input aria-label="Filter visits" placeholder="Find a visit" value={filter} onChange={event => setFilter(event.target.value)} /></label><Button onClick={() => setLookupOpen(true)}>Find a returning patient</Button></div>
          <span className="sr-only" role="status">{urgentCount ? urgentCount + ' visits need urgent nurse review.' : ''}</span>
          {queue.error && <div className="queue-warning"><Feedback error>{queue.data ? 'Queue updates paused. Last update: ' + queue.lastUpdated?.toLocaleTimeString() : message(queue.error)}</Feedback><Button onClick={queue.refresh}>Retry queue</Button></div>}
          {!queue.data && !queue.error && <Loading>Loading visits…</Loading>}
          {queue.data && !visits.length && <div className="blank"><span className="panel-icon"><Users size={22} /></span><h3>No visits in the queue</h3><Button variant="primary" icon={Plus} onClick={() => newInvitation()}>Create visit link</Button></div>}
          {!!visits.length && !filtered.length && <div className="blank"><p>No visits match this search.</p><Button onClick={() => setFilter('')}>Clear filter</Button></div>}
          <ul className="queue-rows" ref={queueRef}>{filtered.map(visit => <li key={visit.id}>
            <button ref={visit.id === selected ? selectedRow : null} type="button" data-visit-id={visit.id} className={'queue-row ' + (visit.id === selected ? 'selected' : '')} onClick={() => selectVisit(visit.id)} aria-current={visit.id === selected || undefined}>
              <span><strong>{visit.name || 'Clinic visit'}</strong><small>Visit {visit.reference}</small></span><Status value={visit.status} /><ChevronRight size={16} />
            </button>
          </li>)}</ul>
        </section>
        <div className="detail-column">
          {!selected ? <section className="panel blank detail-empty"><span className="panel-icon"><Stethoscope size={23} /></span><h2>Select a visit</h2><p className="muted">Intake, confirmed plans, and teach-back appear here.</p></section> : detail.data?.id === selected ? <VisitDetail key={selected} visit={detail.data} run={run} busy={busy} error={error || (detail.error && message(detail.error))} canConfirm={session.staff?.can_confirm !== false} onReturning={newInvitation} onBack={() => {
            const previous = selected
            setSelected(null)
            requestAnimationFrame(() => {
              if (queueRef.current) queueRef.current.scrollTop = queueScroll.current
              queueRef.current?.querySelector(`[data-visit-id="${CSS.escape(previous)}"]`)?.focus()
            })
          }} /> : <section className="panel">{detail.error ? <div className="blank"><Feedback error>{message(detail.error)}</Feedback><Button onClick={detail.refresh}>Retry visit</Button><Button onClick={() => setSelected(null)}>Back to queue</Button></div> : <Loading>Opening visit…</Loading>}</section>}
        </div>
      </div>
    </main>
    <Dialog open={lookupOpen} onClose={() => setLookupOpen(false)} title="Find a returning patient">
      <form className="form" onSubmit={findReturningVisit}>
        <label>Previous visit reference<input value={lookupReference} placeholder="VE-…" maxLength={32} required disabled={lookingUp} onChange={event => { setLookupReference(event.target.value); setLookupResult(undefined); setLookupError('') }} /></label>
        <button className="button primary" disabled={lookingUp || !lookupReference.trim()}>{lookingUp ? 'Searching…' : 'Find visit'}</button>
      </form>
      <Feedback error>{lookupError}</Feedback>
      {lookupResult === null && <Feedback>No visit matches this reference.</Feedback>}
      {lookupResult && <div className="actions"><Button onClick={() => { setLookupOpen(false); selectVisit(lookupResult.id) }}>Open visit {lookupResult.reference}</Button></div>}
    </Dialog>
    <Dialog open={open} onClose={() => setOpen(false)} title={invitation ? 'Visit link ready' : 'Create a visit link'}>
      {invitation ? <><p className="muted">Give this private link to the patient to open on their device.</p><CopyLink url={invitation} /><Button onClick={() => setOpen(false)}>Done</Button></> : <form className="form" onSubmit={create}><p className="muted">The visit record is created after the invitation is accepted.</p><label className="check"><input type="checkbox" checked={assisted} onChange={event => setAssisted(event.target.checked)} /> Staff authorized caregiver assistance</label><Feedback error>{inviteError}</Feedback><button className="button primary" disabled={busy}>{busy ? 'Creating…' : 'Create link'} <ArrowRight size={18} /></button></form>}
    </Dialog>
  </>
}

export function Staff({ config }) {
  const [session, setSession] = useState(() => {
    try { return JSON.parse(sessionStorage.getItem('visitecho-staff')) } catch { return null }
  })
  function signIn(next) {
    sessionStorage.setItem('visitecho-staff', JSON.stringify(next))
    setSession(next)
  }
  function signOut() {
    sessionStorage.removeItem('visitecho-staff')
    setSession(null)
  }
  return session?.token ? <Workspace config={config} session={session} onSignOut={signOut} /> : <SignIn config={config} onSignIn={signIn} />
}
