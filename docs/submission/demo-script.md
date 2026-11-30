# VisitEcho walkthrough

The [finished recording](VisitEcho-YouTube-Demo.mp4) runs for 2 minutes 44 seconds. The script below is for recording another take.

**Target runtime** 2 minutes 35 seconds, including a short playback clip. Record with fictional visits only. Submit a public or unlisted YouTube link by **30 November at 11:59 p.m.** with the public repository and PDF pitch deck. Include a live URL if available.

## Recording setup

- Open the local staff workspace and two separate browser windows for patient and caregiver. Use a fresh synthetic visit and hide the local password, address bars, developer tools, and private link tokens.
- Start with the **Simulated speech** badge visible. Use fixture speech for the in-app microphone example. For the Wispr Flow desktop dictation take, select **Type instead**, focus the answer field, and use the Wispr shortcut. Confirm Flow is active before recording. The test line is “I have had a mild cough for three days.”
- Show one intake prompt, then cut through the remaining prompts. Set up a second synthetic visit at staff review as a backup if the take runs long. Capture a few seconds of actual plan playback with system audio enabled.
- If Wispr desktop is unavailable, use typing and change the narration to “Today I’m using the typed fallback. This field also supports desktop dictation.” Use the typed-fallback description below and keep the simulated speech label visible.

## Timed script

| Time | Action | Narration |
| --- | --- | --- |
| 0:00–0:16 | Start on the home screen. Open a fresh patient invitation. | “This is VisitEcho. If a patient leaves the clinic with the wrong understanding of a follow-up instruction, staff may never know. VisitEcho captures what the patient says, checks what they heard, and lets them replay the confirmed plan at home.” |
| 0:16–0:51 | Choose **English**, consent, and use **Simulated speech controls** → **Try a voice response** for one intake answer. Show **Patient-confirmed wording**. At the next intake prompt, select **Type instead** and use Wispr Flow desktop dictation in the answer field. Show the inserted text. Cut to **Your answers were sent**. | “Here the app uses simulated speech, so this fictional visit runs without API keys. The patient checks the words before sending them. Here I’m using Wispr Flow desktop dictation to enter a synthetic answer. The live in-app Speech API requires approved developer access.” |
| 0:51–1:16 | Select the visit in the staff queue. Show the intake summary. Enter `Follow-up visit` and `Return to the clinic on Friday morning.` Select **Save draft**, then **Confirm plan v1**. | “The clinician reads what the patient confirmed and supplies the instruction. In this fictional visit, that instruction is to return to the clinic on Friday morning.” |
| 1:16–1:55 | Select **Hear this instruction** and show teach-back. Submit `Not sure` through the retries and cut to staff review. Explain the fictional follow-up again off-camera and use **Record resolution** to document the result. | “The patient hears the instruction and explains it back. Here they’re still unsure after retrying. Staff get a review item, re-explain the instruction, and record the outcome.” |
| 1:55–2:22 | On patient view select **Play my plan** and capture a few seconds of audio. Select **Share recap** → **Create caregiver link**. Open the private recap in the caregiver window and show playback. | “The patient can replay the confirmed instructions and send a private, revocable link to a caregiver. This is the same plan the clinician approved.” |
| 2:22–2:35 | Close on the product name and the completed visit. | “We’d start with two multilingual outpatient clinics in Hyderabad and measure how often families complete the visit loop, how much time staff spend, and what each completed visit costs.” |

## YouTube upload copy

**Title** VisitEcho | Build for Bharat Hackathon Demo

**Description with desktop dictation**

```text
VisitEcho is a voice-first clinic prototype for multilingual intake, clinician-confirmed instructions, teach-back, and private replay for the patient and caregiver. This walkthrough uses a fictional visit and simulated in-app speech. It also shows Wispr Flow desktop dictation in the typed input. The live in-app Speech API requires approved developer access and has yet to be verified for this prototype.

Source code and local setup instructions
https://github.com/ManojAbhiram/VisitEcho
```

**Description with typed fallback**

```text
VisitEcho is a voice-first clinic prototype for multilingual intake, clinician-confirmed instructions, teach-back, and private replay for the patient and caregiver. This walkthrough uses a fictional visit, simulated in-app speech, and the typed fallback. The live in-app Wispr Speech API requires approved developer access and has yet to be verified for this prototype.

Source code and local setup instructions
https://github.com/ManojAbhiram/VisitEcho
```
