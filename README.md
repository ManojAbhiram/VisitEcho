# VisitEcho

VisitEcho connects multilingual patient intake, clinician-confirmed instructions, teach-back, and private replay in one clinic visit. Use fictional visits and identities for the hackathon build and local validation.

## Project structure

| Path | Responsibility |
| --- | --- |
| `apps/web/src/pages/` | Patient, staff, and caregiver screens |
| `apps/web/src/components/` | Shared controls, dialog, and voice capture |
| `apps/api/app/` | FastAPI application entry point and role-based routes |
| `apps/api/app/core/`, `db/`, `services/` | Visit state, SQLite storage, and speech processing |
| `apps/api/tests/` | Backend contract and recovery tests |
| `docs/` | Product requirements, design decisions, and test plans |

The production container serves the built React application and role APIs through a single FastAPI process. [Architecture](docs/architecture.md)

## Run with Docker on Windows

Start Docker Desktop with Linux containers and check that `docker version` reports both **Client** and **Server**. From the project directory in PowerShell, explicitly enable synthetic speech and start the local app.

~~~powershell
$env:VISITECHO_SPEECH_MODE = 'fixture'
docker compose up --build
~~~

Open [the staff workspace](http://127.0.0.1:8000/staff) and sign in with the local development password `visitecho-local`. The [readiness endpoint](http://127.0.0.1:8000/api/health) should return HTTP 200. Fixture mode labels the relevant views **Simulated speech** and uses scripted transcripts with locally generated playback. With speech disabled, use typing and captions.

Press Ctrl+C to stop the foreground service, or run `docker compose down` from another PowerShell session. The named `visitecho-data` volume retains the SQLite database across container replacement. You can verify that by opening an existing private visit link after `docker compose up -d --force-recreate` completes.

## Walk through a visit

1. In the staff workspace, select **Create visit link** and open the private invitation in an incognito window or a separate browser profile.
2. Choose English, accept consent, and try a fictional routine concern such as “My throat has been sore for two days.” Review the transcript when using simulated speech, then finish the intake. Check that the patient sees a visit reference and a waiting screen.
3. Back in the staff workspace, open the new visit and review the patient's wording. Enter a synthetic instruction such as “Return to the clinic on Friday” and confirm the patient-facing plan.
4. In the patient window, play the confirmed plan once audio is ready, then complete teach-back. If an item requires staff review, resolve it in the staff workspace before continuing.
5. Open the completed visit's take-home view and share a caregiver link. Open the link in a fresh browser profile, play the recap, then revoke the link from the patient view and confirm the caregiver no longer has access.

The [approved visit design](docs/design/clinic-visit-design.md) has the scripted language cases. The [implementation plan](docs/design/wispr-clinic-epic.md) records the timing targets and release checks.

## Run directly on Windows

With Node.js 22 and Python 3.13 installed, run these PowerShell commands from the project directory to build the frontend and serve it through FastAPI.

~~~powershell
npm.cmd --prefix apps/web ci
npm.cmd --prefix apps/web run build
py -3.13 -m venv apps/api/.venv
.\apps\api\.venv\Scripts\python.exe -m pip install -r apps/api/requirements.txt
New-Item -ItemType Directory -Path .local -Force | Out-Null
$env:VISITECHO_MODE = 'local'
$env:VISITECHO_SPEECH_MODE = 'fixture'
$env:VISITECHO_DB = '.local/visitecho.sqlite3'
.\apps\api\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir apps/api --host 127.0.0.1 --port 8000 --no-access-log
~~~

Use the same local URLs. Local playback uses eSpeak NG when available. Native Windows can also use its installed English voice.

## Run the checks

Install `apps/api/requirements-dev.txt` into your Python environment, then run the API tests from `apps/api`. For the browser tests, start the app with fixture speech enabled and install Chromium from `apps/web` with `npx playwright install chromium`.

~~~powershell
Push-Location apps/api
python -m pytest -q
Pop-Location
npm.cmd --prefix apps/web run build
npm.cmd --prefix apps/web run test:e2e
~~~

## Configuration

| Setting | Purpose |
| --- | --- |
| `VISITECHO_MODE` | Use `local` for synthetic development and `hosted` for the HTTPS deployment. The Docker image defaults to `hosted`. |
| `VISITECHO_DB` | SQLite database path. Local Compose stores it at `/data/visitecho.sqlite3`. The native example uses `.local/visitecho.sqlite3`. |
| `VISITECHO_STAFF_PASSWORD` | Clinician sign-in password. Local mode defaults to `visitecho-local`. Hosted mode requires a distinct password of at least 16 characters. |
| `VISITECHO_NURSE_PASSWORD` | Optional separate nurse password. Nurse sessions can review intake and save drafts. Clinician sessions confirm the plan. |
| `VISITECHO_SPEECH_MODE` | Use `disabled` for typing, `fixture` for local simulated speech, or `real` for the provider adapter. Hosted mode rejects fixture speech. |
| `VISITECHO_STATIC_DIR` | Directory containing the compiled frontend. Defaults to `apps/web/dist` in the checkout and `/app/dist` in Docker. |
| `VISITECHO_SPEECH_PROVIDER` | Select `auto`, `wispr`, or `sarvam` for transcription. Auto selects Wispr when configured and falls back to Sarvam if available. |
| `WISPR_FLOW_API_KEY`, `WISPR_FLOW_ENDPOINT` | Server-side Wispr transcription credential and optional REST endpoint override. Verify access with the hackathon event kit. |
| `VISITECHO_SARVAM_API_KEY` | Server-side credential for Sarvam synthesis, translation, and transcription. Wispr transcription alone does not provide audio playback. |
| `VISITECHO_LLM_API_KEY`, `VISITECHO_LLM_PROVIDER`, `VISITECHO_LLM_MODEL` | Optional Gemini slot extraction for synthetic intake. When configured, intake text is sent to Gemini. |

Compose reads optional local overrides from `.env`, with PowerShell environment variables taking precedence. The native commands set variables directly in PowerShell. [.env.example](.env.example) lists the local Compose settings.

If `docker version` can’t connect to the Linux engine, start Docker Desktop and wait for it to become ready. If the readiness URL is unavailable after startup, check `docker compose ps` and `docker compose logs visitecho`. If an action fails after submission, reload the relevant visit or queue to check its current state before retrying.

## Event packaging

Scaler’s Round 2 dashboard calls for source on the official Docker template, a live link through December 2, a public walkthrough video, and an idea deck. The public event schedule and dashboard show different Round 2 end dates. Check the signed-in round details for the exact cutoff and obtain the official template before preparing a submission. [Event site](https://hackos.scaler.com/wispr/) · [Round 2 dashboard](https://hackos.scaler.com/wispr/dashboard.html)

The event calls for building hands-free with Wispr Flow. Verify that build requirement with the organizer’s instructions. Verify in-app speech independently by running real recognition and playback in English, Hindi, and Telugu, including the approved mixed-language cases. The local fixture walkthrough does not verify Wispr Flow usage or live provider performance. [Event theme and rules](https://hackos.scaler.com/wispr/#theme)

Use the official template's build entry point and paths on the event host. Set hosted mode on one HTTPS application instance and confirm that a writable volume holds the SQLite database and related files across a container replacement. Rehearse the full visit and caregiver replay from fresh sessions on the hosted URL before submission.
