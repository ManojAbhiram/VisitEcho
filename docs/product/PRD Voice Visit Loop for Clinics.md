# VisitEcho product requirements

Nov 29, 2026 · @Abhiram

**Say it. Say it back. Hear it again.** VisitEcho is a voice assistant for government clinics and primary health centres. It captures the patient's story, checks their understanding of the doctor's plan by having them say it back, and lets them replay the confirmed plan later.

## Problem

Nodding is not understanding: in a crowded clinic, a patient's "yes, I understood" is the only proof the visit worked, and it is not proof. A patient may say yes to be polite, to keep the queue moving, or because they do not know what they missed. The clinic has no way to hear what the patient actually took away.

Information leaks at three points:

- **Telling.** The story passes through translation, hurried notes and paper forms, and details drop out before the doctor sees them.
- **Hearing.** The plan is given in a few rushed sentences, in vocabulary the patient may not follow.
- **Keeping.** At home the dose, timing and follow-up date are forgotten, and the family member who manages the medicines was not in the room.

## Users

| User | Need | Pain today |
| --- | --- | --- |
| Patient (elderly, low-literacy, regional-language speaker) | Explain the problem and understand the plan by speaking | Forms are in English, advice is rushed |
| Parent or caregiver | Speak for a child or a relative | Repeats the history at every visit |
| Nurse | Know who needs help first and who did not understand | No way to check understanding in a crowded queue |
| Doctor | A short, reliable summary before the consult | A few minutes per patient, notes lost in translation |
| Deaf or speech-impaired patient | Another way in | Rarely considered in clinic workflows |

## Goals and non-goals

**Goals**

- A patient completes intake by speaking in their own language, mixing words freely.
- The doctor gets a summary with danger signs first and the patient's words preserved.
- The nurse sees evidence of what each patient understood before they leave.
- The patient can replay the plan by voice at home.

**Non-goals**

- No diagnosis and no prescribing.
- No replacement of the clinic's records system.
- No sign-language recognition.
- No live ABDM integration in the MVP (a mock ID or phone number stands in).

## Scope

| Feature | Priority | Notes |
| --- | --- | --- |
| Voice intake with follow-up questions | P0 | Language auto-detect, code-mixed speech, max 8 turns |
| Doctor summary with original words | P0 | Danger flags first, English translation beside the patient's words |
| Danger-sign rules | P0 | Fixed rule list, not model judgment |
| Clinician-confirmed plan | P0 | One-tap confirmation before anything reaches the patient |
| Voice teach-back | P0 | Patient says the plan back, scored item by item |
| Nurse dashboard | P0 | Urgency-sorted queue, understanding status |
| Spoken memory of the visit | P1 | Answers come only from the confirmed plan |
| Family voice recap | P1 | A voice note the patient can forward |
| Uncertainty flags in the summary | P1 | For example, patient unsure about duration |
| Returning-patient lookup | P2 | By phone number |
| Child mode and icon or caption fallback | P2 | Only if time allows |

## User flow

1. The patient gives spoken consent and starts talking in their own language.
2. The assistant asks follow-up questions and fills the intake slots, keeping the patient's original words.
3. A danger sign moves the patient to the top of the nurse queue and tells them to alert the nurse.
4. The doctor reads the summary and consults the patient.
5. The doctor or nurse enters the plan and confirms it in one tap.
6. The assistant explains the plan by voice in the patient's language.
7. The patient says the plan back. The assistant scores each item, re-explains what was missed, and re-checks.
8. The nurse sees "understood" or "needs a human" with the specific gaps. The patient keeps the plan as a spoken memory.

## Functional requirements

| ID | Requirement | Done when |
| --- | --- | --- |
| FR1 | Transcribe code-mixed speech in Telugu, Hindi and English | A mixed sentence is transcribed and the next question comes back in the same language |
| FR2 | Fill slots: complaint, duration, severity, associated symptoms, medicines, allergies, conditions | Intake finishes in 8 turns or fewer, each slot holds the original words |
| FR3 | Flag danger signs with a fixed rule list | All 10 test cases are flagged and the patient is told to alert the nurse |
| FR4 | Produce the doctor summary | One screen: flags first, fields, original words beside translation |
| FR5 | Take the plan from the nurse or doctor | Nothing is sent to the patient before one-tap confirmation |
| FR6 | Explain the confirmed plan by voice | The wording comes from the confirmed plan |
| FR7 | Run teach-back | Each item scored understood, partial or missed, with up to 2 re-explanations |
| FR8 | Show the nurse dashboard | A danger-flag patient reaches the top within 5 seconds |
| FR9 | Answer questions about the visit | Answers use only the confirmed plan, anything else gets "ask the nurse" |
| FR10 | Send a family voice recap | The patient can forward a voice note of the plan |

## Safety and consent

- The assistant never diagnoses. The summary carries the line "Patient-reported information, not a diagnosis".
- The assistant never invents advice. Everything said to the patient comes from the clinician-confirmed plan.
- The patient gives spoken consent before anything is saved, and can delete their record.
- If the model is unsure or a danger sign appears, the assistant stops and says "please tell the nurse now".
- The demo uses synthetic patients only.

## Architecture

- **Backend:** Python with FastAPI in the Docker template, with SQLite or Postgres.
- **Frontend:** a mobile-friendly web page with one large microphone button, plus the nurse dashboard.
- **Speech:** Wispr Flow for speech-to-text (live over WebSocket, REST as a fallback) and Bulbul for text-to-speech.
- **Model use:** the language model extracts slots and compares the patient's answer to the plan. Danger rules and patient-facing wording come from fixed rules and the confirmed plan.

## Success metrics

These are proposed targets for the demo, not measured results.

| Metric | Target | How measured |
| --- | --- | --- |
| Danger-sign recall | 100% | 10 rule test cases |
| Teach-back scoring agreement | 85% or higher | 30 hand-labelled patient answers |
| Intake length | 8 turns or fewer | Test conversations |
| Time per spoken turn | 4 seconds or less | Timed on the live link |

## Timeline

| Date | Deliverable |
| --- | --- |
| 29 Nov | Intake, danger rules, plan confirmation and teach-back working end to end, deployed to the live link |
| 30 Nov | Nurse dashboard polish, fixes for the 3 worst test failures, video, deck, submission |
| Until 2 Dec | Live link stays up and works on a phone |

## Risks

| Risk | Mitigation |
| --- | --- |
| Model gives wrong advice | Patient-facing wording comes only from the confirmed plan |
| Misheard dose or timing | Nurse confirmation screen shows the transcript beside the plan |
| Speech model struggles with dialects | Test set of messy sentences, plus a tap-to-type fallback |
| Recording without clear consent | Spoken consent first, delete option, synthetic data in the demo |
| Not enough time | Cut P1 and P2 first, keep the P0 flow working end to end |

## Open questions

- Does the hackathon template allow paid speech and language model APIs?
- Which language mix will the demo use?
- Does the video need clinic footage, or is a screen recording enough?
- Can Wispr Flow return the patient's unedited words? It is built to tidy speech, and the doctor summary needs the original wording. Also test Telugu-Hindi-English mixes on day one.
