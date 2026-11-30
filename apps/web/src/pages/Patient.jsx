import { useEffect, useRef, useState } from 'react'
import { ArrowRight, AudioLines, Calendar, CircleAlert, CircleCheck, Clock3, Download, HeartHandshake, Keyboard, MessageCircle, Play, Share2, ShieldCheck, Trash2, Volume2 } from 'lucide-react'
import gsap from 'gsap'
import { useGSAP } from '@gsap/react'
import { api, linkFor, message } from '../api.js'
import { Button, CopyLink, Dialog, Feedback, Header, LanguagePicker, Loading, Spotlight } from '../components/ui.jsx'
import { useSnapshot } from '../lib/use-snapshot.js'
import { VoiceCapture } from '../components/VoiceCapture.jsx'

const copy = {
  en: { welcome: 'Start your clinic visit', consent: 'With your permission, VisitEcho records your answers as text and shares them with clinic staff for this visit.', agree: 'I agree', decline: 'Decline', read: 'Hear the consent', consentVoice: 'Consent by voice', answer: 'Your answer', continue: 'Continue', confirmed: 'Your care plan', repeat: 'Say this back in your own words.', handoff: 'Please tell the nurse now', wait: 'Please wait for clinic staff.', sent: 'Your answers were sent', listen: 'Hear the question' },
  te: { welcome: 'మీ క్లినిక్ సందర్శనను ప్రారంభించండి', consent: 'మీ అనుమతితో, VisitEcho మీ సమాధానాలను వచనంగా నమోదు చేసి ఈ సందర్శన కోసం క్లినిక్ సిబ్బందితో పంచుకుంటుంది.', agree: 'నేను అంగీకరిస్తున్నాను', decline: 'తిరస్కరించండి', read: 'సమ్మతి వివరాలు వినండి', consentVoice: 'మాట్లాడి సమ్మతి ఇవ్వండి', answer: 'మీ సమాధానం', continue: 'కొనసాగించండి', confirmed: 'మీ సంరక్షణ ప్రణాళిక', repeat: 'దీన్ని మీ మాటల్లో చెప్పండి.', handoff: 'దయచేసి నర్సుకు ఇప్పుడే చెప్పండి', wait: 'దయచేసి క్లినిక్ సిబ్బంది కోసం వేచి ఉండండి.', sent: 'మీ సమాధానాలు పంపబడ్డాయి', listen: 'ప్రశ్నను వినండి' },
  hi: { welcome: 'अपनी क्लिनिक यात्रा शुरू करें', consent: 'आपकी अनुमति से, VisitEcho आपके जवाब लिखकर इस मुलाक़ात के लिए क्लिनिक कर्मियों के साथ साझा करता है।', agree: 'मैं सहमत हूँ', decline: 'अस्वीकार करें', read: 'सहमति की जानकारी सुनें', consentVoice: 'बोलकर सहमति दें', answer: 'आपका जवाब', continue: 'जारी रखें', confirmed: 'आपकी देखभाल योजना', repeat: 'इसे अपने शब्दों में दोहराएँ।', handoff: 'कृपया अभी नर्स को बताएं', wait: 'कृपया क्लिनिक कर्मियों की प्रतीक्षा करें।', sent: 'आपके जवाब भेज दिए गए', listen: 'प्रश्न सुनें' },
}

function PromptAudio({ endpoint, language, label, url }) {
  const player = useRef(null)
  const [error, setError] = useState('')
  useEffect(() => () => player.current?.pause(), [])
  async function play() {
    setError('')
    player.current?.pause()
    player.current = new Audio(url || endpoint + '/prompt-audio?language=' + language)
    try { await player.current.play() } catch { setError('Audio is unavailable. You can read the text on this screen.') }
  }
  return <div><Button icon={Volume2} onClick={play}>{label}</Button><Feedback error>{error}</Feedback></div>
}

function StatusScreen({ icon: Icon, title, children, urgent = false }) {
  return <section className={'panel status-panel ' + (urgent ? 'urgent-section' : '')}><span className="panel-icon"><Icon size={27} /></span><h1>{title}</h1>{children}</section>
}

function Consent({ endpoint, visit, language, setLanguage, run, busy, simulated }) {
  const [voice, setVoice] = useState(false)
  const [person, setPerson] = useState('patient')
  const labels = copy[language]
  function submit(action, method, operation_id) {
    return run('/consent', { action, method, language, person, operation_id })
  }
  return <section className="panel patient-panel welcome-panel">
    <Spotlight />
    <div className="patient-content" lang={language}>
      <span className="panel-icon"><ShieldCheck size={25} /></span>
      <h1>{labels.welcome}</h1>
      <LanguagePicker value={language} onChange={setLanguage} />
      <p>{labels.consent}</p>
      <PromptAudio endpoint={'/api' + endpoint} language={language} label={labels.read} />
      {(visit.assisted || visit.caregiver_assisted) && <label>Who is giving consent?<select value={person} onChange={event => setPerson(event.target.value)}><option value="patient">Patient</option><option value="caregiver">Authorized caregiver</option></select></label>}
      {voice && <VoiceCapture endpoint={endpoint} purpose="consent" language={language} simulated={simulated} scenario="affirmative" onType={() => setVoice(false)} onResult={result => {
        if (result.consent_action) return submit(result.consent_action, 'voice', result.speech_id)
        setVoice(false)
      }} />}
      <div className="actions"><Button variant="primary" icon={ArrowRight} disabled={busy} onClick={() => submit('accept', 'tap')}>{labels.agree}</Button><Button disabled={busy} onClick={() => setVoice(value => !value)}>{labels.consentVoice}</Button><Button variant="subtle" disabled={busy} onClick={() => submit('decline', 'tap')}>{labels.decline}</Button></div>
    </div>
  </section>
}

function Answer({ endpoint, language, interfaceLanguage, prompt, version, purpose, simulated, busy, onAnswer, onVisit, assisted }) {
  const [mode, setMode] = useState('voice')
  const [answer, setAnswer] = useState('')
  const [source, setSource] = useState(null)
  const [speaker, setSpeaker] = useState('patient')
  const operation = useRef(null)
  const labels = copy[interfaceLanguage]
  function result(next) {
    if (next.visit) onVisit(next.visit)
    if (next.text) {
      operation.current = next.speech_id || null
      setSource(next)
      setAnswer(next.text)
      setMode('review')
    }
  }

  async function submit(event) {
    event.preventDefault()
    const text = answer.trim()
    if (!text || busy) return
    const operationId = operation.current || crypto.randomUUID()
    operation.current = operationId
    const success = await onAnswer({ text, language: source?.language || language, operation_id: operationId, speech_id: source?.speech_id, transcript: source?.transcript, source: source?.source || 'typed', speaker })
    if (success) {
      setAnswer('')
      setSource(null)
      setMode('voice')
      operation.current = null
    }
  }

  return <div className="answer-control" lang={interfaceLanguage}>
    {assisted && <label>Who is answering?<select value={speaker} onChange={event => setSpeaker(event.target.value)}><option value="patient">Patient</option><option value="caregiver">Caregiver</option></select></label>}
    {mode === 'voice' ? <VoiceCapture endpoint={endpoint} purpose={purpose} language={language} prompt={prompt} version={version} simulated={simulated} scenario={purpose === 'teach-back' ? 'teach-back' : 'routine'} onResult={result} onType={() => setMode('type')} /> :
      <form className="form" onSubmit={submit}>
        {mode === 'review' && <p className="transcript"><strong>{source?.source === 'verbatim' ? 'Verbatim transcript' : 'Speech service transcript'}</strong><span lang={source?.language}>{source?.transcript || source?.text}</span></p>}
        <label>{mode === 'review' ? 'Patient-confirmed wording' : labels.answer}<textarea autoFocus value={answer} onChange={event => { setAnswer(event.target.value); if (!source) operation.current = null }} rows="4" required maxLength={1500} /></label>
        <div className="actions"><button className="button primary" disabled={busy || !answer.trim()}>{busy ? 'Saving…' : labels.continue}<ArrowRight size={17} /></button><Button variant="subtle" icon={Keyboard} disabled={busy} onClick={() => { setMode('voice'); setSource(null); setAnswer(''); operation.current = null }}>Use my voice</Button></div>
      </form>}
  </div>
}

function PlanAudio({ plan, onRetry, allowRetry = false }) {
  const audio = useRef(null)
  const [playing, setPlaying] = useState(false)
  const [error, setError] = useState('')
  useEffect(() => {
    const element = audio.current
    setPlaying(false)
    setError('')
    return () => element?.pause()
  }, [plan?.audio_url, plan?.version])
  if (!plan) return null
  const ready = plan.audio_status === 'ready' && plan.audio_url
  const failed = ['failed', 'error', 'unavailable'].includes(plan.audio_status)
  async function play() {
    if (!audio.current) return
    if (!audio.current.paused) {
      audio.current.pause()
      return
    }
    try { await audio.current.play() } catch { setError('Audio could not play. You can read the confirmed plan below.') }
  }
  return <div className="playback">
    {ready && <audio ref={audio} preload="none" src={plan.audio_url} onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)} onEnded={() => setPlaying(false)} />}
    <Button className="button primary voice-button" icon={playing ? AudioLines : Play} disabled={!ready && !(failed && allowRetry)} onClick={ready ? play : onRetry}>
      {ready ? (playing ? 'Pause playback' : 'Play my plan') : failed ? (allowRetry ? 'Retry plan audio' : 'Audio unavailable') : 'Preparing audio…'}
    </Button>
    {ready && <a className="button secondary" href={plan.audio_url} download={`visitecho-plan-v${plan.version}.wav`}><Download size={18} /> Download audio recap</a>}
    <Feedback error>{error}</Feedback>
  </div>
}

function PlanItems({ plan }) {
  return <ul className="plan-items" lang={plan.language}>{plan.items.map(item => <li key={item.id}><strong>{item.title}</strong><p>{item.text}</p>
    {(item.dose || item.timing || item.follow_up) && <div className="plan-fields">{[['Dose', item.dose], ['Timing', item.timing, Clock3], ['Follow-up', item.follow_up, Calendar]].filter(([, value]) => value).map(([name, value, Icon]) => <span key={name}><b>{Icon && <Icon size={14} aria-hidden="true" />} {name}</b>{value}</span>)}</div>}</li>)}</ul>
}

function Replay({ visit, endpoint, run, busy, notify, onDeleted }) {
  const [shareOpen, setShareOpen] = useState(false)
  const [deleteOpen, setDeleteOpen] = useState(false)
  const [questionOpen, setQuestionOpen] = useState(false)
  const [question, setQuestion] = useState('')
  const [reply, setReply] = useState(null)
  const [shareFeedback, setShareFeedback] = useState('')
  const plan = visit.plan
  async function ask(event, requestStaff = false) {
    event?.preventDefault()
    try {
      setReply(await api(endpoint + '/question', { body: { text: question, context: visit.status === 'complete' ? 'home' : 'clinic', request_staff: requestStaff, version: plan.version } }))
    } catch (problem) {
      notify(message(problem))
    }
  }

  return <section className="panel patient-panel replay-panel">
    <div className="patient-content">
      <span className="panel-icon"><ClipboardIcon /></span><div><h1>{copy[visit.language]?.confirmed || 'Your care plan'}</h1><p className="muted">Confirmed by clinic staff · Visit {visit.reference}</p></div>
      <PlanAudio plan={plan} allowRetry onRetry={() => run('/audio/retry', { version: plan.version })} />
      <PlanItems plan={plan} />
      <div className="actions">
        <Button icon={MessageCircle} onClick={() => setQuestionOpen(true)}>Ask about my plan</Button>
        {visit.status === 'complete' && <Button icon={Share2} onClick={() => { setShareFeedback(''); setShareOpen(true) }}>Share recap</Button>}
      </div>
      <Button className="button subtle delete-link" icon={Trash2} onClick={() => setDeleteOpen(true)}>Delete visit</Button>
    </div>
    <Dialog open={shareOpen} onClose={() => setShareOpen(false)} title="Share this care recap">
      <p className="muted">Anyone with this link can play the confirmed recap for up to seven days. You can revoke it at any time.</p>
      {visit.share?.url ? <><CopyLink url={linkFor(visit.share.url)} label="Caregiver link" /><Button variant="danger" disabled={busy} onClick={async () => { if (await run('/share', { action: 'revoke' })) setShareFeedback('The caregiver link was revoked.') }}>Revoke link</Button></> : <><PlanItems plan={plan} /><div className="actions"><Button onClick={() => setShareOpen(false)}>Cancel</Button><Button icon={Share2} variant="primary" disabled={busy} onClick={async () => { if (await run('/share', { action: 'create' })) setShareFeedback('Your caregiver link is ready.') }}>Create caregiver link</Button></div></>}
      <Feedback>{shareFeedback}</Feedback>
    </Dialog>
    <Dialog open={deleteOpen} onClose={() => setDeleteOpen(false)} title="Delete this visit?">
      <p className="muted">The private visit and caregiver links will stop working. This action cannot be undone.</p>
      <div className="actions"><Button onClick={() => setDeleteOpen(false)}>Keep visit</Button><Button variant="danger" icon={Trash2} disabled={busy} onClick={async () => { const result = await run('/delete', { confirm: true }, false); if (result) onDeleted(result) }}>{busy ? 'Deleting…' : 'Delete visit'}</Button></div>
    </Dialog>
    <Dialog open={questionOpen} onClose={() => setQuestionOpen(false)} title="Ask about your plan">
      <form className="form" onSubmit={ask}><label>Your question<input value={question} onChange={event => { setQuestion(event.target.value); setReply(null) }} required maxLength={1000} /></label><button className="button primary">Find an instruction</button></form>
      {reply && <><p role="status">{reply.answer}</p>{reply.item && <PromptAudio label="Hear this instruction" url={'/api' + endpoint + '/item-audio/' + plan.version + '?item_id=' + encodeURIComponent(reply.item.id)} />}{visit.status !== 'complete' && !reply.item && !reply.staff_requested && <Button onClick={() => ask(null, true)}>Ask clinic staff</Button>}</>}
    </Dialog>
  </section>
}

function ClipboardIcon() { return <HeartHandshake size={26} /> }

export function Patient({ token, config }) {
  const endpoint = '/patient/' + encodeURIComponent(token)
  const snapshot = useSnapshot(endpoint, { interval: 2000 })
  const [language, setLanguage] = useState('en')
  const [override, setOverride] = useState(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const [deleted, setDeleted] = useState(null)
  const visit = snapshot.data
  const labels = copy[language]
  const promptLanguage = override || visit?.prompt?.language || visit?.language || language
  const simulated = config?.simulated_speech || visit?.simulated_speech
  const version = useRef(null)
  const selectedLanguage = useRef(false)
  const panel = useRef(null)
  const panelKey = [visit?.status, visit?.prompt?.id, visit?.teach_back?.current_item_id, visit?.plan?.version].join(':')
  useGSAP(() => {
    const media = gsap.matchMedia()
    media.add('(prefers-reduced-motion: no-preference)', () => gsap.from('[data-step]', { y: 6, opacity: .6, duration: .18, ease: 'power2.out' }))
    return () => media.revert()
  }, { scope: panel, dependencies: [panelKey], revertOnUpdate: true })

  useEffect(() => {
    if (visit?.language && visit.status !== 'invited' && !selectedLanguage.current) setLanguage(visit.language)
    if (visit?.plan?.version) {
      if (version.current !== null && version.current !== visit.plan.version) setNotice('Your care plan was updated.')
      version.current = visit.plan.version
    }
  }, [visit?.language, visit?.status, visit?.plan?.version])

  function chooseLanguage(value) {
    selectedLanguage.current = true
    setLanguage(value)
  }

  async function run(path, body, update = true) {
    setError('')
    setBusy(true)
    try {
      const result = await api(endpoint + path, { body })
      if (update) snapshot.update(result)
      return result
    } catch (problem) {
      setError(message(problem))
      if (problem.status === 409) snapshot.refresh()
    } finally {
      setBusy(false)
    }
  }

  let content
  const inaccessible = [401, 403, 404, 410].includes(snapshot.error?.status)
  if (deleted) content = <StatusScreen icon={CircleCheck} title={deleted.status === 'deleted' ? 'Visit deleted' : 'Visit access ended'}><p>{deleted.status === 'deleted' ? 'The visit and caregiver links are no longer available.' : 'Visit access has ended while cleanup finishes.'}</p></StatusScreen>
  else if (inaccessible || ['declined', 'deleted'].includes(visit?.status)) content = <StatusScreen icon={ShieldCheck} title="This visit link is unavailable"><p>Ask clinic staff for a new private visit link.</p></StatusScreen>
  else if (!visit) content = snapshot.error ? <StatusScreen icon={CircleAlert} title="We couldn’t open your visit"><Feedback error>{message(snapshot.error)}</Feedback><Button onClick={snapshot.refresh}>Try again</Button></StatusScreen> : <Loading>Opening your visit…</Loading>
  else if (visit.status === 'invited') content = <Consent endpoint={endpoint} visit={visit} language={language} setLanguage={chooseLanguage} run={run} busy={busy} simulated={simulated} />
  else if (visit.status === 'urgent') content = <StatusScreen icon={CircleAlert} title={labels.handoff} urgent><p><strong>Visit {visit.reference}</strong></p><p>Waiting for the nurse</p><PromptAudio endpoint={'/api' + endpoint} language={language} label="Hear the instruction" /></StatusScreen>
  else if (visit.status === 'consult') content = <StatusScreen icon={Clock3} title={labels.sent}><p>{labels.wait}</p><p className="muted">Visit {visit.reference}</p></StatusScreen>
  else if (visit.status === 'intake' && visit.prompt) content = <section className="panel patient-panel"><div className="patient-content">
    <div className="step-line"><span>Intake</span><span>Question {visit.prompt.number} of {visit.prompt.total}</span></div>
    <progress value={visit.prompt.number} max={visit.prompt.total} aria-label="Intake progress" />
    <h1 className="prompt" lang={promptLanguage}>{(visit.prompt.translations?.[promptLanguage] || visit.prompt.text)}</h1>
    <PromptAudio endpoint={'/api' + endpoint} language={promptLanguage} label={labels.listen} />
    <Answer key={visit.prompt.id + promptLanguage} endpoint={endpoint} purpose="intake" prompt={visit.prompt.id} language={promptLanguage} interfaceLanguage={language} simulated={simulated} busy={busy} assisted={visit.assisted || visit.caregiver_assisted} onVisit={snapshot.update} onAnswer={body => run('/intake', { ...body, prompt: visit.prompt.id })} />
    <details className="language-details"><summary>Change prompt language</summary><LanguagePicker label="Prompt language" value={promptLanguage} onChange={setOverride} /></details>
  </div></section>
  else if (visit.plan && ['teach_back', 'review', 'complete'].includes(visit.status)) {
    const item = visit.plan.items.find(instruction => instruction.id === visit.teach_back?.current_item_id) || visit.plan.items[0]
    const speakers = new Set(visit.teach_back?.attempts?.map(attempt => attempt.speaker))
    content = <>
      {visit.status === 'teach_back' && item && <section className="panel patient-panel"><div className="patient-content">
        <span className="overline"><MessageCircle size={17} /> TEACH-BACK</span>
        <h1 className="prompt" lang={visit.plan.language}>{item.text}</h1>
        <p>{labels.repeat}</p>
        <PromptAudio key={visit.plan.version + ':' + item.id} label="Hear this instruction" url={'/api' + endpoint + '/item-audio/' + visit.plan.version + '?item_id=' + encodeURIComponent(item.id)} />
        {visit.teach_back?.repeat_count > 0 && <Feedback>{visit.teach_back?.attempts?.at(-1)?.re_explanation || 'Review the instruction above and try again. You can ask clinic staff for help.'}</Feedback>}
        <Answer key={visit.plan.version + ':' + item.id} endpoint={endpoint} purpose="teach-back" prompt={item.id} version={visit.plan.version} language={visit.plan.language} interfaceLanguage={language} busy={busy} simulated={simulated} assisted={visit.assisted || visit.caregiver_assisted} onVisit={snapshot.update} onAnswer={body => run('/teach-back', { ...body, item_id: item.id, version: visit.plan.version })} />
      </div></section>}
      {visit.status === 'review' && <Feedback>Clinic staff will help you review the remaining instructions. You can still replay your confirmed plan.</Feedback>}
      {visit.status === 'complete' && <Feedback>Your visit is complete.{visit.assisted && speakers.has('caregiver') && (speakers.has('patient') ? ' The patient and caregiver both answered teach-back.' : ' The caregiver answered teach-back.')}{visit.assisted && speakers.has('patient') && !speakers.has('caregiver') && ' The patient answered teach-back.'}</Feedback>}
      <Replay visit={visit} endpoint={endpoint} run={run} busy={busy} notify={setError} onDeleted={setDeleted} />
    </>
  } else content = <StatusScreen icon={Clock3} title="Waiting for clinic staff"><p>Please wait for clinic staff.</p></StatusScreen>

  return <><Header config={{ simulated_speech: simulated }} section="Clinic visit" /><main ref={panel} className="single patient" lang={language}>
    <Feedback error>{error}</Feedback><Feedback>{notice}</Feedback>
    {visit && snapshot.error && !inaccessible && !deleted && <div className="patient-retry"><Feedback error>Visit updates paused. Your last known status is shown.</Feedback><Button onClick={snapshot.refresh}>Retry status</Button></div>}
    <div data-step>{content}</div>
    {!deleted && <p className="privacy-note"><ShieldCheck size={15} /> Keep your private visit link to hear your plan again.</p>}
  </main></>
}

export function Caregiver({ token }) {
  const endpoint = '/caregiver/' + encodeURIComponent(token)
  const { data, error, refresh } = useSnapshot(endpoint, { interval: 2000 })
  const denied = [401, 403, 404, 410].includes(error?.status)
  return <><Header section="Caregiver recap" /><main className="single patient">
    {denied ? <StatusScreen icon={ShieldCheck} title="This recap is no longer available"><p>Ask the person who shared it for a new link.</p></StatusScreen> : data?.plan ? <section className="panel patient-panel"><div className="patient-content"><span className="panel-icon"><HeartHandshake size={24} /></span><h1>Care recap</h1><p className="muted">Confirmed by clinic staff</p>{error && <Feedback error>Recap updates paused. Check your connection and try again.</Feedback>}{error && <Button onClick={refresh}>Retry</Button>}<PlanAudio plan={data.plan} /><PlanItems plan={data.plan} /></div></section> : error ? <StatusScreen icon={CircleAlert} title="Unable to open this recap"><Button onClick={refresh}>Try again</Button></StatusScreen> : <Loading>Opening recap…</Loading>}
  </main></>
}
