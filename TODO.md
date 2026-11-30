# VisitEcho — Prioritized Implementation & Hackathon TODOs

> Comprehensive roadmap of missing integrations, AI/NLP upgrades, frontend UX improvements, and Scaler × Wispr Flow hackathon deliverables.

---

## P0 — Critical Path (Core Wispr Flow & Clinical Intelligence)

### 1. Wispr Flow Speech-to-Text Integration
The Wispr REST adapter has mock coverage. Verify the request and response contract with the event-kit credentials.

- [x] **Wispr Flow Client / Adapter** (`apps/api/app/services/speech.py`)
  - [x] Implement a `WisprFlowSpeech` provider class (or refactor `Speech` into a provider-agnostic adapter supporting `wispr` and `sarvam`).
  - [x] Add `WISPR_FLOW_API_KEY`, `WISPR_FLOW_ENDPOINT`, and `VISITECHO_SPEECH_PROVIDER` to `.env.example` and config loader in `apps/api/app/main.py`.
  - [x] Send the completed capture to the Wispr REST adapter after Stop.
  - [x] Keep Sarvam AI (`saaras:v4` / `bulbul:v3`) as configurable fallback for Telugu/Hindi if Wispr Flow's Indic/code-mix coverage has gaps.
- [x] **Live WebSocket Audio Streaming** (`apps/api/app/main.py` & `apps/web/src/components/VoiceCapture.jsx`)
  - [x] Add a FastAPI WebSocket endpoint that buffers browser audio chunks and transcribes after Stop.
  - [x] Update `VoiceCapture.jsx` to stream audio chunks in real time via WebSocket instead of buffering a single blob until Stop.
  - [ ] Verify provider-side streaming with the event kit.
- [x] **Verbatim vs. Cleaned Transcript Preservation**
  - [x] Prefer raw Wispr speech when available and label it as verbatim alongside the patient-confirmed wording.
  - [x] Ensure `transcript` and `text` fields in `Intake` and `TeachBack` models distinguish verbatim capture vs. patient-edited wording.

### 2. Replace Naive Heuristics with Real LLM Clinical NLP
Currently `apps/api/app/core/domain.py` uses static question lists, keyword sets, and exact string matching.

- [x] **Dynamic Conversational Intake & Slot Filling** (`apps/api/app/core/domain.py`)
  - [x] Extract supplemental clinician summary slots alongside the fixed intake prompts: `complaint`, `duration`, `severity`, `symptoms`, `medicines`, `allergies`, `conditions`.
  - [ ] Ask contextual follow-up questions only for missing or ambiguous slots (hard cap at 8 turns).
  - [x] Detect and flag uncertainty (e.g. patient unsure about duration or dosage) for the doctor summary.
  - [x] Preserve original patient words per slot and generate English translation beside them.
- [ ] **Semantic Teach-Back Scoring** (`assess()` in `apps/api/app/core/domain.py`)
  - [ ] Replace `quote == exact` and `set(fact.split()) & set(quote.split())` with LLM semantic comparison against each confirmed plan item (`dose`, `timing`, `follow_up`).
  - [x] Classify each response as `understood`, `partial`, `missed`, or `uncertain` with a clear clinician-readable reason.
  - [ ] Enforce zero false `understood` outcomes on `critical: true` items (validate against 30 labeled synthetic responses, targeting >= 85% agreement).
  - [ ] Generate simplified re-explanations in the patient's language for `partial`/`missed` items (up to 2 retries before routing to staff review).
- [x] **Structured Doctor Summary (FR4)** (`apps/api/app/main.py` & `apps/web/src/pages/Staff.jsx`)
  - [x] Synthesize intake slots into a structured clinical summary (Danger flags first, Chief Complaint, HPI, Current Meds, Allergies, Uncertainty flags) while keeping the patient's original words side-by-side with English translation.
  - [x] Retain the mandatory disclaimer: `"Patient-reported information, not a diagnosis"`.
- [x] **Constrained Plan Q&A / Spoken Memory (FR9)** (`question_item()` in `apps/api/app/core/domain.py`)
  - [ ] Replace exact title/keyword matching with LLM Q&A strictly grounded in the clinician-confirmed plan items.
  - [x] Enforce hard guardrails: refuse diagnosis, dosage changes, or off-plan medical advice; respond with `"Please contact the clinic about this question."` (at home) or offer `"Ask clinic staff"` (in clinic).

---

## P1 — Important Features & Voice UX Polish

### 3. Real-Time Voice Capture & Audio UX (`apps/web/src/components/VoiceCapture.jsx`)
- [x] **Live Audio Visualizer / Waveform**: Add a Web Audio API (`AnalyserNode`) level meter/waveform during recording so low-literacy/elderly users see immediate visual feedback that the microphone hears them.
- [ ] **Live Partial Transcripts**: Render streaming words as the patient speaks (with a clear `"Checking your answer…"` state after Stop).
- [ ] **Spoken Output Timing Check**: Measure end-to-end latency for TTS (`bulbul:v3`) and STT turns against the 4-second target.

### 4. Family Voice Recap & Caregiver Sharing (FR10)
- [x] **Exportable / Forwardable Voice Note**: Generate a downloadable `.wav`/`.mp3` audio recap of the confirmed plan so patients can forward it directly via WhatsApp or messaging apps in addition to the 7-day private web link.
- [ ] **Caregiver Recap Verification**: Verify all 4 unavailable states (expired, revoked, superseded by newer plan version, deleted) return the exact same safe message with zero leaked visit details.

### 5. Language & Mixed-Language Verification
- [ ] **Real Provider Verification (Non-Fixture Mode)**: Test live STT + TTS + Translation on:
  - [ ] English, Hindi, and Telugu single-language turns
  - [ ] Telugu–English code-mixed turn (`నాకు మూడు రోజులుగా mild cough ఉంది`)
  - [ ] Hindi–English code-mixed turn (`मुझे तीन दिनों से mild cough है`)
  - [ ] Telugu–Hindi–English tri-mixed turn (`నాకు खांसी है for three days`)
- [ ] **Danger-Sign Rule Verification**: Test all 10 synthetic urgent cases against live STT transcripts to ensure immediate escalation to the nurse handoff screen and top of staff queue within 5 seconds.

---

## P2 — Nice-to-Have / Post-Core Scope

### 6. Returning Patient Lookup & Assisted Modes
- [ ] **Returning-Patient Lookup**: Add search/lookup by phone number or mock patient ID in `apps/web/src/pages/Staff.jsx` and backend `/api/staff/patients` endpoint.
- [x] **Visual Schedule Icons / Low-Literacy Fallbacks**: Add icons next to clinician-confirmed timing and follow-up fields alongside plan items in `Patient.jsx` and `Caregiver`.
- [ ] **Child / Caregiver-Assisted Mode Polish**: Ensure caregiver vs. patient speaker attribution is clearly surfaced in the doctor summary and teach-back completion banner.

### 7. UI & Design System Audit (`DESIGN.md` & `wispr-clinic-epic.md` T1–T12)
- [ ] Verify all patient touch targets are >= 48 px (`VoiceCapture`, secondary buttons, language picker) at `375px` mobile width.
- [ ] Verify Noto Sans, Noto Sans Telugu, and Noto Sans Devanagari render without clipping or missing glyphs on mixed-language prompts at `375px`.
- [ ] Verify staff split-view (`>= 1024px`) vs. full-width detail + `"Back to queue"` focus/scroll restoration (`768px`–`1023px`).
- [ ] Verify `"Simulated speech"` header badge is strictly disabled in hosted/production mode and visible everywhere in local fixture mode.

---

## P3 — Build for Bharat Hackathon Deployment & Submission

- [x] **Docker prototype configuration**: Provide `docker-compose.yml`, publish port 8000, and default to key-free simulated speech.
- [ ] **Optional Hosting & Persistence**:
  - [ ] Deploy container to an HTTPS host (Render / Railway / Fly.io / Cloud Run / AWS) with a persistent volume mounted for SQLite (`VISITECHO_DB`).
  - [ ] Verify container restart preserves active visits and audio jobs.
  - [ ] Set `VISITECHO_MODE=hosted`, `VISITECHO_SPEECH_MODE=real`, and strong `>= 16` char staff/nurse passwords.
- [ ] **End-to-End Verification**:
  - [ ] Run backend tests: `$env:PYTHONPATH="apps/api"; pytest apps/api/tests/test_visits.py`
  - [ ] Run Playwright E2E tests: `cd apps/web && npx playwright test`
  - [ ] Perform full live-speech walkthrough on a real phone (patient) + desktop (staff).
- [ ] **Submission Package**:
  - [ ] Record public walkthrough video demonstrating hands-free Wispr Flow usage and the full visit loop.
  - [ ] Finalize Idea Deck / presentation slides.
  - [ ] Submit the public GitHub repository, a public or unlisted YouTube walkthrough of at most three minutes, and the PDF pitch deck by 30 November at 11:59 p.m. Include the live URL if available.
