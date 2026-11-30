import { readFile } from 'node:fs/promises'
import { join } from 'node:path'
import { chromium } from '@playwright/test'

const intake = [
  ['intake-en', 'en', 'I have had a mild cough for three days.', [/cough/i]],
  ['intake-hi', 'hi', 'मुझे तीन दिनों से हल्की खांसी है।', [/खांसी|खाँसी/]],
  ['intake-te', 'te', 'నాకు మూడు రోజులుగా తేలికపాటి దగ్గు ఉంది.', [/దగ్గు/]],
  ['intake-te-en', 'te', 'నాకు మూడు రోజులుగా mild cough ఉంది.', [/\p{Script=Telugu}/u, /cough/i]],
  ['intake-hi-en', 'hi', 'मुझे तीन दिनों से mild cough है।', [/\p{Script=Devanagari}/u, /cough/i]],
  ['intake-te-hi-en', 'en', 'నాకు खांसी है for three days.', [/\p{Script=Telugu}/u, /खांसी|खाँसी/, /days/i]],
]
const urgent = [
  ['urgent-01', 'en', 'I cannot breathe.'], ['urgent-02', 'en', 'I have chest pain.'],
  ['urgent-03', 'en', 'Heavy bleeding.'], ['urgent-04', 'en', 'They passed out.'],
  ['urgent-05', 'en', 'Face drooping.'], ['urgent-06', 'hi', 'सांस लेने में दिक्कत है।'],
  ['urgent-07', 'hi', 'सीने में दर्द है।'], ['urgent-08', 'te', 'ఊపిరి ఆడటం లేదు.'],
  ['urgent-09', 'te', 'ఛాతి నొప్పి ఉంది.'], ['urgent-10', 'te', 'రక్తస్రావం ఆగడం లేదు.'],
]
const teachBack = [
  ['teach-back-en', 'en', 'Return to the clinic on Friday morning.', [/friday/i]],
  ['teach-back-hi', 'hi', 'शुक्रवार सुबह क्लिनिक में वापस आएँ।', [/शुक्रवार/]],
  ['teach-back-te', 'te', 'శుక్రవారం ఉదయం క్లినిక్‌కు తిరిగి రండి.', [/శుక్రవారం/]],
]
const cases = [...intake, ...urgent, ...teachBack]

function requireCheck(condition, message) {
  if (!condition) throw new Error(message)
}

function recordTurn(page, { endpoint, language, purpose, audio, prompt, version }) {
  return page.evaluate(({ endpoint, language, purpose, audio, prompt, version }) => new Promise((resolve, reject) => {
    const url = new URL(endpoint + '/speech/stream', location.origin)
    url.protocol = location.protocol === 'https:' ? 'wss:' : 'ws:'
    const socket = new WebSocket(url)
    const deadline = setTimeout(() => fail('Recording timed out'), 46000)
    const bytes = Uint8Array.from(atob(audio), char => char.charCodeAt(0))
    let stoppedAt
    let partials = 0
    let settled = false

    function fail(reason) {
      if (settled) return
      settled = true
      clearTimeout(deadline)
      reject(new Error(reason))
      socket.close()
    }

    socket.onopen = async () => {
      socket.send(JSON.stringify({ type: 'start', purpose, prompt, version, language, mime_type: 'audio/wav' }))
      // A 16 kHz mono PCM WAV carries about 3,200 bytes of sample data per 100 ms.
      for (let offset = 0; offset < bytes.length; offset += 3200) {
        if (socket.readyState !== WebSocket.OPEN) return
        socket.send(bytes.subarray(offset, offset + 3200))
        await new Promise(done => setTimeout(done, 100))
      }
      if (socket.readyState !== WebSocket.OPEN) return
      stoppedAt = Date.now()
      socket.send(JSON.stringify({ type: 'stop' }))
    }
    socket.onmessage = event => {
      const reply = JSON.parse(event.data)
      if (reply.type === 'partial' && reply.text) partials += 1
      if (reply.type === 'error') fail('Speech endpoint rejected the recording')
      if (reply.type === 'final') {
        if (settled) return
        settled = true
        clearTimeout(deadline)
        resolve({ reply, partials, stoppedAt, sttMs: Date.now() - stoppedAt })
        socket.close()
      }
    }
    socket.onerror = () => fail('Speech WebSocket failed')
    socket.onclose = () => fail('Speech WebSocket closed without a final transcript')
  }), { endpoint, language, purpose, audio, prompt, version })
}

async function checkLiveSpeech() {
  const baseURL = process.env.VISITECHO_LIVE_TEST_URL
  const audioDir = process.env.VISITECHO_LIVE_AUDIO_DIR
  requireCheck(baseURL && audioDir, 'Set VISITECHO_LIVE_TEST_URL and VISITECHO_LIVE_AUDIO_DIR. Use --list for the required recordings.')
  const recordings = new Map(await Promise.all(cases.map(async ([name]) => {
    let wav
    try { wav = await readFile(join(audioDir, `${name}.wav`)) } catch { throw new Error(`Missing recording ${name}.wav`) }
    requireCheck(wav.toString('ascii', 0, 4) === 'RIFF' && wav.toString('ascii', 8, 12) === 'WAVE', `Invalid WAV for ${name}`)
    return [name, wav.toString('base64')]
  })))
  const password = process.env.VISITECHO_STAFF_PASSWORD || 'visitecho-local'
  const browser = await chromium.launch()
  const page = await browser.newPage({ baseURL })
  const api = page.request
  const report = []
  let headers

  async function send(path, data, staff = false) {
    const response = await api.post(path, { data, ...(staff ? { headers } : {}) })
    requireCheck(response.ok(), `App request failed with HTTP ${response.status()}`)
    return response.json()
  }

  async function withVisit(name, language, run) {
    const invite = await send('/api/staff/visits', {}, true)
    const endpoint = '/api/patient/' + invite.patient_token
    try {
      const visit = await send(endpoint + '/consent', { action: 'accept', language })
      const outcome = await run({ endpoint, invite, visit })
      report.push({ case: name, ...outcome })
    } catch (error) {
      const reason = error.message.split('\n')[0].replace(/\b[A-Z0-9_-]{30,}\b/gi, '[redacted]')
      report.push({ case: name, failed: reason })
    } finally {
      await send(endpoint + '/delete', { confirm: true })
    }
  }

  async function hear(url) {
    const audio = await api.get(url)
    const wav = await audio.body()
    requireCheck(audio.ok() && wav.toString('ascii', 0, 4) === 'RIFF', 'Expected a playable WAV from the live voice provider')
  }

  async function capture(name, endpoint, language, purpose, prompt, version) {
    const outcome = await recordTurn(page, { endpoint, language, purpose, prompt, version, audio: recordings.get(name) })
    requireCheck(outcome.reply.transport === 'provider-stream', 'Wispr streaming did not finish. The adapter used buffered fallback.')
    requireCheck(outcome.reply.captured && outcome.reply.text, 'The provider returned no usable transcript')
    return outcome
  }

  try {
    const config = await (await api.get('/api/config')).json()
    requireCheck(config.speech_mode === 'real' && config.speech_provider === 'wispr', 'The app must be running in real mode with the Wispr provider.')
    headers = { Authorization: 'Bearer ' + (await send('/api/staff/login', { password })).token }
    await page.goto('/staff')
    await page.getByLabel('Staff password').fill(password)
    await page.getByRole('button', { name: 'Sign in', exact: true }).click()
    await page.getByRole('heading', { name: 'Visit queue' }).waitFor()

    for (const [name, language, , patterns] of intake) {
      await withVisit(name, language, async ({ endpoint }) => {
        const { reply, sttMs, stoppedAt, partials } = await capture(name, endpoint, language, 'intake', 'complaint')
        requireCheck(patterns.every(pattern => pattern.test(reply.text)), 'Transcript did not preserve the expected words or scripts')
        const spoken = await send(endpoint + '/intake', { text: reply.text, speech_id: reply.speech_id, prompt: 'complaint', language })
        requireCheck(spoken.prompt?.language === (reply.language || language), 'The next prompt did not follow detected or selected language')
        await hear(endpoint + '/prompt-audio?language=' + spoken.prompt.language)
        const turnMs = Date.now() - stoppedAt
        if (name !== 'intake-en') requireCheck(/cough/i.test(spoken.intake.at(-1).translation || ''), 'English translation did not preserve cough')
        return { sttMs, turnMs, partials, withinFourSeconds: turnMs <= 4000 }
      })
    }

    for (const [name, language] of urgent) {
      await withVisit(name, language, async ({ endpoint, invite }) => {
        const { reply, sttMs, stoppedAt, partials } = await capture(name, endpoint, language, 'intake', 'complaint')
        requireCheck(reply.visit?.status === 'urgent', 'Transcript did not open the urgent patient handoff')
        const remaining = 5000 - (Date.now() - stoppedAt)
        requireCheck(remaining > 0, 'Patient handoff exceeded five seconds')
        try {
          await page.locator('.queue-row').first().filter({ hasText: invite.reference }).filter({ hasText: 'Nurse review' }).waitFor({ timeout: remaining })
        } catch {
          throw new Error('Urgent visit did not reach the top of the staff queue within five seconds')
        }
        return { sttMs, queueMs: Date.now() - stoppedAt, partials }
      })
    }

    for (const [name, language, text, patterns] of teachBack) {
      await withVisit(name, language, async ({ endpoint, invite, visit }) => {
        const answers = { complaint: 'A mild cough for three days', duration: 'Three days', severity: 'Mild', symptoms: 'None', medicines: 'None', allergies: 'None', conditions: 'None' }
        for (let index = 0; index < 8 && visit.prompt; index += 1) {
          const prompt = visit.prompt.id
          visit = await send(endpoint + '/intake', { text: answers[prompt], prompt })
        }
        const planPath = '/api/staff/visits/' + invite.id + '/plan'
        const { draft } = await send(planPath, { action: 'save', language, items: [{ title: 'Follow-up', text }] }, true)
        const { plan } = await send(planPath, { action: 'confirm', version: draft.version }, true)
        const instruction = plan.items[0].id
        const { reply, sttMs, partials } = await capture(name, endpoint, language, 'teach-back', instruction, plan.version)
        requireCheck(patterns.every(pattern => pattern.test(reply.text)), 'Teach-back transcript missed the expected follow-up wording')
        const outcome = await send(endpoint + '/teach-back', { text: reply.text, item_id: instruction, version: plan.version, speech_id: reply.speech_id })
        requireCheck(outcome.status !== 'complete', 'Live teach-back bypassed staff review')
        const start = Date.now()
        await hear(`${endpoint}/item-audio/${plan.version}?item_id=${encodeURIComponent(instruction)}`)
        const ttsMs = Date.now() - start
        return { sttMs, ttsMs, partials, withinFourSeconds: ttsMs <= 4000 }
      })
    }
  } finally {
    if (headers) await send('/api/staff/logout', {}, true)
    await browser.close()
  }

  console.table(report)
  requireCheck(report.every(result => !result.failed && result.withinFourSeconds !== false), 'One or more live speech checks missed their acceptance criteria')
}

const manifest = cases.map(([name, language, sentence]) => ({ file: `${name}.wav`, language, sentence }))
if (process.argv.includes('--manifest')) {
  console.log(JSON.stringify(manifest))
} else if (process.argv.includes('--list')) {
  console.table(manifest)
} else {
  checkLiveSpeech().catch(error => {
    console.error(error.message.replace(/\b[A-Z0-9_-]{30,}\b/gi, '[redacted]'))
    process.exitCode = 1
  })
}
