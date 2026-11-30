# VisitEcho — Prioritized Implementation & Hackathon TODOs

> Comprehensive roadmap of missing integrations, AI/NLP upgrades, frontend UX improvements, and Scaler × Wispr Flow hackathon deliverables.

---

## P0 — Critical Path (Core Wispr Flow & Clinical Intelligence)

### 1. Wispr Flow Speech-to-Text Integration
The Wispr REST and WebSocket adapters have mock coverage, including browser audio conversion to 16 kHz mono PCM and confirmed final transcripts. Live verification requires an approved Voice Interface API key.

- [x] **Wispr Flow Client / Adapter** (`apps/api/app/services/speech.py`)
  - [x] Implement a `WisprFlowSpeech` provider class (or refactor `Speech` into a provider-agnostic adapter supporting `wispr` and `sarvam`).
  - [x] Add `WISPR_FLOW_API_KEY`, `WISPR_FLOW_ENDPOINT`, and `VISITECHO_SPEECH_PROVIDER` to `.env.example` and config loader in `apps/api/app/main.py`.
  - [x] Send the completed capture to the Wispr REST adapter after Stop.
  - [x] Keep Sarvam AI (`saaras:v4` / `bulbul:v3`) as configurable fallback for Telugu/Hindi if Wispr Flow's Indic/code-mix coverage has gaps.
- [x] **Live WebSocket Audio Streaming** (`apps/api/app/main.py` & `apps/web/src/components/VoiceCapture.jsx`)
  - [x] Relay browser audio to Wispr over WebSocket, retain a bounded buffer for REST fallback, and persist only the committed transcript after Stop.
  - [x] Update `VoiceCapture.jsx` to stream audio chunks in real time via WebSocket instead of buffering a single blob until Stop.
  - [ ] Verify provider-side streaming with the event kit.
- [x] **Verbatim vs. Cleaned Transcript Preservation**
  - [x] Prefer raw Wispr speech when available and label it as verbatim alongside the patient-confirmed wording.
  - [x] Ensure `transcript` and `text` fields in `Intake` and `TeachBack` models distinguish verbatim capture vs. patient-edited wording.

### 2. Contextual intake and clinician-guided teach-back

- [x] **Dynamic Conversational Intake & Slot Filling** (`apps/api/app/core/domain.py`)
  - [x] Extract source spans for `complaint`, `duration`, `severity`, `symptoms`, `medicines`, `allergies`, and `conditions`.
  - [x] Ask only for missing or ambiguous fields, with a hard cap of eight turns.
  - [x] Detect and flag uncertainty (e.g. patient unsure about duration or dosage) for the doctor summary.
  - [x] Preserve original patient words per slot and generate English translation beside them.
- [x] **Semantic Teach-Back Scoring** (`assess()` in `apps/api/app/core/domain.py`)
  - [x] Compare responses with confirmed dose, timing, and follow-up. Optional Gemini review applies to simulated responses only. Live results route to staff before completion.
  - [x] Classify each response as `understood`, `partial`, `missed`, or `uncertain` with a clear clinician-readable reason.
  - [x] Validate the offline scorer on 30 labeled synthetic responses. It agreed on 30/30 with zero critical false `understood` results.
  - [x] Offer up to two localized retry prompts using the clinician-confirmed instruction before routing to staff review.
- [x] **Structured Doctor Summary (FR4)** (`apps/api/app/main.py` & `apps/web/src/pages/Staff.jsx`)
  - [x] Synthesize intake slots into a structured clinical summary (Danger flags first, Chief Complaint, HPI, Current Meds, Allergies, Uncertainty flags) while keeping the patient's original words side-by-side with English translation.
  - [x] Retain the mandatory disclaimer: `"Patient-reported information, not a diagnosis"`.
- [x] **Constrained Plan Q&A / Spoken Memory (FR9)** (`question_item()` in `apps/api/app/core/domain.py`)
  - [x] Support grounded plan recall. Optional Gemini selection for simulated queries must identify a uniquely anchored plan item. Replies use the confirmed text.
  - [x] Enforce hard guardrails: refuse diagnosis, dosage changes, or off-plan medical advice; respond with `"Please contact the clinic about this question."` (at home) or offer `"Ask clinic staff"` (in clinic).

---

## P1 — Important Features & Voice UX Polish

### 3. Real-Time Voice Capture & Audio UX (`apps/web/src/components/VoiceCapture.jsx`)
- [x] **Live Audio Visualizer / Waveform**: Add a Web Audio API (`AnalyserNode`) level meter/waveform during recording so low-literacy/elderly users see immediate visual feedback that the microphone hears them.
- [x] **Live Partial Transcripts**: Show interim text when Wispr sends it and retain the `"Checking your answer…"` state after Stop. Verified in Chromium with a synthetic microphone. A short real utterance may only produce a final transcript.
- [ ] **Spoken Output Timing Check**: Measure end-to-end latency for TTS (`bulbul:v3`) and STT turns against the 4-second target.

### 4. Family Voice Recap & Caregiver Sharing (FR10)
- [x] **Exportable / Forwardable Voice Note**: Generate a downloadable `.wav`/`.mp3` audio recap of the confirmed plan so patients can forward it directly via WhatsApp or messaging apps in addition to the 7-day private web link.
- [x] **Caregiver Recap Verification**: Expired, revoked, superseded, and deleted grants return the same generic response for both recap and audio.

### 5. Language & Mixed-Language Verification
- [ ] **Real Provider Verification (Non-Fixture Mode)**: Test live STT + TTS + Translation on:
  - [ ] English, Hindi, and Telugu single-language turns
  - [ ] Telugu–English code-mixed turn (`నాకు మూడు రోజులుగా mild cough ఉంది`)
  - [ ] Hindi–English code-mixed turn (`मुझे तीन दिनों से mild cough है`)
  - [ ] Telugu–Hindi–English tri-mixed turn (`నాకు खांसी है for three days`)
- [ ] **Danger-Sign Rule Verification**: Test all 10 synthetic urgent cases against live STT transcripts to ensure immediate escalation to the nurse handoff screen and top of staff queue within 5 seconds.
- [x] Verify all 10 cases against controlled transcripts at the API. Provider-to-browser timing remains a live check.

---

## P2 — Nice-to-Have / Post-Core Scope

### 6. Returning Patient Lookup & Assisted Modes
- [x] **Returning-Patient Lookup**: Staff can find a prior accepted visit by its `VE-` reference through `/api/staff/patients` and open it from the queue workspace.
- [x] **Visual Schedule Icons / Low-Literacy Fallbacks**: Add icons next to clinician-confirmed timing and follow-up fields alongside plan items in `Patient.jsx` and `Caregiver`.
- [x] **Caregiver-Assisted Mode Polish**: Show speaker attribution in the doctor summary, staff teach-back review, and patient completion banner.

### 7. UI & Design System Audit (`DESIGN.md` & `wispr-clinic-epic.md` T1–T12)
- [x] Verify the voice, typing, and language-picker touch targets meet the 48 px minimum at 375 px. The microphone meets its 64 px target.
- [x] Verify the three bundled Noto families load in Chromium and the mixed-language transcript wraps without horizontal overflow at 375 px.
- [x] Verify staff split view at 1024 px and full-width detail with queue focus and scroll restoration at 768 px and 1023 px.
- [x] Verify the simulation badge in local patient and staff views and its absence in a separate local hosted-mode browser session.

---

## P3 — Build for Bharat Hackathon Deployment & Submission

- [x] **Docker prototype configuration**: Provide `docker-compose.yml`, publish port 8000, and default to key-free simulated speech.
- [ ] **Optional Hosting & Persistence**:
  - [ ] Deploy container to an HTTPS host (Render / Railway / Fly.io / Cloud Run / AWS) with a persistent volume mounted for SQLite (`VISITECHO_DB`).
  - [x] Verify local container recreation preserves an active visit, a confirmed plan, and byte-identical ready audio on the SQLite volume.
  - [ ] Set `VISITECHO_MODE=hosted`, `VISITECHO_SPEECH_MODE=real`, and strong `>= 16` char staff/nurse passwords.
- [ ] **End-to-End Verification**:
  - [x] Run backend tests: `$env:PYTHONPATH="apps/api"; python -m pytest apps/api/tests -q`.
  - [x] Run all five Playwright E2E tests against the Docker container.
  - [ ] Perform full live-speech walkthrough on a real phone (patient) + desktop (staff).
- [ ] **Submission Package**:
  - [x] Export a [30-second synthetic MP4](docs/submission/VisitEcho-Synthetic-Walkthrough.mp4) showing the full visit loop and plan playback.
  - [ ] Record public walkthrough video demonstrating hands-free Wispr Flow usage and the full visit loop.
  - [x] Finalize the [five-slide PDF pitch deck](docs/submission/VisitEcho-Pitch-Deck.pdf) and [recording script](docs/submission/demo-script.md).
  - [ ] Submit the public GitHub repository, a public or unlisted YouTube walkthrough of at most three minutes, and the PDF pitch deck by 30 November at 11:59 p.m. Include the live URL if available.

Live provider checks need approved Wispr and Sarvam credentials. Optional public hosting needs an authenticated hosting account and target. The hands-free take and one-time submission need access to the recording, YouTube, and Scaler accounts.

The [live speech verification runner](docs/testing/live-speech.md) lists the recordings and checks provider-side streaming, transcript quality, turnaround, and visible urgent-queue timing once credentials are configured.
