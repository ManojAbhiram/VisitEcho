# Verify live speech

Run this check after adding approved `WISPR_FLOW_API_KEY` and `VISITECHO_SARVAM_API_KEY` values to the ignored `.env` file. Use a separate test instance and scripted recordings of fictional visits. The check sends those recordings to the configured Wispr and Sarvam services.

## Start the live verification instance

From the repository root in PowerShell:

```powershell
docker compose -p visitecho-live-check build
docker compose -p visitecho-live-check run -d --name visitecho-live-check -p 127.0.0.1:8046:8000 -e VISITECHO_MODE=local -e VISITECHO_SPEECH_MODE=real -e VISITECHO_SPEECH_PROVIDER=wispr visitecho
Invoke-RestMethod http://127.0.0.1:8046/api/config
```

The response should report `speech_mode = real` and `speech_provider = wispr`. This instance uses its own SQLite volume.

## Run the recorded cases

Use Node.js 22 and install Chromium as described in the [README](../../README.md). Print the list of required clip names and sentences:

```powershell
node apps/web/src/test/live-speech.mjs --list
```

Record each sentence in a separate file. Use short 16 kHz mono PCM WAV clips with one sentence per file. For example, convert a recording with `ffmpeg -i intake-en.m4a -ar 16000 -ac 1 -c:a pcm_s16le intake-en.wav`. Keep the recordings outside the repository.

This workspace has machine-generated probes in the Git-ignored `.local/live-speech-recordings` directory. They can exercise a first connection. Use spoken recordings for the final language and timing checks.

```powershell
$env:VISITECHO_LIVE_TEST_URL = 'http://127.0.0.1:8046'
$env:VISITECHO_LIVE_AUDIO_DIR = 'C:\path\to\synthetic-recordings'
node apps/web/src/test/live-speech.mjs
```

If the test instance uses a custom staff password, set `VISITECHO_STAFF_PASSWORD` in the same shell before running the check. The runner opens Chromium, checks that Wispr streaming returned the final transcript, exercises intake and teach-back in three languages, verifies the three mixed-language transcripts, and times each of the ten urgent cases until its row reaches the top of the staff queue. It also reports time from Stop to the next spoken prompt WAV and separate teach-back audio request time. It deletes the synthetic visits it creates. A successful stream can have zero interim drafts for a short recording.

This check uses recorded audio. Rehearse the entire flow on the real phone and staff desktop separately, including microphone permission, playback, and opening the caregiver link in a fresh browser session. Stop the verification instance with `docker stop visitecho-live-check` when finished.
