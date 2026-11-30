import { useEffect, useRef, useState } from 'react'
import { AudioLines, Keyboard, Mic, Square } from 'lucide-react'
import gsap from 'gsap'
import { useGSAP } from '@gsap/react'
import { api, message } from '../api.js'
import { Feedback } from './ui.jsx'

gsap.registerPlugin(useGSAP)

const inputs = {
  en: { speak: 'Tap to speak', stop: 'Stop recording', checking: 'Checking your answer…', type: 'Type instead', try: 'Try a voice response', draft: 'Draft transcript' },
  hi: { speak: 'बोलने के लिए टैप करें', stop: 'रिकॉर्डिंग रोकें', checking: 'आपका जवाब जाँच रहे हैं…', type: 'इसके बजाय टाइप करें', try: 'आवाज़ से जवाब दें', draft: 'बोले गए शब्दों का मसौदा' },
  te: { speak: 'మాట్లాడటానికి నొక్కండి', stop: 'రికార్డింగ్ ఆపండి', checking: 'మీ సమాధానాన్ని పరిశీలిస్తున్నాము…', type: 'టైప్ చేయండి', try: 'మాట్లాడి సమాధానం ఇవ్వండి', draft: 'మాట్లాడిన మాటల ముసాయిదా' },
}

export function VoiceCapture({ endpoint, purpose, language, prompt, version, simulated, onResult, onType, scenario }) {
  const [state, setState] = useState('idle')
  const [error, setError] = useState('')
  const [fixture, setFixture] = useState('')
  const [level, setLevel] = useState(0)
  const [preview, setPreview] = useState(null)
  const ref = useRef(null)
  const stream = useRef(null)
  const recorder = useRef(null)
  const timer = useRef(null)
  const controller = useRef(null)
  const meterFrame = useRef(null)
  const audioCtx = useRef(null)
  const ws = useRef(null)
  const alive = useRef(true)
  const labels = inputs[language] || inputs.en

  function stopStream() {
    clearTimeout(timer.current)
    cancelAnimationFrame(meterFrame.current)
    setLevel(0)
    if (audioCtx.current) {
      audioCtx.current.close().catch(() => {})
      audioCtx.current = null
    }
    stream.current?.getTracks().forEach(track => track.stop())
    stream.current = null
  }

  useEffect(() => {
    alive.current = true
    return () => {
      alive.current = false
      controller.current?.abort()
      ws.current?.close()
      ws.current = null
      if (recorder.current?.state === 'recording') recorder.current.stop()
      stopStream()
    }
  }, [])

  useGSAP(() => {
    if (state !== 'recording') return
    const media = gsap.matchMedia()
    media.add('(prefers-reduced-motion: no-preference)', () => {
      gsap.to('[data-recording-pulse]', { scale: 1.23, opacity: .4, duration: .68, yoyo: true, repeat: -1 })
    })
    return () => media.revert()
  }, { scope: ref, dependencies: [state], revertOnUpdate: true })

  async function send(blob, chosenFixture) {
    if (!alive.current) return
    setState('checking')
    setError('')
    const body = new FormData()
    if (blob?.size) {
      const extension = blob.type.includes('mp4') ? 'm4a' : blob.type.includes('ogg') ? 'ogg' : 'webm'
      body.set('audio', blob, 'answer.' + extension)
    }
    if (chosenFixture) body.set('scenario', chosenFixture)
    body.set('purpose', purpose)
    body.set('language', language)
    if (prompt) body.set('prompt', prompt)
    if (version) body.set('version', String(version))
    controller.current = new AbortController()
    try {
      const result = await api(endpoint + '/speech', { body, signal: controller.current.signal })
      if (!alive.current) return
      if (!result.text && !result.visit && !result.consent_action) setError('No answer was captured. Try speaking again or type your answer.')
      else await onResult(result)
    } catch (problem) {
      if (alive.current && problem.name !== 'AbortError') setError(message(problem))
    } finally {
      if (alive.current) setState('idle')
    }
  }

  async function record() {
    if (state === 'recording') {
      if (recorder.current?.state === 'recording') recorder.current.stop()
      return
    }
    setError('')
    setPreview(null)
    setState('requesting')
    try {
      if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) throw Error('Recording is unavailable on this device. You can type your answer.')
      const mic = await navigator.mediaDevices.getUserMedia({ audio: true })
      if (!alive.current) {
        mic.getTracks().forEach(track => track.stop())
        return
      }
      stream.current = mic
      try {
        const Ctx = window.AudioContext || window.webkitAudioContext
        if (Ctx) {
          const ctx = new Ctx()
          audioCtx.current = ctx
          const src = ctx.createMediaStreamSource(mic)
          const analyser = ctx.createAnalyser()
          analyser.fftSize = 64
          src.connect(analyser)
          const data = new Uint8Array(analyser.frequencyBinCount)
          const tick = () => {
            if (!alive.current || !audioCtx.current) return
            analyser.getByteFrequencyData(data)
            const avg = data.reduce((sum, v) => sum + v, 0) / (data.length || 1)
            setLevel(Math.min(100, Math.round((avg / 128) * 100)))
            meterFrame.current = requestAnimationFrame(tick)
          }
          tick()
        }
      } catch {
        // AudioContext meter is progressive enhancement only.
      }
      const chunks = []
      const format = ['audio/webm;codecs=opus', 'audio/mp4', 'audio/ogg;codecs=opus'].find(candidate => MediaRecorder.isTypeSupported(candidate))
      const entry = new MediaRecorder(mic, format ? { mimeType: format } : undefined)
      recorder.current = entry
      const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:'
      const chosenFixture = simulated ? (fixture || scenario || 'routine') : ''
      let socket
      let streamError
      let stopped = false
      let settled = false
      const upload = () => {
        if (!alive.current || settled) return
        settled = true
        if (streamError) {
          setError(streamError)
          setState('idle')
          return
        }
        send(new Blob(chunks, { type: entry.mimeType }), chosenFixture)
      }
      try {
        socket = new WebSocket(`${protocol}//${location.host}/api${endpoint}/speech/stream`)
        ws.current = socket
        socket.onmessage = async event => {
          if (!alive.current || settled) return
          let result
          try {
            result = JSON.parse(event.data)
          } catch {
            socket.close()
            return
          }
          if (!result || typeof result !== 'object') {
            socket.close()
            return
          }
          if (result.type === 'partial') {
            if (!stopped && purpose !== 'consent' && typeof result.text === 'string' && result.text.trim()) {
              setPreview({ text: result.text, language: result.language })
            }
            return
          }
          if (result.type === 'error') {
            streamError = result.detail || 'The recording could not be completed.'
            socket.close()
            if (stopped) upload()
            return
          }
          if (result.type !== 'final' || !stopped) return
          settled = true
          socket.close()
          try {
            if (!result.text && !result.visit && !result.consent_action) setError('No answer was captured. Try speaking again or type your answer.')
            else await onResult(result)
          } catch (problem) {
            if (alive.current) setError(message(problem))
          } finally {
            if (alive.current) setState('idle')
          }
        }
        socket.onopen = () => {
          socket.send(JSON.stringify({ type: 'start', language, purpose, prompt, version, scenario: chosenFixture, mime_type: entry.mimeType }))
          chunks.forEach(chunk => socket.send(chunk))
        }
        socket.onclose = () => {
          if (ws.current === socket) ws.current = null
          if (!alive.current || settled) return
          setPreview(null)
          if (stopped) upload()
        }
      } catch {
        // The completed recording can still be uploaded over HTTP.
      }
      entry.ondataavailable = event => {
        if (!event.data.size) return
        chunks.push(event.data)
        if (socket && socket.readyState === WebSocket.OPEN) socket.send(event.data)
      }
      entry.onstop = () => {
        stopStream()
        if (!alive.current || settled) return
        stopped = true
        setPreview(null)
        if (!socket || socket.readyState !== WebSocket.OPEN) {
          socket?.close()
          upload()
          return
        }
        setState('checking')
        socket.send(JSON.stringify({ type: 'stop' }))
      }
      entry.onerror = () => {
        settled = true
        socket?.close()
        stopStream()
        if (!alive.current) return
        setPreview(null)
        setError('Recording stopped. Try again or type your answer.')
        setState('idle')
      }
      entry.start(500)
      setState('recording')
      timer.current = setTimeout(() => { if (entry.state === 'recording') entry.stop() }, 30_000)
    } catch (problem) {
      if (!alive.current) return
      ws.current?.close()
      stopStream()
      setError(problem.name === 'NotAllowedError' ? 'Microphone access was blocked. You can type your answer.' : message(problem))
      setState('idle')
    }
  }

  return <div ref={ref} className="voice-stack">
    <button type="button" className={'button primary voice-button ' + (state === 'recording' ? 'recording' : '')} disabled={state === 'checking' || state === 'requesting'} onClick={record}>
      <span data-recording-pulse>{state === 'recording' ? <Square size={21} /> : <Mic size={23} />}</span>{state === 'recording' ? labels.stop : state === 'checking' ? labels.checking : state === 'requesting' ? 'Opening microphone…' : labels.speak}
    </button>
    {state === 'recording' && <div className="audio-meter" aria-hidden="true"><div className="audio-meter-bar" style={{ width: `${Math.max(8, level)}%` }} /></div>}
    <button type="button" className="button secondary" onClick={onType} disabled={state !== 'idle'}><Keyboard size={19} />{labels.type}</button>
    {state === 'recording' && preview && <div className="transcript" role="status"><strong>{labels.draft}</strong><p lang={preview.language || language}>{preview.text}</p></div>}
    {simulated && <details className="fixture-tools"><summary>Simulated speech controls</summary>
      {purpose === 'intake' && <label>Voice fixture<select value={fixture} onChange={event => setFixture(event.target.value)}><option value="">Routine answer</option><option value="urgent">Urgent answer</option><option value="unreliable">Unreliable transcript</option><option value="telugu-english">Telugu and English</option><option value="hindi-english">Hindi and English</option><option value="mixed">Three languages</option></select></label>}
      <button type="button" className="button subtle" disabled={state !== 'idle'} onClick={() => send(null, fixture || scenario || 'routine')}><AudioLines size={17} />{labels.try}</button>
    </details>}
    <Feedback error>{error}</Feedback>
  </div>
}
