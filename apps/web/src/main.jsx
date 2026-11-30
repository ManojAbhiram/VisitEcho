import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { ArrowRight, AudioLines, ClipboardCheck, HeartHandshake, Mic, ShieldCheck, Stethoscope } from 'lucide-react'
import { api } from './api.js'
import { AudioBadge, Header, Spotlight, Wave } from './components/ui.jsx'
import { Staff } from './pages/Staff.jsx'
import { Caregiver, Patient } from './pages/Patient.jsx'
import './index.css'

function Home({ config }) {
  return <>
    <Header config={config}><a className="button secondary" href="/staff"><Stethoscope size={17} /> Staff workspace</a></Header>
    <main>
      <section className="hero shell">
        <div className="hero-copy">
          <AudioBadge />
          <h1>Care that stays<br />with you<span>.</span></h1>
          <p className="hero-text">Tell the clinic what brought you in. Say the care plan back in your own words. Hear the confirmed instructions again when you get home.</p>
          <div className="actions"><a className="button primary" href="/staff">Open staff workspace <ArrowRight size={18} /></a><a className="button secondary" href="/visit">Open a visit link</a></div>
          <div className="hero-note"><ShieldCheck size={17} /> Private visit links <span /> English, తెలుగు and हिन्दी</div>
        </div>
        <div className="hero-visual">
          <Spotlight />
          <div className="visual-top"><span className="visual-icon"><AudioLines size={22} /></span><span>VisitEcho</span><span className="visual-chip"><i /> Voice-first care</span></div>
          <div className="wave-grid"><Wave /></div>
          <div className="visual-caption"><strong>Say it. Say it back.<br />Hear it again.</strong><span>One visit.<br />One confirmed plan.</span></div>
        </div>
      </section>
      <section className="flow shell" aria-label="How VisitEcho works">
        <div className="flow-card"><span className="flow-icon"><Mic size={21} /></span><div><h2>Tell the clinic</h2><p>Speak or type in a language you’re comfortable with.</p></div></div>
        <div className="flow-card"><span className="flow-icon"><ClipboardCheck size={21} /></span><div><h2>Say it back</h2><p>Practice the instructions while clinic staff can help.</p></div></div>
        <div className="flow-card"><span className="flow-icon"><HeartHandshake size={22} /></span><div><h2>Take it home</h2><p>Replay the confirmed plan or share a private recap.</p></div></div>
      </section>
    </main>
    <footer className="shell footer"><span>VisitEcho</span><span>Build for Bharat · Scaler × Wispr Flow</span></footer>
  </>
}

function OpenLink({ config }) {
  const [value, setValue] = useState('')
  const [error, setError] = useState('')
  function open(event) {
    event.preventDefault()
    try {
      const url = new URL(value.trim(), location.origin)
      if (url.origin !== location.origin || !/^\/(visit|patient|recap|caregiver)\/[A-Za-z0-9_-]+\/?$/.test(url.pathname)) throw Error()
      location.assign(url.pathname)
    } catch {
      setError('Paste a private VisitEcho link from your clinic or caregiver.')
    }
  }
  return <><Header config={config} section="Open a visit" /><main className="single"><form className="panel form" onSubmit={open}><h1>Open a visit link</h1><p className="muted">Use the private link provided by your clinic or caregiver.</p><label>Visit link<input autoComplete="off" value={value} onChange={event => setValue(event.target.value)} required /></label>{error && <p role="alert" className="error-text">{error}</p>}<button className="button primary">Open visit <ArrowRight size={18} /></button></form></main></>
}

function App() {
  const [config, setConfig] = useState(null)
  useEffect(() => {
    const abort = new AbortController()
    api('/config', { signal: abort.signal }).then(setConfig).catch(() => {})
    return () => abort.abort()
  }, [])
  const [, route, token] = location.pathname.split('/')
  if (route === 'staff') return <Staff config={config} />
  if ((route === 'visit' || route === 'patient') && token) return <Patient token={token} config={config} />
  if ((route === 'recap' || route === 'caregiver') && token) return <Caregiver token={token} config={config} />
  if (route === 'visit' || route === 'patient') return <OpenLink config={config} />
  return <Home config={config} />
}

createRoot(document.getElementById('root')).render(<App />)
