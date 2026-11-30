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

## Run the prototype with Docker

Start Docker with Linux containers. From the project directory, run:

~~~sh
docker compose up --build
~~~

Open the [VisitEcho home page](http://localhost:8000), then choose **Open staff workspace** and sign in with `visitecho-local`. The [readiness endpoint](http://localhost:8000/api/health) should return HTTP 200. `docker-compose.yml` publishes port 8000 and defaults to simulated speech. The prototype uses scripted transcripts and local audio synthesis, so it starts without a `.env` file or API keys. Use synthetic visits with this configuration.

Press Ctrl+C to stop the foreground service, or run `docker compose down` from another PowerShell session. The named `visitecho-data` volume retains the SQLite database across container replacement. You can verify that by opening an existing private visit link after `docker compose up -d --force-recreate` completes.

## Walk through a visit

1. In the staff workspace, select **Create visit link** and **Create link**. Copy the invitation and open it in a separate browser window.
2. Choose **English** and **I agree**. At the first prompt, open **Simulated speech controls** and choose **Try a voice response**. Edit **Patient-confirmed wording** if you want to show a correction, then select **Continue**. Repeat for the remaining prompts or choose **Type instead**. Intake ends at **Your answers were sent**.
3. In the staff window, open that visit. Enter `Follow-up visit` as the instruction title and `Return to the clinic on Friday morning.` as the patient-facing instruction. Select **Save draft**, then **Confirm plan v1**.
4. In the patient window, select **Hear this instruction**. For teach-back, use **Try a voice response** under the simulated controls or type the exact confirmed instruction. To demonstrate staff review instead, enter `Not sure` for three attempts, then use **Record resolution** in the staff workspace with a synthetic reason.
5. In the completed visit, select **Play my plan**, then **Share recap** → **Create caregiver link**. Open that link in a separate window and play the recap. Return to the patient window to revoke the link and confirm the caregiver page updates.

For a separate urgency demo, create a second visit and select **Urgent answer** under **Simulated speech controls**. Choose **Try a voice response** to show the patient handoff and the **Nurse review** row at the top of the staff queue.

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

Use the same local URLs. Local playback uses eSpeak NG when available. Native Windows can also use its installed English voice. Live Wispr recognition from browser recordings uses `ffmpeg`, which is bundled in the Docker image.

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
| `WISPR_FLOW_API_KEY`, `WISPR_FLOW_ENDPOINT`, `WISPR_FLOW_WS_ENDPOINT` | Server-side Wispr transcription credential and optional REST and WebSocket overrides. Verify access with the hackathon event kit. |
| `VISITECHO_SARVAM_API_KEY` | Server-side credential for Sarvam synthesis, translation, and transcription. Wispr transcription alone does not provide audio playback. |
| `VISITECHO_LLM_API_KEY`, `VISITECHO_LLM_PROVIDER`, `VISITECHO_LLM_MODEL` | Optional Gemini feedback for simulated teach-back and eligible simulated plan queries. Contextual intake extraction runs locally. |

Compose reads optional local overrides from `.env`, with PowerShell environment variables taking precedence. The native commands set variables directly in PowerShell. [.env.example](.env.example) lists the local Compose settings.

If `docker version` can’t connect to the Linux engine, start Docker Desktop and wait for it to become ready. If the readiness URL is unavailable after startup, check `docker compose ps` and `docker compose logs visitecho`. If an action fails after submission, reload the relevant visit or queue to check its current state before retrying.

## Event packaging

Submit once by **30 November at 11:59 p.m.** with the public GitHub repository, a public or unlisted YouTube walkthrough of at most three minutes, and a PDF pitch deck. The deck should describe the problem and solution, the intended users and size of the opportunity, provider dependencies and fallbacks, and the launch plan in readable text.

A live link is optional. For external hosting, configure hosted mode and a strong staff password, use HTTPS, and mount persistent storage for SQLite. Verify the chosen speech providers before describing live recognition or language coverage in the walkthrough. The default walkthrough uses simulated speech.

The [pitch deck](docs/submission/VisitEcho-Pitch-Deck.pdf), [synthetic walkthrough](docs/submission/VisitEcho-Synthetic-Walkthrough.mp4), and [script for the hands-free recording](docs/submission/demo-script.md) are in the repository.
