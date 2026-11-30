# VisitEcho clinic visit design

Build for Bharat Round 2 · 29 November 2026\
Status: Approved for design handoff

**Say it. Say it back. Hear it again.** VisitEcho gives patients a voice-first way to tell their story, hear the clinician's confirmed plan, and check their understanding before leaving. A patient who remembers the day but misses the time gets another chance to say it back. If the detail is still missing, the nurse sees the exact gap. The patient and their chosen caregiver can then replay the confirmed plan at home.

## Product structure

Use a mobile patient flow and a separate staff workspace, backed by one visit record and one deployment. The patient sees one task at a time. Staff stay in the queue while opening a visit's intake, plan, or teach-back results. Use the event's Docker template and confirm its runtime entry point before scaffolding.

| Step | Patient experience | Staff experience |
| --- | --- | --- |
| Start | Open the private visit link. Pick Telugu, Hindi, or English. Hear and read the consent prompt. Give consent by voice or tap, or ask staff for help. | Issue the private link and open the associated visit in the signed-in workspace after the patient consents. |
| Intake | Tap to speak or type. Review the captured answer and correct it if needed. Answer up to eight prompts. | See the original-language transcript, translation, and any missing or uncertain fields together. A configured danger flag moves the visit to the top of the queue for immediate staff review. |
| Consult | After routine intake, see “Your answers were sent,” “Please wait for clinic staff,” and the visit reference. Urgent review opens the dedicated nurse handoff. | Read the summary, consult the patient, and enter the plan as individual instructions. An authorized clinician reviews and confirms the plan before it can be played or assessed. |
| Teach-back | Hear the confirmed plan. Say or type it back. Hear the missed item again, with up to two repeat explanations, or ask to speak to staff. | See each instruction beside the patient's words, marked understood, partial, missed, or uncertain. Resolve a gap with the patient and record the outcome. |
| Take home | Replay or read the confirmed plan, ask a question about it, or choose to share the recap with a caregiver. The patient can delete the visit. | See the teach-back outcome and whether staff review is still pending. |

An unsupported clinic question can request staff help. An unsupported home question directs the patient to contact the clinic. If audio generation fails, show the confirmed text and offer a retry. Keep existing intake answers through an interrupted session so the patient can resume. Staff errors keep drafts visible and state whether a write was confirmed.

Urgent escalation replaces the intake view with a dedicated nurse handoff screen. Put “Please tell the nurse now” first, followed by the visit reference and current status. Keep this screen visible until staff records whether the patient should resume intake or move to consultation. Show the instruction in text even when audio is unavailable.

After the patient stops recording, keep the current question visible and show “Checking your answer…” in text. Disable recording until the result arrives. Then show the transcript for review or open the nurse handoff when required.

In local simulation mode, keep a “Simulated speech” text label in the header of every patient or staff view that uses simulated results. Verify it remains visible during intake, teach-back, and staff review.

While confirmed-plan audio is being prepared, keep the confirmed text readable and the playback control in place. Label the unavailable control “Preparing audio…” and enable “Play my plan” in the same position when ready. Keep the existing retry action if generation fails.

Keep routine staff queue refreshes quiet and preserve the queue, selected visit, and keyboard focus. Continue announcing urgent updates. If the queue stops receiving updates, retain the last known queue and selected visit. Show “Queue updates paused,” the time of the last successful update, and a retry action. Refresh the queue and clear the warning after a successful update.

When a successful queue load returns no visits, show “No visits in the queue” and make “Create visit link” the primary action. The action opens the private invitation flow.

### Consent, access, and intake

- Signed-in staff issue a private, opaque patient link or QR code. Before consent, the server may hold only the anonymous invitation and expiry, and the browser holds the current language choice. An affirmative voice response is processed in memory for consent only and discarded. The patient can also tap “I agree.” A successful consent action creates the visit and records who consented, method, prompt version, and time. Declining closes the invitation and leaves no intake record, draft, audio, or transcript. Both voice and typed intake start after the server accepts consent.
- The private link opens the same visit after reload or on another device. The short staff reference is a lookup label and grants no access. The patient can keep the private link for home replay. If it is lost, staff verify the patient using the clinic's process, revoke the old link, and issue a replacement. Use mock identities in the event deployment.
- Resolve each invitation atomically once. A repeated acceptance opens the existing visit, a stale decline after acceptance has no effect, and a declined or expired invitation grants no access.
- Intake covers complaint, duration, severity, associated symptoms, current medicines, allergies, and conditions. Ask only for missing or ambiguous fields, up to eight prompts. Default to the selected language. A reliable single or dominant language detected in the last answer sets the next spoken and written prompt. For mixed speech without a clear dominant language or uncertain detection, keep the selected language. The patient can override it at any turn.
- Label the source as “Verbatim transcript” only if supported and verified. Otherwise label it “Speech service transcript.” Show “Patient-confirmed wording” separately after correction or explicit confirmation. Translate and extract fields from the latest confirmed wording when available, and retain the source label. Staff see any danger flags above the details and the summary is labeled as patient-reported.
- A match in the clinic-reviewed fixed rule list, or uncertainty about potentially urgent input, pauses automated intake immediately. Show and, where audio is available, say “Please tell the nurse now.” Send the staff task at once. Ordinary missing details, such as an unclear duration with no urgency indicated, can be clarified within the prompt limit. If no answer was captured, offer retry or typing. If capture succeeded but transcription returns no reliable text, pause intake, show and when possible play “Please tell the nurse now,” and create an urgent staff task immediately. Signed-in staff can acknowledge the alert and record whether to resume intake or move to consultation. The patient sees “Waiting for the nurse” until that outcome is recorded. Acknowledgment keeps the task visible until resolution.

The returning-patient flow uses mock identities for the event and exposes lookup to signed-in staff. Each visit gets a separate record and access link. In the caregiver-assisted flow, staff establish who can consent. Record the consenting person and who supplied each intake and teach-back answer. Staff see “Caregiver understood” when the caregiver repeats the plan successfully. Keep captions and typing available in both patient flows. Build lookup and caregiver-assisted intake after the hosted core visit passes its checks.

### Confirming and closing the visit

- A nurse or doctor can draft a plan. The doctor can confirm it, and a nurse can confirm it when assigned the clinic's plan-confirmation permission. The confirmation view puts source wording beside the exact patient-facing plan, with dose, timing, and follow-up fields easy to review. The one-tap action records the staff identity, time, and exact plan version.
- Use only clinician-confirmed wording and language versions for spoken explanations, audio, repeat explanations, and answers. A plan question can select a matching confirmed item for playback or display. If wording or a translation needs to change, obtain clinician confirmation before release. Diagnosis, prescribing, and new advice are outside the workflow. For an unsupported question in the clinic, offer a staff-review request. At home, show and say “Please contact the clinic about this question.” Home questions do not create queue tasks.
- Partial, missed, and uncertain items all enter the same recheck and staff-review path. A single unresolved partial answer keeps the visit open and caregiver sharing unavailable. Recheck the item after the patient hears the confirmed instruction again. After two repeat explanations, send remaining gaps to staff and mark teach-back as requiring review. The patient can replay the confirmed plan while they wait. Staff must record the corrected response or a manual outcome with a reason before the visit is marked complete and caregiver sharing is available.

## Visual and motion design

Use navy text, cyan primary actions, bordered light surfaces, and plain-language status pills. Keep the patient controls at least 48 px tall with readable Telugu and Devanagari font fallbacks. Use red for urgent staff review, amber for unresolved teach-back, and green for resolved. Pair every color with a status label. The staff queue becomes a stacked list on narrow screens. [VisitEcho design system](../../DESIGN.md)

Use Noto Sans for English, Noto Sans Telugu for Telugu, and Noto Sans Devanagari for Hindi. Use the same family choices for prompts, transcripts, status labels, and controls. Verify that mixed-language prompts wrap without clipping or missing glyphs at 375 px.

At staff widths below 1024 px, show the queue and visit detail as separate full-width views. Selecting a visit opens its detail. “Back to queue” restores the last selection, scroll position, and keyboard focus. At 1024 px and above, keep the queue and selected visit details visible together.

Use the wireframe's palette as shared CSS color variables. Verify text contrast on each surface and tint at implementation time.

| Role | Color |
| --- | --- |
| App canvas / surface / secondary surface / divider | `#F6F8FA` / `#FFFFFF` / `#F1F4F7` / `#DDE3EA` |
| Main text / secondary text | `#0F1B2D` / `#5B6B7F` |
| Primary cyan / deeper cyan / selected surface | `#0E7490` / `#155E75` / `#ECFEFF` |
| Urgent text / urgent tint | `#B42318` / `#FDE8E6` |
| Needs-review text / needs-review tint | `#795000` / `#FDF1D8` |
| Resolved text / resolved tint | `#127A4A` / `#E3F5EC` |

| Surface | Library | Behavior |
| --- | --- | --- |
| Patient welcome | Aceternity Spotlight | Subtle cyan accent on the navy header. Keep the effect out of the reading and control areas, and use a static accent when reduced motion is enabled. |
| Recording | GSAP | Give the microphone a restrained pulse only while the microphone is recording. Stop the pulse on stop, error, and route exit. Show the recording state in text throughout. |
| Patient step change | GSAP | Transition the incoming prompt with a short opacity and vertical movement. Move focus to the new heading independently of motion. |
| Staff urgent review | Immediate state update | Move the visit to the top and announce the status change while preserving the selected visit and keyboard focus. |
| Caregiver sharing | Aceternity Animated Modal | Show exactly what will be shared, plus Cancel and Share. Provide an accessible dialog name, trapped focus, Escape, and focus restoration. Use a static dialog in reduced-motion mode. |

Use React for the frontend and choose its build setup after checking the event template. Use scoped `useGSAP` from `@gsap/react` with cleanup, and prefer opacity and transforms. Use Aceternity registry components only where specified and keep their motion scoped to their own elements. Verify reduced motion, keyboard paths, and narrow screens before shipping. [GSAP for React](https://gsap.com/resources/React/) · [Aceternity Spotlight](https://ui.aceternity.com/components/spotlight) · [Aceternity Animated Modal](https://ui.aceternity.com/components/animated-modal)

The [static wireframe](clinic-visit-wireframe.html) shows the patient intake, staff workspace, and take-home layout. Use the motion behavior in the [VisitEcho design system](../../DESIGN.md) for implementation.

## Data and handoffs

- Store the visit, consent event, intake answers, reviewer alerts, versioned plan, teach-back attempts, staff resolution, and replay access. Keep original-language transcript fields alongside translations. If verbatim capture is unavailable, label the provider output as a transcript and let the patient correct it.
- Separate intake progress, urgent review, plan confirmation, and teach-back status. A change in one status never clears an unrelated staff action. Prioritize urgent items, then unresolved teach-back, then routine visits. Sort each group by when it entered that state.
- Publish plan confirmation as a server-side write tied to the authorized clinician and the version they reviewed. A saved edit creates a draft. Confirmation of a revised version supersedes the old patient view and resets teach-back for the new version. Reject stale submissions against an outdated version and restore the latest confirmed view.
- Generate explanations, replay audio, share previews, and supported answers from the same confirmed plan version. Compare teach-back item by item and store the patient quote and reason for each gap. Route ambiguous or failed assessments to staff. An unavailable speech or assessment service leaves the visit resumable.
- Require staff authorization for queue, plans, and case details. Share the voice recap as a forwardable playback link scoped to one confirmed plan version. The patient can revoke it from the share screen. It expires after seven days or when that version is superseded, whichever comes first. A revised plan requires a fresh share link and freshly generated audio. The shared view excludes intake, teach-back answers, and staff notes. Authorize every audio request and range request against the current grant and plan version. Use private, no-store responses and keep audio URLs behind the same authorization. On revocation or supersession, block new requests from an open player and stop playback when it receives the updated status. Audio already buffered on a device may play before the update arrives. Keep transcript text and access tokens out of routine logs.
- Use synthetic visits throughout the hosted build and avoid persisting raw audio by default. A patient with private visit access can confirm deletion. Immediately revoke patient and caregiver access and reject queued or stale writes. Remove the visit data and generated audio, and use only a minimal deletion marker until outstanding work has expired. If cleanup is pending, keep access revoked and retry cleanup. Show completion only after cleanup succeeds.

## Build order and acceptance

1. Verify the official template and credentials, then test the PRD's proposed Wispr speech-to-text and Bulbul voice output. Check Telugu–English, Hindi–English, and a Telugu–Hindi–English turn for transcription, next-prompt language, and audible response. Use a permitted replacement provider if credentials or required capabilities are unavailable. The hosted voice-first acceptance gate requires usable speech recognition for both intake and teach-back in Telugu, Hindi, and English, plus spoken output in those languages. The three scripted mixed-language checks are also required. If every permitted provider fails either gate, mark voice acceptance as unmet and include the exact unsupported cases in the submission. Document limitations outside these checks separately. Keep typing and captions available under the intake and staff review rules.
2. Build and host the shared visit record, role access, consent, intake, escalation, clinician confirmation, and teach-back. The PRD targets November 29 for this checkpoint. Confirm the actual submission cutoff on the participant dashboard.
3. Complete teach-back, human resolution, replay, constrained questions, caregiver sharing, and deletion. Exercise a plan amendment after a patient begins teach-back.
4. Apply the visual system, GSAP transitions, and Aceternity components. Verify the complete flow on a phone and staff desktop with keyboard access and reduced motion. The PRD targets November 30 for polish and submission materials. If time runs short, prioritize the hosted core and confirmed replay, then sharing and plan questions, then returning-patient lookup and caregiver-assisted intake.
5. Deploy the container, verify the public HTTPS link and microphone flow, and package the source, live link, public walkthrough, and idea deck. Keep the link working through December 2. [Build for Bharat dashboard](https://hackos.scaler.com/wispr/dashboard.html)

| Acceptance check | Expected result |
| --- | --- |
| Consent declined or microphone denied | Declining by tap or voice leaves no saved intake, audio, or transcript. Tap consent works with blocked microphone access and enables typed intake. |
| Invitation tested in two browsers | Accept twice and find the same visit. A late decline after acceptance leaves the visit accessible. A declined or expired invitation cannot start intake. |
| Mixed-language intake | Telugu–English, Hindi–English, and Telugu–Hindi–English turns are captured and reviewable. Verify the next written and spoken prompt language, including the language fallback. Intake finishes within eight turns, with missing details visible to staff. |
| Recording submitted | Delay the speech result after Stop. The current question stays visible with “Checking your answer…” and recording is unavailable until the transcript review or required nurse handoff appears. |
| Confirmed audio preparing | Delay generation after confirmation. The confirmed text stays readable and the unavailable playback control says “Preparing audio…”. When audio is ready, “Play my plan” is enabled in the same position. |
| Staff queue connection lost | Disconnect while staff have a visit selected. The cached queue and selection stay visible with “Queue updates paused,” the last update time, and retry. Reconnect and verify that the queue refreshes and the warning clears. |
| Routine staff queue refresh | Keep a visit selected and a control focused through several successful refreshes. The view stays steady and shows no routine refresh indicator. Urgent updates are still announced. |
| Staff queue empty | Load an empty queue successfully. “No visits in the queue” and “Create visit link” are visible. The action opens the private invitation flow. |
| Routine intake sent | Complete a routine intake. The patient sees “Your answers were sent,” “Please wait for clinic staff,” and the visit reference. |
| Urgent queue | All 10 configured synthetic positive cases immediately replace intake with the dedicated nurse handoff screen, with audio when available, and reach the top of the signed-in staff queue within five seconds. Verify the heading, visit reference, and status remain visible until staff records the next step. Evaluate routine and negated statements separately. Staff acknowledgment keeps the item visible until resolution. |
| Captured audio with no transcript | Simulate successful capture and a transcription response with no text. The patient sees the nurse instruction and intake pauses while the staff task opens. |
| Clinician confirmation | A draft never appears on the patient view. The newly confirmed version is the only version played and assessed. A stale teach-back submission cannot close the new plan. |
| Teach-back agreement | Target at least 85% agreement against 30 labeled synthetic responses that include partial, uncertain, negated, and contradictory answers. Require zero false “understood” results on clinician-designated critical details in this set. If aggregate agreement falls below 85%, staff review every result until the scorer passes a fresh labeled set. If aggregate agreement passes but a critical detail receives a false “understood,” require staff review for all critical details until a fresh validation set shows zero critical false passes. |
| Partial teach-back | With one partial item and all others understood, repeat the confirmed instruction and recheck. After two tries, sharing remains unavailable and staff get the item for review. |
| Voice turnaround | Aim for four seconds per spoken turn on the hosted build. Measure from the end of recording to the start of the next spoken prompt. |
| Take-home and caregiver access | Replay matches the current confirmed plan. Unsupported clinic questions can request staff help. Unsupported home questions direct the patient to the clinic. Canceling share creates no link. In a fresh browser, an expired, revoked, or superseded link is unusable. |
| Caregiver recap unavailable | An expired, revoked, superseded, or deleted recap shows “This recap is no longer available” and “Ask the person who shared it for a new link.” All four cases show the same copy without visit details. |
| Open caregiver player | Revoke a link and repeat with a superseded plan. The open player stops on the updated status, and any new media or range request is denied. |
| Deletion with work in flight | Delete during an audio job. Reopening either private link fails immediately, the queued job cannot save new data, and cleanup removes existing visit assets. |
| Responsive and reduced motion | Patient flow fits at 375 px, staff workspace is usable at 1280 px, and statuses remain readable without color or animation. Recording and playback remain clearly labeled. |
| Staff tablet navigation | At 768 px and 1023 px, open a visit from the keyboard and return with “Back to queue.” Verify that the selection, scroll position, and focus are restored. At 1024 px and 1280 px, verify the queue and visit detail are visible together. |

## Open dependencies

- The official Round 2 template, judging details, and any event-provided speech API credentials still need confirmation from the participant dashboard. Confirm the submission cutoff there.
- Confirm which speech provider and transcript setting the official kit supports. The public dashboard does not establish whether the event API returns verbatim output.

## The assignment

Run one synthetic visit from a patient phone and staff desktop, including a missed follow-up detail, a staff resolution, and playback on a fresh caregiver link. Save the timings and exact points where either role gets stuck.

## What I noticed

- Your “full end to end” requirement made the staff handoff and home replay part of the same visit, so the workflow can be tested through to the caregiver.
- The recording pulse and share preview apply VisitEcho’s visual language to specific patient actions.

<!-- gstack:office-hours:concerns:start -->
## Reviewer Concerns

Disposition: CONCERNS_RECORDED

Stop: CONVERGENCE

### R2-1 — completeness (blocking)

**Problem**

> Urgency handling still depends on knowing that input was possibly urgent when the speech service fails. If a recording was captured but no trustworthy speech result returns, the app has no content from which to establish urgency. The general failed-recording path can continue with retry or typing even though a danger sign could have been in that answer.

**Remedy**

> Distinguish a recording that never captured an answer from a captured answer that cannot be interpreted reliably. For an unreadable answer whose urgency cannot be ruled out, define the immediate patient instruction and staff task. Add one acceptance case where the recorder succeeds and transcription fails without returning any text.

### R2-2 — completeness (blocking)

**Problem**

> The recheck starts only for missed and uncertain items, although the journey explicitly scores items as partial. A partial dose, timing, or follow-up response has no defined recheck transition or clear terminal treatment when it is the sole remaining gap.

**Remedy**

> Include partial alongside missed and uncertain in re-explanations, rechecks, and the staff hold after the retry limit. Verify that one partial response alone cannot complete the visit or unlock sharing.

### R2-3 — feasibility (blocking)

**Problem**

> The hosted voice-first minimum requires microphone capture and spoken output, but does not expressly require successful speech recognition for intake and teach-back in each supported language. A device can capture audio and play prompts while every answer falls back to typing. Documenting code-mixed limitations also leaves the acceptance outcome undefined when a required mixed-language case fails on every permitted provider.

**Remedy**

> Require usable input recognition and spoken output across the three supported languages and state the decision if no permitted provider meets that baseline or the required mixed-language acceptance cases. Specify which cases gate the submitted voice-first claim and which limitations can be documented without blocking it.

### R2-4 — feasibility (minor)

**Problem**

> Design handoff links should resolve inside the checkout so the required visual and motion behavior can be verified.

**Remedy**

> Label those links as supplementary and keep required specifications in the checkout-local design or wireframe.

### R2-5 — clarity (minor)

**Problem**

> The wireframe still gives its secondary controls a 46 px base while the design specifies a minimum of 48 px. The 48 px target minus the 46 px base is a 2 px difference.

**Remedy**

> Set the static patient controls to a 48 px minimum.

### R2-6 — clarity (minor)

**Problem**

> The assignment still asks only for timing and stuck points. It does not request evidence that the patient, staff, and caregiver saw the same confirmed plan through teach-back and resolution.

**Remedy**

> Capture the exact confirmed item, patient answer, staff gap label and resolution, and caregiver replay version in the assignment.

### R2-7 — consistency (blocking)

**Problem**

> The general journey says an unsupported question routes to staff. The newly differentiated home behavior explicitly creates no queue task and tells the patient to contact the clinic. The two instructions produce different outcomes for the same unsupported at-home question.

**Remedy**

> Qualify the journey-level routing sentence with the clinic and home distinction used in the detailed behavior and acceptance row.

### R2-8 — completeness (blocking)

**Problem**

> The same patient invitation now opens across devices, but repeated or concurrent consent can create two visits, or a delayed decline can close an invitation after another device consented. The handoff promises one visit identity without defining what a repeated or conflicting decision does.

**Remedy**

> Make the invitation transition resolve once. A retried acceptance after success should open the existing visit, an accepted invitation should survive a stale decline, and a declined or expired invitation should grant no access. Verify this with two browsers or a retried acceptance.

### R2-9 — completeness (blocking)

**Problem**

> Streaming alone does not enforce revocation if the audio URL is independently reusable, a cache can still serve it, or an already-open player can start or continue fetching the expired version. The fresh-browser link test covers the share wrapper but not those playback paths.

**Remedy**

> Apply current access and version checks to playback requests and prevent independently reusable or publicly cached audio. Test an already-open player and its media requests after revocation or plan supersession, and define the limit for audio already buffered by the device.

### R2-10 — clarity (blocking)

**Problem**

> The acceptance row adds both overall agreement and a critical-item criterion, but 'those items' has no defined target when overall agreement alone fails. A failed release check could leave automatic passes enabled for other items even though the scorer did not meet the stated threshold.

**Remedy**

> Specify the release behavior separately for aggregate failure and critical false passes, including which cases require staff review and when automatic passes are enabled again.

### Prior finding evidence

**R1-4 → R2-1 (persisting)**

> The design gives a nonurgent clarification example and says to pause when a failed speech call follows 'possibly urgent input.' It still leaves an unreadable captured answer with no interpretable urgency outside that explicit handoff.

**R1-12 → R2-2 (persisting)**

> The closing section adds a retry limit, staff outcome, replay while waiting, and a sharing hold, but only missed and uncertain items explicitly enter rechecking. The disposition of a partial item remains unspecified.

**R1-21 → R2-3 (persisting)**

> The design names a permitted replacement and requires microphone capture and spoken output. It still leaves the recognition baseline and the disposition when neither the proposed provider nor any permitted replacement meets it unspecified.

**R1-22 → R2-4 (unverified)**

> The same four links still point outside the repository checkout and are not labeled as supplementary. Their availability cannot be verified with repository evidence.

**R1-23 → R2-5 (persisting)**

> The wireframe's .control rule still sets min-height to 46 px while the design specifies 48 px.

**R1-25 → R2-6 (persisting)**

> The assignment specifies a missed detail, staff resolution, and fresh-link playback, but only asks to save timing and stuck points.

### Unresolved at the cap

1. R2-1 — completeness (blocking): Urgency handling still depends on knowing that input was possibly urgent when the speech service fails. If a recording was captured but no trustworthy speech result returns, the app has no content from which to establish urgency. The general failed-recording path can continue with retry or typing even though a danger sign could have been in that answer.
2. R2-2 — completeness (blocking): The recheck starts only for missed and uncertain items, although the journey explicitly scores items as partial. A partial dose, timing, or follow-up response has no defined recheck transition or clear terminal treatment when it is the sole remaining gap.
3. R2-3 — feasibility (blocking): The hosted voice-first minimum requires microphone capture and spoken output, but does not expressly require successful speech recognition for intake and teach-back in each supported language. A device can capture audio and play prompts while every answer falls back to typing. Documenting code-mixed limitations also leaves the acceptance outcome undefined when a required mixed-language case fails on every permitted provider.
4. R2-7 — consistency (blocking): The general journey says an unsupported question routes to staff. The newly differentiated home behavior explicitly creates no queue task and tells the patient to contact the clinic. The two instructions produce different outcomes for the same unsupported at-home question.
5. R2-8 — completeness (blocking): The same patient invitation now opens across devices, but repeated or concurrent consent can create two visits, or a delayed decline can close an invitation after another device consented. The handoff promises one visit identity without defining what a repeated or conflicting decision does.
6. R2-9 — completeness (blocking): Streaming alone does not enforce revocation if the audio URL is independently reusable, a cache can still serve it, or an already-open player can start or continue fetching the expired version. The fresh-browser link test covers the share wrapper but not those playback paths.
7. R2-10 — clarity (blocking): The acceptance row adds both overall agreement and a critical-item criterion, but 'those items' has no defined target when overall agreement alone fails. A failed release check could leave automatic passes enabled for other items even though the scorer did not meet the stated threshold.

issues verified: 7 of 7

Verification is deterministic: a fix counts when its `applied_text` is in the current design and absent from the round-2 snapshot. It confirms applied edits, never a review verdict; no reviewer was launched past the cap.
<!-- gstack:office-hours:concerns:end -->
