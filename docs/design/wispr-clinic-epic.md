## Implementation plan
# Build VisitEcho’s end-to-end clinic visit

## Context and current state

**Say it. Say it back. Hear it again.** Patients need to explain why they came, hear the clinician’s plan in a language they understand, and repeat it back before they leave. Staff need to see what was missed and resolve it. Patients and caregivers need a way to replay the confirmed plan at home.

The workspace currently contains a PRD, an approved design, and a static wireframe. This is a greenfield build for Scaler’s Build for Bharat event, using synthetic visits. The official Docker template, speech credentials, and submission cutoff are pending. The epic will stay local until there’s a GitHub destination. [PRD](<../product/PRD Voice Visit Loop for Clinics.md>) · [Approved design](clinic-visit-design.md) · [Wireframe](clinic-visit-wireframe.html)

## Scope and sequence

| Work item | Delivers | Depends on |
|---|---|---|
| **1. Foundation and access** | One shared visit record, signed-in staff workspace, private patient invitation, voice or tap consent, and scoped access. Begin with a minimal local Docker setup and synthetic visits. Verify the event template and speech provider capabilities when the kit is available. | Official event template for event deployment and submission |
| **2. Intake and staff queue** | Voice and typed intake in Telugu, Hindi, and English. Reviewable patient wording, staff summary, fixed-rule escalation, and a queue ordered by urgency. | 1 |
| **3. Confirmed plan and teach-back** | Authorized confirmation, patient playback, item-by-item teach-back, and staff resolution. Host this core visit before adding the remaining flows. | 1–2 |
| **4. Take-home and caregiver access** | Replay, questions answered from the confirmed plan, a forwardable audio recap link, revocation, and deletion. | 3 |
| **5. Visual quality and assisted visits** | VisitEcho design system, GSAP recording and step transitions, Aceternity Spotlight and share dialog, returning-patient lookup using mock identities, and caregiver-assisted intake. | Core flow for visual integration, confirmed plan and sharing for final checks |

Use one React build with a phone-first patient flow and a separate staff workspace. Serve it with one FastAPI application in one Docker deployment. Group patient, staff, and caregiver routes around shared visit logic and a speech adapter. Keep that application logic independent of the local Docker packaging. Use the official template's build entry point and file paths for event deployment and submission. The visit keeps intake, urgency, plan version, and teach-back status independent so resolving one task cannot clear another. Diagnosis, prescribing, clinic records replacement, live ABDM integration, and sign-language recognition are outside the event scope.

Persist visits in SQLite on a persistent volume attached to the single application instance. Keep visit state changes transactional. Replace the container in a verification run and confirm that the same visit can resume. Confirm that the event host supports the required volume. Revisit the database choice before deployment if it does not.

Provide an opt-in local “Simulated speech” mode through the shared speech adapter. Use deterministic synthetic fixture results. Put a persistent “Simulated speech” text label in the header of each local patient or staff view that uses those results. Verify it remains visible across patient intake, teach-back, and staff review while simulation is active. Prevent the mode in the event deployment. Use real provider recognition and playback to verify the hosted language cases.

After a plan confirmation commits, start audio generation for the confirmed patient-facing language. Show the confirmed text immediately. Keep the playback control in place and unavailable with the label “Preparing audio…” until audio is ready, then enable “Play my plan” in the same position. Allow retry if generation fails. Continue checking the current plan and access permissions on each media request.

## Acceptance criteria

1. **Consent and access.** Declining leaves no intake data. Tap consent works when the microphone is blocked. Accepting the same invitation twice opens one visit. A short staff reference grants no patient access.
2. **Intake and language.** Voice recognition works for intake and teach-back in Telugu, Hindi, and English, with spoken output in each. Run all three scripted mixed-language cases from the design. Verify the next prompt’s language and stop intake within eight prompts. Keep captions, typing, and transcript correction available. After Stop, keep the current question visible, show “Checking your answer…”, and disable recording until the result arrives. Then show the transcript for review or open the nurse handoff when required.
3. **Escalation.** All ten configured synthetic positive cases stop automated intake, immediately open the dedicated nurse handoff screen, and reach the top of the staff queue within five seconds. The handoff screen puts “Please tell the nurse now” first, then the visit reference and current status. It stays visible until staff records the next step, including when audio is unavailable. Captured audio with no reliable transcript opens the same handoff and a staff task. Staff acknowledgment keeps the task visible until resolution.
4. **Plan confirmation.** Only an authorized staff member can publish the exact plan they reviewed. The patient can access only the current confirmed version. Publishing a revision resets teach-back and invalidates existing caregiver links for the previous version.
5. **Teach-back.** Require at least 85% agreement on 30 labeled synthetic responses and zero false “understood” outcomes on critical items. A failed aggregate check routes every result to staff. If only the critical-item check fails, staff review all critical items. After two re-explanations, any unresolved partial, missed, or uncertain item holds completion and sharing until staff records the outcome.
6. **Replay and sharing.** Replay uses the confirmed plan. Unsupported home questions direct the patient to the clinic. A caregiver link expires after seven days and becomes unusable earlier on revocation, plan supersession, or deletion. Each new media request checks access. Deletion revokes access immediately and prevents pending jobs from restoring visit data.
7. **Usability and submission.** Test the patient flow at 375 px and staff at 1280 px, including keyboard and reduced-motion paths. Use the [canonical design system](../../DESIGN.md) colors as shared CSS variables. Use Noto Sans for English, Noto Sans Telugu for Telugu, and Noto Sans Devanagari for Hindi. Check mixed-language prompts at 375 px for missing glyphs or clipping. Verify at least 48 px for patient controls, including secondary actions. Measure spoken turns against the four-second target. Package the source, HTTPS live link, public walkthrough, and idea deck. Keep the link working through December 2.

## Visit storyboard

| Step | What the user does | What the design should help them feel or understand |
|---|---|---|
| Open the visit | Patient opens the private link, chooses a language, and reads or hears the consent prompt. | In control of how to start and whether to continue. |
| Tell the story | Patient speaks or types, sees “Checking your answer…” after recording, and reviews the transcript. | Confident about what was captured and able to correct it. |
| Wait for staff | After routine intake, the patient sees “Your answers were sent,” “Please wait for clinic staff,” and the visit reference. The dedicated nurse handoff appears when urgent review is needed. | Clear that the answers arrived and whether to wait or speak to the nurse now. |
| Confirm the plan | Staff compare the source wording with the patient-facing plan and confirm the exact version. | Confident about what the patient will hear. |
| Say it back | Patient repeats the instructions. Staff see any unresolved item beside the patient's answer. | Comfortable trying again and able to get help with the specific gap. |
| Use the plan later | Patient replays the confirmed plan and can share a private recap after the visit is complete. | Able to find the instructions again and see what the caregiver can access. |

In the first five seconds, the patient can identify the task and available languages. During the visit, they can see what was captured and what action comes next. Later, they can revisit the confirmed plan from the private link.

## Verification and rollback

Fetch an authenticated staff queue snapshot every two seconds while staff are signed in and viewing the workspace. Keep routine refreshes quiet and preserve the queue, selected visit, and keyboard focus. Continue announcing urgent updates. Verify all ten urgent cases reach the visible hosted queue within five seconds. If updates stop, retain the last known list and selected visit. Show “Queue updates paused,” the time of the last successful update, and a retry action. In a disconnected session, verify that staff can see the warning and selected visit. After reconnecting, verify that the list refreshes and the warning clears.

When a successful queue load returns no visits, show “No visits in the queue” with “Create visit link” as the primary action. Verify that the action opens the private invitation flow from the empty queue.

Below 1024 px, staff open a selected visit in a full-width detail view. “Back to queue” restores their selection, scroll position, and keyboard focus. Verify this at 768 px and 1023 px. At 1024 px and 1280 px, verify that the queue and detail remain visible together.

For an expired, revoked, superseded, or deleted caregiver recap, show “This recap is no longer available” and “Ask the person who shared it for a new link.” Verify that all four cases show the same message without visit details.

| Layer | Evidence |
|---|---|
| **Fixture checks** | Ten positive escalation cases, routine and negated examples, and 30 labeled teach-back responses. Fixtures establish behavior on those cases. |
| **Integration** | Two-browser consent, authorization boundaries, stale plan submissions, caregiver media revocation, and deletion during an audio job. Stubbed speech tests verify application behavior during failure. |
| **Hosted walkthrough** | Run a full synthetic visit from a patient phone and signed-in staff desktop, resolve a missed instruction, and replay it on a fresh caregiver link. Test real speech separately in the three supported languages and scripted mixes. |

If a release breaks the hosted flow, restore the last passing container revision and recheck visit access and live microphone behavior. Use a forward fix for any data change that would make an older revision incompatible.

## What already exists

The approved clinic visit design and static wireframe provide the flow and visual direction. [VisitEcho’s design system](../../DESIGN.md) defines palette, typography, and component tokens. The design specifies roles for GSAP and Aceternity UI and describes the share dialog’s accessibility. The application component library is pending.

## Out of scope

- Diagnosis and prescribing stay with clinical staff.
- Clinic records replacement and live ABDM integration remain outside the event build. Use mock visit identities.
- Sign-language recognition remains outside the event build. The accepted flow includes captions and typing.

## Implementation Tasks

Effort estimates assume the event template and the core feature for each item already exist. Application file paths depend on the template. These tasks track only the decisions made in this review.

- [ ] **T1 (P1, human ~2h, CC ~15min)** — Patient intake — Show the dedicated nurse handoff
  - Surfaced by Information hierarchy · D2.
  - Verify by testing the following behavior. Trigger urgent review with audio unavailable and confirm instruction, reference, and status persist until staff records the next step.
- [ ] **T2 (P1, human ~1h, CC ~10min)** — Patient intake — Show processing on the current prompt
  - Surfaced by Interaction states · D3.
  - Verify by testing the following behavior. Delay transcription after Stop and verify the current prompt, processing label, and recording lock.
- [ ] **T3 (P1, human ~2h, CC ~15min)** — Staff queue — Keep the last known queue during an outage
  - Surfaced by Interaction states · D4.
  - Verify by testing the following behavior. Disconnect while viewing a selected visit and verify the warning, timestamp, retry, preserved selection, and recovery.
- [ ] **T4 (P2, human ~1h, CC ~10min)** — Staff queue — Give the empty queue a way to create a visit
  - Surfaced by Interaction states · D5.
  - Verify by testing the following behavior. Load an empty queue and open the private invitation flow from Create visit link.
- [ ] **T5 (P2, human ~1h, CC ~10min)** — Patient intake — Confirm that routine intake was sent
  - Surfaced by Patient journey · D6.
  - Verify by testing the following behavior. Complete routine intake and verify the confirmation, waiting instruction, and visit reference.
- [ ] **T6 (P2, human ~2h, CC ~15min)** — Shared UI — Apply the approved Noto Sans families
  - Surfaced by Visual specificity · D7.
  - Verify by testing the following behavior. Check mixed-language patient and staff text for clipping or missing glyphs at 375 px.
- [ ] **T7 (P2, human ~2h, CC ~15min)** — Shared UI — Apply the approved shared palette
  - Surfaced by Design system · D8.
  - Verify by testing the following behavior. Verify the canonical DESIGN.md color tokens and text contrast on the affected surfaces and status tints.
- [ ] **T8 (P2, human ~3h, CC ~25min)** — Staff workspace — Open visit details full-width on tablets
  - Surfaced by Responsive design · D9.
  - Verify by testing the following behavior. Verify selection, focus, and scroll restore at 768 and 1023 px and the split view at 1024 and 1280 px.
- [ ] **T9 (P2, human ~1h, CC ~10min)** — Caregiver recap — Give unavailable links one clear recovery message
  - Surfaced by Remaining design decisions · D10.
  - Verify by testing the following behavior. Open expired, revoked, replaced, and deleted recaps and verify the same copy, next step, and absence of visit details.
- [ ] **T10 (P2, human ~30min, CC ~5min)** — Shared UI — Keep the local simulation label visible
  - Surfaced by re-review D2, approved 1A.
  - Verify the header label on local intake, teach-back, and staff review. The event runtime must never enable simulation.
- [ ] **T11 (P2, human ~1h, CC ~10min)** — Patient plan — Keep playback in place while audio prepares
  - Surfaced by re-review D3, approved 2A.
  - Delay generation and verify the confirmed text remains readable and the playback control enables in place.
- [ ] **T12 (P2, human ~1h, CC ~10min)** — Staff queue — Keep routine refreshes quiet
  - Surfaced by re-review D4, approved 2C.
  - Observe multiple routine refreshes with keyboard focus in the selected visit, then verify urgent announcements and outage recovery.

## Design Review Completion Summary

| Pass | Before | After | Outcome |
| --- | --- | --- | --- |
| Initial assessment | 8/10 | | Re-review focused on engineering changes |
| 1. Information hierarchy | 8/10 | 9/10 | Persistent simulation label adds context without displacing the primary action |
| 2. Interaction states | 8/10 | 9/10 | Confirmed audio preparation and quiet background refresh specified |
| 3. Patient journey | 9/10 | 9/10 | Earlier storyboard and clinic handoffs still apply |
| 4. Visual specificity | 8/10 | 8/10 | Existing app hierarchy and motion treatment apply. Welcome composition awaits a rendered app |
| 5. Design system | 9/10 | 9/10 | Previously approved palette and three-script typography apply to the new states |
| 6. Responsive and accessibility | 9/10 | 9/10 | Existing breakpoints, touch targets, and focus restoration retained. Added quiet-refresh focus verification |
| 7. Remaining design decisions | | | All three re-review decisions approved. Zero deferred |
| **Overall, lowest rated pass** | **8/10** | **8/10** | Three new decisions and nine carried tasks |

No new deferred design TODOs or scope changes. The existing wireframe remains a static reference. It uses a 46 px minimum for secondary controls. Implementation follows the accepted 48 px requirement and its verification check. No configured image credential was available for new mockups. The official template, speech credentials, and event cutoff remain build dependencies.

### Unresolved Decisions

None from this review.

## Engineering review scope

Target: Build VisitEcho’s end-to-end clinic visit. Feature scope retained as approved in the epic and design review.

Structure: B, Smaller arrangement, approved in D1. Plan one React build and one FastAPI application in one Docker deployment. Group patient, staff, and caregiver routes around shared visit logic and a speech adapter. The initial 8–12 source-file estimate excludes template files and tests.

Scope accepted as-is. R1 approved in D2. Use a minimal local Docker setup for synthetic visits while the kit is pending. The official template remains required for event deployment and submission. R2–R5 record the approved storage, local speech, queue transport, and audio generation choices. The seven-day share lifetime was already approved in the design.

## Decision ledger

### R1: Local build start

Finding: R1, High, high confidence, engineering review. The [approved design](clinic-visit-design.md:10) requires verification of the official template before scaffolding. That creates a dependency for otherwise local work.

Plan baseline: Full event scope and one deployment approved. The official template remains a submission requirement. Arrangement B was approved in D1. No local fallback has been approved.

Runtime evidence: Workspace inspection found the PRD, design, wireframe, and epic. The official template and application runtime are absent. Event compatibility and speech credentials are unverified.

Comparison grid:

| Commitment | Baseline | A. Local start | B. Wait for template |
| --- | --- | --- | --- |
| Start of scaffolding | After official template verification | Begin locally using minimal Docker packaging and the approved arrangement | Begin when official template arrives |
| Testing data | Synthetic visits | Synthetic visits | Synthetic visits |
| Event deployment and submission | Official template required | Official template required | Official template required |
| Storage, speech, queue, and media decisions | Pending | Pending | Pending |
| Timing estimate | Unknown | 1–2 hours engineering or 15–30 minutes with Codex for setup and adaptation, subject to the template | Setup time unknown, start depends on the kit |

Question D2:

**D2 — Can local development start while the official template is pending?**

The Wispr epic still requires the official Docker template, and the [design](clinic-visit-design.md:10) places that check before scaffolding. The template is unavailable. Waiting delays work on the visit logic and local tests. Starting locally can require adapting the packaging once the template arrives.

I recommend **A** because work on consent, plan versions, and teach-back can be tested locally while the official submission requirement stays in force.

Header: Local build start

Options:

A) Local start (recommended)\
Start with a minimal local Docker setup using one React build and one FastAPI application. Keep the visit logic independent of the packaging, use synthetic data, and require the official template before any event deployment or submission. Estimated setup and later adaptation: 1–2 hours of engineering time or 15–30 minutes with Codex, subject to the template.

B) Wait for template\
Wait for the official template before scaffolding. This avoids maintaining two packaging layouts, but application implementation and local validation will wait until the template is available. Setup time remains unknown until the kit is inspected.

State: approved\
Actual answer: A, Local start, D2 reply “A.”\
Accepted scope: Begin with minimal local Docker packaging, one React build and one FastAPI application, synthetic data, and application logic independent of packaging. Require the official template before event deployment or submission.\
History: initial question.

### R2: Visit data storage

Finding: R2, High, high confidence, engineering review. The [PRD](<../product/PRD Voice Visit Loop for Clinics.md#architecture>) names SQLite or Postgres. The epic promises persistent visit access and recoverable container rollback without selecting a storage engine.

Plan baseline: D1 approves one application deployment. D2 allows local build with synthetic visits. No database engine was approved.

Runtime evidence: No application runtime, event template, or host storage configuration is present in the workspace. Native Docker volume persistence and SQLite's single-writer behavior are documented. [Docker volumes](https://docs.docker.com/engine/storage/volumes/) · [SQLite deployment guidance](https://www.sqlite.org/whentouse.html)

Comparison grid:

| Commitment | Baseline | A. SQLite volume | B. Postgres service |
| --- | --- | --- | --- |
| Visit database | SQLite or Postgres open | SQLite on a persistent volume | Postgres in both environments |
| App deployment | One deployment | Single application instance | Same application deployment, plus database service |
| Container replacement | Continuity expected | Test replacing the container against the persistent volume | Test replacing the application container against Postgres |
| Host check | Pending | Confirm supported persistent volume or revisit engine choice | Confirm supported Postgres service |
| Concurrent writes | Documented need | Serialized writers, use transactions | Concurrent writers, use transactions |
| Estimated setup | Unknown | 1–2 engineering hours or 15–30 minutes with Codex | 2–4 engineering hours or 30–60 minutes with Codex, excluding provisioning waits |
| Speech provider, queue updates, and media lifetime | Pending | Pending | Pending |

Question D3:

**D3 — Where should Wispr persist visit data?**

The PRD leaves SQLite and Postgres open. A patient must be able to resume after a container replacement, and two staff or patient requests can update the same visit. Both choices need transactions and a restart check. The event host’s storage capabilities are still unknown.

I recommend **A** for the single-instance synthetic build because it avoids a separate database dependency and gives us a concrete condition to verify before hosting.

Header: Visit data storage

Options:

A) SQLite volume (recommended)\
Use SQLite on a persistent volume attached to the single application instance. Verify that replacing the container preserves visit data. If the event host cannot supply a supported volume, revisit the database choice before deployment. SQLite serializes writes. Estimated setup is 1–2 engineering hours or 15–30 minutes with Codex.

B) Postgres service\
Use Postgres from the start for both local and hosted environments. Verify that replacing the application container preserves visit data and that the database service is supported by the event host. This improves concurrent-write capacity but adds service provisioning, credentials, and local setup. Estimated setup is 2–4 engineering hours or 30–60 minutes with Codex, excluding provisioning waits.

State: approved\
Actual answer: A, SQLite volume, D3 reply “A.”\
Accepted scope: Use SQLite on a persistent volume with one application instance, transactional writes, and a container-replacement check. Confirm supported persistent storage on the event host or revisit the engine choice before deployment.\
History: initial question.

### R3: Local speech behavior

Finding: R3, medium severity, high confidence, engineering review. The approved local build can start without the event kit, while the epic only specifies stubbed speech in tests and real voice in hosted verification. The behavior of a developer-opened app without credentials is unspecified.

Plan baseline: D2 permits local synthetic visits. Hosted voice acceptance still requires real recognition and playback across the approved language cases. The epic requires a shared speech adapter.

Runtime evidence: No configured event speech service or runnable Wispr application has been verified. The following options concern local behavior only.

Comparison grid:

| Commitment | Baseline | A. Explicit fixture mode | B. Tests only |
| --- | --- | --- | --- |
| Credential-free local browser | Unspecified | Explicit developer opt-in. Show “Simulated speech” and use deterministic synthetic fixture results through the speech adapter | Show speech unavailable. Keep approved typing and caption paths available |
| Automated tests | Stubbed speech | Stubbed speech | Stubbed speech |
| Hosted verification | Real speech required | Real speech required. Prevent fixture mode in the event deployment | Real speech required |
| Maintenance and estimated effort | Unknown | Maintain the local fixture switch and label. 1–2 engineering hours or 15–30 minutes with Codex | Maintain test fixtures and the visible unavailable state. About 1 engineering hour or 10–15 minutes with Codex |
| Queue updates and media behavior | Pending | Pending | Pending |

Question D4:

**D4 — Should the local browser have a simulated speech mode?**

Without provider credentials, the local build cannot verify real speech. A clearly labeled fixture mode would let someone open the browser and walk through the speech screens using scripted results, including a failed transcription and the nurse handoff.

I recommend **A** because it gives us a repeatable way to review the whole local workflow before credentials arrive. Real speech remains part of hosted acceptance.

Header: Local speech behavior

Options:

A) Explicit fixture mode (recommended)\
Allow developers to opt in to a local “Simulated speech” mode that returns deterministic synthetic results through the speech adapter. Prevent this mode in the event deployment. It adds a fixture switch and visible label to maintain. Estimated effort is 1–2 engineering hours or 15–30 minutes with Codex.

B) Tests only\
Keep speech fixtures in automated tests. In a local browser with no credentials, show that speech is unavailable and use the already approved typing and caption paths. Estimated effort is about 1 engineering hour or 10–15 minutes with Codex.

State: approved\
Actual answer: A, Explicit fixture mode, D4 reply “A.”\
Accepted scope: Opt-in simulated speech for the local browser through the shared adapter, clearly labeled and deterministic. Automated tests may continue to use fixtures. Prevent simulation in the event deployment and retain all hosted real-speech checks.\
History: initial question.

### R4: Staff queue update transport

Finding: R4, medium severity, high confidence, engineering review. [Escalation acceptance](#acceptance-criteria) sets a five-second queue target, and [queue recovery](#verification-and-rollback) defines what staff see when updates pause. The queue update transport is unspecified.

Plan baseline: A signed-in staff queue puts urgent cases first, preserves selection and focus, and shows the last known list on a connection failure. All ten synthetic urgent fixtures must meet the five-second target.

Runtime evidence: No staff API or hosted proxy exists in the workspace. Event-stream delivery and the five-second target have not been measured. [HTML Standard for server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html)

Comparison grid:

| Commitment | Baseline | A. Two-second polling | B. Server-sent events |
| --- | --- | --- | --- |
| Delivery mechanism | Unspecified | Authenticated queue snapshot every two seconds while signed in and viewing the staff workspace | Authenticated server-sent event stream signals changes and the browser fetches a fresh snapshot |
| Outage and recovery | Keep selection and last known list. Show paused warning and retry | Same behavior based on the snapshot request | Same behavior based on stream health and a fresh snapshot after reconnect |
| Verification | All ten urgent cases visible within five seconds | Measure all ten on the hosted queue | Measure all ten on the hosted queue |
| Maintenance | Unspecified | Repeated reads and a polling loop | Stream lifecycle and host proxy behavior |
| Estimated setup | Unknown | 1–2 engineering hours or 15–30 minutes with Codex | 2–4 engineering hours or 30–60 minutes with Codex |

Question D5:

**D5 — How should the staff queue receive updates?**

The queue must display an urgent visit within five seconds. Wispr can either fetch the latest queue every two seconds or keep a connection open so the server can tell it when to refresh. Both options retain the approved outage warning and require a hosted timing check.

I recommend **A** for the single-instance build because it works with ordinary HTTP requests and avoids making the queue depend on a long-lived connection.

Header: Staff queue updates

Options:

A) Two-second polling (recommended)\
Fetch an authenticated queue snapshot every two seconds while signed in and viewing the staff workspace. This simplifies recovery but sends requests during idle periods. Estimated effort is 1–2 engineering hours or 15–30 minutes with Codex.

B) Server-sent events\
Use an authenticated event stream to notify the browser of changes, then fetch a fresh snapshot. This avoids periodic snapshot reads but requires stream reconnection and a hosted proxy check. Estimated effort is 2–4 engineering hours or 30–60 minutes with Codex.

State: approved\
Actual answer: A, Two-second polling, D5 reply “A.”\
Accepted scope: Fetch an authenticated queue snapshot every two seconds while signed in and viewing the staff workspace. Retain the approved outage and recovery behavior and verify the hosted five-second target across all ten urgent cases.\
History: initial question.

### R5: Confirmed-plan audio generation

Finding: R5, medium severity, high confidence, engineering review. [Replay acceptance](#acceptance-criteria) requires current confirmed-plan audio and revocable access. The [design](clinic-visit-design.md#data-and-handoffs) refers to generated audio but leaves the trigger unspecified.

Plan baseline: Confirmed text is available to the authorized patient. Media is tied to the plan version, and current access is checked on every media request. The seven-day caregiver expiry and earlier revocation are already approved. No media generation timing was selected.

Runtime evidence: Provider capabilities, latency, and charges have not been measured. No speech worker or media storage is present.

Comparison grid:

| Commitment | Baseline | A. Generate on confirmation | B. Generate on first play |
| --- | --- | --- | --- |
| Generation trigger | Unspecified | Begin after the confirmation commits, for the confirmed patient-facing language | Begin on first playback for the confirmed patient-facing language |
| While generating or after failure | Confirmed text and retry available | Same | Same |
| Version and access | Current version, authorization on all media requests and existing expiry | Same | Same |
| Effect | Unknown | Can warm playback before use; may generate audio nobody plays | Avoids unused generation; first listener waits |
| Estimated effort | Unknown | 2–3 engineering hours or 20–40 minutes with Codex | 1–2 engineering hours or 15–30 minutes with Codex |

Question D6:

**D6 — When should Wispr generate confirmed-plan audio?**

Patients need the confirmed plan before teach-back. Wispr can start making the audio when staff confirms the plan, or wait until someone presses Play. Both options show the confirmed text while audio is unavailable and keep the existing version, expiry, and access rules.

I recommend **A** because it moves provider latency away from the first time the patient presses Play.

Header: Plan audio generation

Options:

A) Generate on confirmation (recommended)\
Start generation for the confirmed patient-facing language after the confirmation commits. Show the confirmed text immediately and keep retry available if generation fails. This can make first playback faster but may generate unused audio. Estimated effort is 2–3 engineering hours or 20–40 minutes with Codex.

B) Generate on first play\
Request audio for the confirmed patient-facing language when an authorized listener first presses Play. Show the confirmed text while they wait and keep retry available on failure. This avoids unused generation but adds work to first playback. Estimated effort is 1–2 engineering hours or 15–30 minutes with Codex.

State: approved\
Actual answer: A, Generate on confirmation, D6 reply “A.”\
Accepted scope: Begin audio generation for the confirmed patient-facing language after confirmation commits. Show confirmed text immediately and allow retry on failure. Retain the approved version, access, and expiry rules.\
History: initial question.

Approval readiness: PASS. R1 was approved in D2, R2 in D3, R3 in D4, R4 in D5, and R5 in D6. The arrangement choice was approved separately in D1. No engineering remedies are pending.

## Engineering review

### Architecture

The approved shape has one FastAPI application, separate role-based route groups, and shared visit logic that owns state transitions. The alternate shape would give patient, staff, and caregiver modules their own access and write logic behind the same deployment. That would expose visit rules to three modules and make a plan amendment or deletion easier to handle inconsistently. Keep the approved shared owner and use FastAPI routers for the role boundaries. [FastAPI router documentation](https://fastapi.tiangolo.com/tutorial/bigger-applications/)

```text
Patient view ─── Patient routes ─┐
Staff view ───── Staff routes ───┼─ Shared visit logic ─ SQLite volume
Caregiver view ─ Caregiver routes ┘          │
                           current plan + access check
                                            │
                                    Speech adapter
                         local fixtures / hosted provider
```

Apply the approved role checks before reading protected visits or serving media. The patient link authorizes one visit. Public staff references are labels. A caregiver grant authorizes only the confirmed recap for its linked plan version. Route groups pass authorized requests to shared visit logic. Provider results cross the speech adapter boundary as application data.

### Code quality and failure handling

Enforce the approved one-visit invitation, plan revision, and deletion invariants in shared visit logic. Validate the affected visit and version in the same transaction as the state change. Commit confirmation before requesting audio. When a late result arrives, check the current version and deletion state again before making it available. Keep slow provider work outside the visit write transaction. The current workspace has no authored application callers to consolidate.

| Failure | User-visible outcome | Planned proof |
| --- | --- | --- |
| Two browsers accept one invitation | Both land in the same visit | Real database integration test, including a delayed decline |
| Speech capture succeeds but transcription is unusable | Dedicated nurse handoff and staff task | Deterministic provider failure fixture |
| Speech generation fails after confirmation | Confirmed text remains visible with retry | Hosted provider verification and controlled failure test |
| Staff queue requests fail | Last known queue, timestamp, warning, and retry | Disconnect and reconnect while a visit is selected |
| A plan revision or deletion races with audio | Stale audio stays unavailable | Late result, open player, media range, and container replacement checks |

### Tests

Implement feature and verification work together. The [engineering test plan](../testing/baseline-test-plan.md) records approved integration, browser, fixture, and real-provider criteria. At least 26 correct answers out of 30 satisfy the 85% aggregate target. Critical false positives have a separate zero tolerance on those fixtures. Neither fixture result establishes clinical validity. Test locations and runner commands depend on the incoming template. There are no existing tests to retire.

### Performance

Two-second polling implies about 30 reads per minute per active staff browser at the configured cadence, before retries. Concurrent staff count, row count, payload size, and hosted latency have no baseline yet. Time the visible queue on all ten urgent cases and separately record spoken turn latency from recording stop to the next spoken prompt. Compare these observations with the existing five-second and four-second targets. Check the implemented queue query for unnecessary reads and the audio path for whole-file loading and providers that can block a request. No benchmark results are claimed.

### Implementation sequence

Start with local packaging, role access, and persistent visit state. Then build intake and the staff queue against the shared state model. Plan confirmation and teach-back follow, with take-home media using their confirmed-plan version. UI shell and local speech fixture work can be prepared independently once the application boundary is established. Integrate them after the shared contracts are stable. Keep code touching the visit model in sequence. Git worktrees are unavailable in this directory.

### Implementation tasks from engineering review

Estimated effort covers the specific remedy, assuming the underlying feature and template entry point exist. Application file paths are unknown until scaffolding.

- [ ] **E1 (P1, human ~1–2h, Codex ~15–30min)** — Packaging — Run the approved local layout with synthetic visits
  - Surfaced by R1 / D2.
  - Verify by testing the following behavior. Start one React build and one FastAPI application in local Docker. Verify the official template before event release.
- [ ] **E2 (P1, human ~1–2h, Codex ~15–30min)** — Persistence — Preserve visit data on a persistent SQLite volume
  - Surfaced by R2 / D3.
  - Verify by testing the following behavior. Replace the application container and resume the same visit. Verify invite retries, plan amendments, and deletion against real SQLite.
- [ ] **E3 (P2, human ~1–2h, Codex ~15–30min)** — Speech adapter — Add an explicit synthetic speech mode for local review
  - Surfaced by R3 / D4.
  - Verify by testing the following behavior. Exercise scripted success and no-transcript failure locally. Verify event configuration cannot enable the simulation.
- [ ] **E4 (P1, human ~1–2h, Codex ~15–30min)** — Staff queue — Fetch authorized queue snapshots every two seconds
  - Surfaced by R4 / D5.
  - Verify by testing the following behavior. Check all ten urgent cases on the hosted queue and exercise disconnect, retry, and recovery.
- [ ] **E5 (P1, human ~2–3h, Codex ~20–40min)** — Confirmed plan — Start audio after the confirmation commits
  - Surfaced by R5 / D6.
  - Verify by testing the following behavior. Verify immediate confirmed text, retry on provider failure, and rejection of late results for a deleted visit or superseded plan.

### Evidence and release dependencies

| Premise | Evidence | Status |
| --- | --- | --- |
| Workspace has design, epic, and wireframe | Files read directly | Verified |
| Approved single deployed application on persistent SQLite | D1 and D3 in this ledger | Approved plan; runtime unbuilt |
| Official template and cutoff available | Event materials are pending | Unverified |
| Event host supports a persistent volume | D3 requires a host check | Unverified |
| Speech credentials and language coverage are sufficient | D4 separates fixtures and hosted speech | Unverified |

REALITY: premise-table finding unverified=3 event kit with cutoff, persistent host storage, and speech capabilities docs/design/wispr-clinic-epic.md:7
REALITY: already-done finding Local files inspected; upstream search unavailable because the workspace has no Git repository docs/design/wispr-clinic-epic.md:7
REALITY: surface-check pass Named application routes and runner commands await the template docs/design/wispr-clinic-epic.md:19
REALITY: binding-decisions pass Product scope and accepted review decisions retained in the ledger docs/design/wispr-clinic-epic.md:138
REALITY: numbers pass Queue, voice, and scoring figures are acceptance targets; engineering effort and file counts are estimates docs/design/wispr-clinic-epic.md:27
REALITY: deferred-asks pass Local epic has no linked GitHub issue; explicit exclusions are recorded docs/design/wispr-clinic-epic.md:72
REALITY: pr-count pass No PR exists; one release wave assumed for this plan docs/design/wispr-clinic-epic.md:7
REALITY: prior-art pass Adopt documented FastAPI route groups and Docker volume storage docs/design/wispr-clinic-epic.md:19
REALITY: transaction-semantics finding Real SQLite concurrency and container replacement proof pending implementation docs/design/wispr-clinic-epic.md:21
REALITY: contract-assumptions finding Official template entry point and host volume support must be verified docs/design/wispr-clinic-epic.md:19
REALITY: units pass Queue and voice thresholds are expressed in seconds docs/design/wispr-clinic-epic.md:27
REALITY: perf-table finding Hosted latency and load baselines await a runnable application docs/design/wispr-clinic-epic.md:52
REALITY: dependency-fallback pass Local Docker and opt-in synthetic speech allow local development while event dependencies are pending docs/design/wispr-clinic-epic.md:23
REALITY: obligation-tiers pass Hosted core precedes take-home and assisted actions within the approved feature scope docs/design/wispr-clinic-epic.md:9

## Engineering Review Completion Summary

| Item | Outcome |
| --- | --- |
| Scope | Accepted as-is. Approved compact arrangement and local build start |
| Evidence checks | 14 of 14 required rows present. Three hosted premises remain unverified |
| Architecture | Storage and local speech choices resolved |
| Code quality | Shared visit state owner and transaction boundaries traced |
| Tests | Engineering test plan written; execution awaits application and hosted inputs |
| Performance | Queue transport and confirmed-audio generation resolved; timings unmeasured |
| Open decisions | None from this review |
| Outside voice | Claude Code review disabled by configuration. No outside engineering review ran |
| TODOs | No new deferred design or engineering TODOs. Hosted dependencies remain in acceptance |
| Parallelization | Two independent preparation streams after the application boundary, with ordered core integration |
| Lake score | Not applicable. The decisions chose among different mechanisms or timing |

## Historical standalone review report

| Review | Trigger | Why | Runs | Status | Findings |
| --- | --- | --- | --- | --- | --- |
| CEO Review | `/plan-ceo-review` | Scope and strategy | 0 | Not recorded | |
| Outside Review | Design and engineering outside voices | Independent opinion | 0 | Disabled | No outside review was configured |
| Eng Review | `/plan-eng-review` | Architecture and tests | 1 | Clear | Five engineering issues addressed in the engineering baseline |
| Design Review | `/plan-design-review` | UI and UX gaps | 2 | Clear | Score 8/10 → 8/10, three decisions in this re-review |
| DX Review | `/plan-devex-review` | Developer experience | 0 | Not recorded | |

**OUTSIDE COVERAGE:** Claude Code, design and engineering phases, disabled.

**VERDICT:** Design and engineering review clear for local implementation with synthetic visits. The re-review refines existing interaction states. Event release depends on verification of the official template, host storage, and real speech.

The standalone design and engineering reviews recorded no unresolved decisions. See the current [Autoplan review record](#review-record).



<!-- autoplan-accepted:ceo -->
- Before hosted implementation is committed to a template or a speech API, record the official Round 2 template and its build and run entry points, the cutoff with timezone, and which uses of Wispr Flow are expected by the organizer. Use Wispr Flow in the build as required by the user. Separately verify real in-app speech recognition and playback through a permitted provider in English, Telugu, and Hindi and the three scripted mixed-language cases. Record capability evidence and failures by case. Never infer API access or voice acceptance from installing Wispr Flow or from simulated results.
- Treat official packaging, persistent host storage verified by replacing the running container, and real hosted language coverage as separate event release checks. The participant owns the dashboard and credential checks. The implementer owns the provider and persistence probes, with outcomes recorded before a hosted release. Use the approved local synthetic build path while those checks are pending. Verify the source on the official template, live HTTPS link through December 2, public walkthrough, and idea deck against the participant dashboard before submission.
- **Release acceptance.** If every permitted provider fails recognition in intake or teach-back, speech output in a supported language, or a required mixed-language case, mark voice acceptance unmet and record the exact failed cases in the submission. If persistent host storage is unavailable, revisit the database choice before deployment. If time runs short, prioritize hosted core and confirmed replay, followed by sharing and plan questions, then returning-patient lookup and caregiver-assisted intake. The full scope remains the target.
- **Consent and access acceptance.** Pre-consent server state holds only the anonymous invitation and expiry. The browser holds the selected language. Process an affirmative consent sample in memory and discard it. Record who consented, method, prompt version, and time with the authorized visit. Test expired and declined invitations, repeated acceptance, stale decline, blocked microphone with tap consent, and lost-link recovery. Signed-in staff verify the mock identity, revoke the old link, and issue a replacement.
- **Intake and handoff acceptance.** Cover complaint, duration, severity, associated symptoms, current medicines, allergies, and conditions within eight prompts. Ask only about missing or ambiguous fields. Use reliably detected single or dominant language for the next written and spoken prompt. Keep the selected language when uncertain and allow manual override. Label provider text “Speech service transcript” unless verbatim capture is verified. Show “Patient-confirmed wording” separately and derive translated fields from that wording when available. Put danger flags first in the staff view and label the summary patient-reported. Pause immediately for potentially urgent ambiguity or a captured answer without reliable text. Play the nurse instruction when audio is available. When nothing was captured, allow retry or typing. Verify routine and negated examples separately from urgent positives.
- **Confirmation and teach-back acceptance.** Doctors and nurses with explicit confirmation permission can publish the exact reviewed plan. Record staff identity, time, and version. Store the patient's quote and reason for each teach-back gap. Keep replay available while staff review unresolved items. Require a corrected response or manual outcome with a reason before completion or sharing. Queue urgent items first, then unresolved teach-back and routine visits, ordered within each group by entry time. After aggregate failure, restore automatic assessment only after a fresh labeled set passes. After a critical false pass alone, require a fresh set with zero critical false passes before removing manual review for critical items.
- **Replay, recap, and deletion acceptance.** An unsupported clinic question can request staff review. The home equivalent points to the clinic without opening a staff task. Canceling share creates no link. Authorize every audio and range request against the active grant and confirmed version, using private, no-store responses. An open player stops when updated status arrives, and new requests fail immediately after access ends. Already-buffered audio may play before the status update. Deletion revokes access immediately, rejects stale work, removes visit data and generated audio, and retries failed cleanup. Show completion after cleanup succeeds and retain only the minimal marker until outstanding work expires.
- **UI acceptance.** Use DESIGN.md at the workspace root as implementation and QA authority. Verify the solid primary action, 64 px voice control, 48 px minimum patient targets, 16 px gutter, language markup, contrast, bundled Noto fonts and licenses, keyboard behavior, and reduced motion. The static wireframe is a layout reference. The canonical epic is docs/design/wispr-clinic-epic.md, and its local references resolve relative to that file. Files exported by review tooling retain those canonical paths.
- **Assisted visits and privacy.** Give each returning visit its own record and private access link. Restrict mock lookup to signed-in staff. Staff establish who can consent. Record who consented and who gave each intake and teach-back answer. Show “Caregiver understood” after successful caregiver teach-back. Keep captions and typing available. Intake begins after the server accepts consent. A stale decline after acceptance has no effect. Avoid persisting raw audio by default. Keep transcripts and access tokens out of routine logs.
- **Handoff and role access.** Show “Waiting for the nurse” until staff chooses to resume intake or move to consultation. The patient private link independently authorizes current confirmed-plan playback. A caregiver link authorizes only its versioned recap and media. Revoke the caregiver link in an open player and verify that authorized patient replay still works.
- **Release checkpoints.** Once the participant verifies the cutoff, set a checkpoint before it for hosted core, confirmed replay, and submission assets. Run an early official-template launch, container replacement, and real-provider probe. Exclude a separate public evaluator route unless the organizer requires access that existing invitations, staff sign-in, and the public walkthrough cannot serve.
- **Historical review references.** The existing review table records earlier standalone reviews. Current Autoplan status is in the review record. The old palette count described the wireframe. Check every applicable canonical color token in DESIGN.md, including on-primary and header accent.
- **Private recap and deletion.** Exclude intake, teach-back answers, and staff notes from every caregiver recap payload. Require the patient's private visit access and an explicit confirmation to delete. Verify that caregiver access cannot read those fields or delete the visit.
- **Release ownership.** The participant owns the go/no-go decision. Once the cutoff and host are known, reserve the final two hours for repair, packaging, and submission if available. If less time remains, expose the available buffer and triage immediately. At that checkpoint require evidence of the hosted core first, then confirmed replay and submission assets. If missed, focus on blocking core failures and required deliverables. Report unmet acceptance rather than claiming a complete release.
- **First full visit.** After staff and patient access and shared visit state work, exercise one fixture-backed visit in one supported language from invitation to replay. Include one missed teach-back item and staff resolution. Use that result to guide expansion across languages and failure cases. Retain all hosted acceptance criteria.
- **Speech evidence.** Record results for the exact hosted provider configuration, including its routing. Every required language, intake and teach-back recognition, spoken output, and mixed-language script must pass on that configuration. Mark any missing case unmet.
- **Walkthrough proof.** In one synthetic visit show the missed item, corrected answer, staff actions, and the patient reopening the private link to find the confirmed instruction. Rehearse from a fresh browser using access permitted by the organizer. If public viewing is the only permitted access, use the walkthrough to show both sides and identify which actions require role access.
- **Queue rehearsal.** Exercise one mixed synthetic queue with routine, negated, urgent, low-confidence, and teach-back cases. Record why each task appears and the staff actions used to acknowledge and resolve it. Keep the conservative urgent handoff and use the rehearsal to check workload and clarity.
<!-- /autoplan-accepted:ceo -->

<!-- autoplan-accepted:design -->
- While the patient waits for staff or nurse review, refresh authorized visit status and recheck immediately when the tab returns to the foreground. Show a last-known state and connection warning with retry on a failed check. Restore the unfinished prompt when staff resumes intake, show consultation wait when advanced, and present the confirmed plan once available. Verify with separate patient and staff browsers, including a disconnect during the handoff.
- Use the current confirmed instruction as the teach-back heading and keep it visible during assessment. Offer speaking and typing. If repeated speech is unavailable, keep the confirmed text and offer clinic staff help. When staff review is required, show the next step and keep confirmed replay available. For a revised plan, announce “Your care plan was updated,” open the latest confirmed plan, and start its teach-back. Verify partial, unavailable audio, and concurrent revision at 375 px.
- Distinguish initial staff queue loading, initial error with retry, successful empty queue, and subsequent outage with a last-known snapshot. Preserve the draft when confirmation fails. If confirmation is stale, explain that the plan changed and show the latest source and patient-facing comparison for a new explicit confirmation. Verify initial network failure and two simultaneous staff sessions.
- Explain in the caregiver preview that anyone with the link can play the recap for up to seven days unless access ends earlier. After successful sharing, show Copy and Revoke with outcome feedback and a selectable link when copy fails. After deletion starts, communicate that access has ended and cleanup is in progress. Confirm cleanup completion without restoring access or exposing any visit content. Verify share cancellation, failed copy, revoke, pending cleanup, and cleanup completion.
- Put “తెలుగు”, “हिन्दी”, and “English” on the first view with the selected state visible. Separate interface language from the detected language of the next spoken and written intake prompt. Keep manual prompt language override available in a stable location. Declined or expired invitation screens show an actionable way to obtain a fresh link from staff. Test the opening, denied microphone, and language-switch paths at 375 px, including keyboard and screen reader.
<!-- /autoplan-accepted:design -->

<!-- autoplan-accepted:dx -->
- Add a root quickstart for the builder. Document Docker prerequisites and a single local start command, the ready URL, explicit local fixture opt-in, synthetic staff bootstrap, private invitation in a separate browser, normal stop, and persistent-volume behavior. Say how to check whether the Docker engine is running. Link the approved full synthetic walkthrough, configuration and error reference, and event packaging prerequisites. Confirm the command and its outputs after scaffolding. Keep real-provider credentials out of local fixture setup and prevent fixture mode in hosted configuration. Measure a warm and cold start, with a five-minute warm target from a checkout with Docker running to opening one authorized invitation.
- Use a shared role-safe problem response for API errors with HTTP status, stable problem type, a caller-safe next action, and a correlation ID for unexpected errors. Keep identifiers, clinical content, provider payloads, and credentials out of routine diagnostics and errors. Distinguish provider timeout, unusable transcription, invalid authorization, and state conflict. Normal business outcomes retain their existing application responses. Document configuration precedence and recovery without inventing a second CLI. Test a validation denial, an unknown-outcome write followed by reconciliation, a provider timeout, a cleanup failure, and an unexpected failure with redaction and correlation.
<!-- /autoplan-accepted:dx -->

<!-- autoplan-accepted:eng -->
- In the confirmation transaction record one pending audio job for the visit, plan version, and language. Start provider work after commit. Reclaim unfinished jobs after restart, bound attempts, and deduplicate retries. Validate the current version and deletion state before publishing private audio and discard superseded artifacts. An interrupted or terminal job keeps the text readable and enables safe retry or staff support. Test process exit after commit and after staging, duplicate retry, revision, and deletion.
- Bind intake and teach-back requests and asynchronous results to a stable operation ID and the expected visit state, prompt or item, and applicable current version. Check and mutate in one SQLite transaction. Test both completion orders when a retry, correction, staff action, or plan revision overlaps a provider result. Reconcile an unknown write outcome before repeating it. Keep slow provider calls outside write transactions.
- Use opaque high-entropy credentials, separate invitation, private patient, caregiver, and staff scopes, and explicit lifetimes and revocation. Replacing a patient link invalidates access derived from the old credential. Recheck server-side permission and current visit scope for each protected operation. Protect cookie-authenticated writes against CSRF and prevent private links from reaching referrers, diagnostics, or third-party page requests. Test crossing visits and roles, replaced sessions, and direct media and range requests.
- Measure the five-second urgent queue target from end of recording or typed submit to visible arrival and record the triage commit timestamp separately. Bound transcription before taking the approved no-reliable-transcript handoff. Keep polling non-overlapping, indexed and bounded, and handle SQLite contention with bounded retry. Verify ten urgent cases with a visible hosted staff browser and rehearse concurrent synthetic visits and slow speech. Measure the separate four-second spoken-turn target from end of recording to the next spoken prompt.
- Freeze 30 labeled synthetic teach-back responses with critical incorrect, uncertain, negated, contradictory, multilingual, and timing or quantity cases. Score agreement per labeled response against the exact deployed scorer and provider configuration. Require at least 26 correct and zero critical false passes. Without configuration evidence or after aggregate failure send all items to staff. After a critical-only failure send all critical items to staff. Check 25 versus 26, both failure rules, the fresh-set recovery, and that sharing stays blocked for unresolved items.
- Verify official template volume paths for SQLite, related files, private media, and persisted jobs. Recreate the container after an abrupt stop during active work. Verify access and valid audio resume or regenerate, revocation survives, and pending cleanup completes. Define compatibility with a prior image and rehearse a forward fix for an incompatible schema on synthetic data.
- Set supported recording formats and duration and body-size limits from the target browser and provider probes. Validate provider output and document retention for the selected providers. Test denied microphone, empty and invalid capture, interrupted upload, oversized input, timeout, and late response. Offer retry or typing with no capture. Route captured input without a reliable transcript to the existing nurse handoff. Expose deletion progress only through a content-free status, and keep all visit grants revoked until and after cleanup.
<!-- /autoplan-accepted:eng -->
## Review record

### Autoplan CEO intake

- Mode is selective expansion. Preserve the complete clinic visit and approved UX, including returning-patient lookup and assisted intake. Verify the existing hosted core before widening implementation to those flows.
- A patient can say the instructions back before leaving and replay the exact confirmed version later. Without the loop, gaps become visible after the visit, where staff have fewer options to correct them. The initial proof is one synthetic visit across patient, staff, and caregiver devices. A twelve-month goal would be a measured clinic pilot with clinicians reviewing language quality and actual comprehension outcomes.
- Reuse the approved design, static wireframe, and engineering test plan. The workspace has no authored application source. Use the staff queue layout and patient prompt hierarchy as references. Avoid applying decorative motion to urgent instructions and treating a developer-only fixture as a clinical voice check.
- The conventional approach combines plain-language confirmation, teach-back, and take-home instructions. The [AHRQ teach-back guide](https://www.ahrq.gov/health-literacy/improve/precautions/tool5.html) supports asking for the patient's explanation and repeating explanations in plain language. VisitEcho connects those existing steps across roles and sessions. The application does not establish clinical performance from synthetic fixtures.
- The compact architecture has one deployment, one shared owner of visit transitions, and an adapter for speech. A hosted recording form alone leaves the confirmation and replay requirements uncovered. Separate role services introduce coordination at revision and deletion without providing a required capability. Keep one deployable unit.
- Scope scan found five adjacent ideas. A concise preflight is included as an acceptance repair. An audio replay hint and pending-status copy are already included. Skip a separate public evaluator route. Reopen only if the organizer requires a path that existing invitations, staff sign-in, and the public walkthrough cannot serve. Live clinic records are already excluded. No gstack product functionality is added.

The specification loop ran three independent reviews, scoring 6/10, 7/10, and 8/10. All four edits requested in the final pass are present in the amended text. No subsequent specification pass verified the final revision. The participant dashboard and runtime probes still own release evidence.

| Stage | Implementation decision or dependency | Estimated focused work |
| --- | --- | --- |
| Foundation | Establish the local Docker command, staff role, database volume and invitation state. In parallel the participant checks the official event inputs. | 3–5 hours conventional, 1–2 hours assisted |
| Core visit | Implement intake and handoff, then confirmation and teach-back on the shared state. | 6–10 hours conventional, 3–5 hours assisted |
| Hosted integration | Adapt the official template, test persistence and all real speech cases, then verify core and replay on separate devices. External access can add waiting time. | 4–8 hours conventional, 2–4 hours assisted before external waits |
| Remaining scope and submission | Close sharing and questions, assisted flows, final UI checks, and submission evidence in the approved priority order. | 5–9 hours conventional, 3–5 hours assisted |

These are planning estimates from an empty application workspace. They exclude organizer response time. Confirm the actual event window before promising full hosted delivery.

<!-- autoplan-accepted:ceo -->
- Before hosted implementation is committed to a template or a speech API, record the official Round 2 template and its build and run entry points, the cutoff with timezone, and which uses of Wispr Flow are expected by the organizer. Use Wispr Flow in the build as required by the user. Separately verify real in-app speech recognition and playback through a permitted provider in English, Telugu, and Hindi and the three scripted mixed-language cases. Record capability evidence and failures by case. Never infer API access or voice acceptance from installing Wispr Flow or from simulated results.
- Treat official packaging, persistent host storage verified by replacing the running container, and real hosted language coverage as separate event release checks. The participant owns the dashboard and credential checks. The implementer owns the provider and persistence probes, with outcomes recorded before a hosted release. Use the approved local synthetic build path while those checks are pending. Verify the source on the official template, live HTTPS link through December 2, public walkthrough, and idea deck against the participant dashboard before submission.
- **Release acceptance.** If every permitted provider fails recognition in intake or teach-back, speech output in a supported language, or a required mixed-language case, mark voice acceptance unmet and record the exact failed cases in the submission. If persistent host storage is unavailable, revisit the database choice before deployment. If time runs short, prioritize hosted core and confirmed replay, followed by sharing and plan questions, then returning-patient lookup and caregiver-assisted intake. The full scope remains the target.
- **Consent and access acceptance.** Pre-consent server state holds only the anonymous invitation and expiry. The browser holds the selected language. Process an affirmative consent sample in memory and discard it. Record who consented, method, prompt version, and time with the authorized visit. Test expired and declined invitations, repeated acceptance, stale decline, blocked microphone with tap consent, and lost-link recovery. Signed-in staff verify the mock identity, revoke the old link, and issue a replacement.
- **Intake and handoff acceptance.** Cover complaint, duration, severity, associated symptoms, current medicines, allergies, and conditions within eight prompts. Ask only about missing or ambiguous fields. Use reliably detected single or dominant language for the next written and spoken prompt. Keep the selected language when uncertain and allow manual override. Label provider text “Speech service transcript” unless verbatim capture is verified. Show “Patient-confirmed wording” separately and derive translated fields from that wording when available. Put danger flags first in the staff view and label the summary patient-reported. Pause immediately for potentially urgent ambiguity or a captured answer without reliable text. Play the nurse instruction when audio is available. When nothing was captured, allow retry or typing. Verify routine and negated examples separately from urgent positives.
- **Confirmation and teach-back acceptance.** Doctors and nurses with explicit confirmation permission can publish the exact reviewed plan. Record staff identity, time, and version. Store the patient's quote and reason for each teach-back gap. Keep replay available while staff review unresolved items. Require a corrected response or manual outcome with a reason before completion or sharing. Queue urgent items first, then unresolved teach-back and routine visits, ordered within each group by entry time. After aggregate failure, restore automatic assessment only after a fresh labeled set passes. After a critical false pass alone, require a fresh set with zero critical false passes before removing manual review for critical items.
- **Replay, recap, and deletion acceptance.** An unsupported clinic question can request staff review. The home equivalent points to the clinic without opening a staff task. Canceling share creates no link. Authorize every audio and range request against the active grant and confirmed version, using private, no-store responses. An open player stops when updated status arrives, and new requests fail immediately after access ends. Already-buffered audio may play before the status update. Deletion revokes access immediately, rejects stale work, removes visit data and generated audio, and retries failed cleanup. Show completion after cleanup succeeds and retain only the minimal marker until outstanding work expires.
- **UI acceptance.** Use DESIGN.md at the workspace root as implementation and QA authority. Verify the solid primary action, 64 px voice control, 48 px minimum patient targets, 16 px gutter, language markup, contrast, bundled Noto fonts and licenses, keyboard behavior, and reduced motion. The static wireframe is a layout reference. The canonical epic is docs/design/wispr-clinic-epic.md, and its local references resolve relative to that file. Files exported by review tooling retain those canonical paths.
- **Assisted visits and privacy.** Give each returning visit its own record and private access link. Restrict mock lookup to signed-in staff. Staff establish who can consent. Record who consented and who gave each intake and teach-back answer. Show “Caregiver understood” after successful caregiver teach-back. Keep captions and typing available. Intake begins after the server accepts consent. A stale decline after acceptance has no effect. Avoid persisting raw audio by default. Keep transcripts and access tokens out of routine logs.
- **Handoff and role access.** Show “Waiting for the nurse” until staff chooses to resume intake or move to consultation. The patient private link independently authorizes current confirmed-plan playback. A caregiver link authorizes only its versioned recap and media. Revoke the caregiver link in an open player and verify that authorized patient replay still works.
- **Release checkpoints.** Once the participant verifies the cutoff, set a checkpoint before it for hosted core, confirmed replay, and submission assets. Run an early official-template launch, container replacement, and real-provider probe. Exclude a separate public evaluator route unless the organizer requires access that existing invitations, staff sign-in, and the public walkthrough cannot serve.
- **Historical review references.** The existing review table records earlier standalone reviews. Current Autoplan status is in the review record. The old palette count described the wireframe. Check every applicable canonical color token in DESIGN.md, including on-primary and header accent.
- **Private recap and deletion.** Exclude intake, teach-back answers, and staff notes from every caregiver recap payload. Require the patient's private visit access and an explicit confirmation to delete. Verify that caregiver access cannot read those fields or delete the visit.
- **Release ownership.** The participant owns the go/no-go decision. Once the cutoff and host are known, reserve the final two hours for repair, packaging, and submission if available. If less time remains, expose the available buffer and triage immediately. At that checkpoint require evidence of the hosted core first, then confirmed replay and submission assets. If missed, focus on blocking core failures and required deliverables. Report unmet acceptance rather than claiming a complete release.
- **First full visit.** After staff and patient access and shared visit state work, exercise one fixture-backed visit in one supported language from invitation to replay. Include one missed teach-back item and staff resolution. Use that result to guide expansion across languages and failure cases. Retain all hosted acceptance criteria.
- **Speech evidence.** Record results for the exact hosted provider configuration, including its routing. Every required language, intake and teach-back recognition, spoken output, and mixed-language script must pass on that configuration. Mark any missing case unmet.
- **Walkthrough proof.** In one synthetic visit show the missed item, corrected answer, staff actions, and the patient reopening the private link to find the confirmed instruction. Rehearse from a fresh browser using access permitted by the organizer. If public viewing is the only permitted access, use the walkthrough to show both sides and identify which actions require role access.
- **Queue rehearsal.** Exercise one mixed synthetic queue with routine, negated, urgent, low-confidence, and teach-back cases. Record why each task appears and the staff actions used to acknowledge and resolve it. Keep the conservative urgent handoff and use the rehearsal to check workload and clarity.
<!-- /autoplan-accepted:ceo -->

<!-- autoplan-baseline-edits:ceo {"sourceSha256":"a5fcf577c46f9918d4e5bba1285aeb6c77662321f891af3f08e577b990bd5919","replacements":[{"oldText":"Use the [approved wireframe palette](clinic-visit-design.md#visual-and-motion-design) as shared CSS color variables.","newText":"Use the [canonical design system](../../DESIGN.md) colors as shared CSS variables."},{"oldText":"Verify the 15 color variables and text contrast on the affected surfaces and status tints.","newText":"Verify the canonical DESIGN.md color tokens and text contrast on the affected surfaces and status tints."},{"oldText":"## GSTACK REVIEW REPORT","newText":"## Historical standalone review report"},{"oldText":"NO UNRESOLVED DECISIONS","newText":"The standalone design and engineering reviews recorded no unresolved decisions. See the current [Autoplan review record](#review-record)."}]} -->

### Autoplan CEO review

Native Codex strategy review completed with five findings on input `f629e303e302f313116b82f73ce2c3cefaf40505988658797be026272399c9b3`. Claude Code review was disabled by configuration. Consensus is unavailable with that coverage. Four checks were accepted within existing scope: early full synthetic visit, mixed queue rehearsal, exact hosted provider matrix, and a fresh-browser walkthrough. Use a single walkthrough and a record of staff actions. A separate comparison study would require an additional test design and is outside event acceptance.

PLAN_REALITY: phase=ceo rows=14/14 missing=none unverified=3 verdict=complete

| Section | Finding or conclusion |
| --- | --- |
| Architecture | Keep a single process boundary for visit rules. Role routes, SQLite, and the speech adapter remain distinct responsibilities. The single host and external speech provider are the main availability dependencies. |
| Errors and rescue | No microphone offers typing or retry. A captured answer without trustworthy text uses nurse handoff. Queue timeout preserves data and selection with a retry action. Voice generation failure keeps confirmed text and offers retry. Deletion cleanup failure keeps grants revoked and retries. |
| Security | Check the current role and visit on each request. Test access denial between visits, denied caregiver fields and actions, and private media on range requests. Keep credentials server-side and logs free of transcripts and link secrets. Render patient wording as data. |
| Data flow | Validate consent and version at mutation time. Ignore stale decline after acceptance. Deny stale plan or teach-back writes. Check late media results after stop, revision, or deletion before publishing. Repeated queue responses preserve focus. |
| Code quality | Reuse the shared visit owner and speech adapter. No existing application callers. Keep provider-specific errors inside the adapter and user-visible outcomes at the relevant flow. |
| Tests | Use deterministic fixtures for scorer and escalation, SQLite integration for races, browser checks for role transitions, and real hosted recognition and output for provider acceptance. The mixed queue rehearsal observes workload rather than measuring clinic outcomes. |
| Performance | Queue, provider turnaround, and audio delivery remain the main paths to time. Existing targets and polling cadence are retained. Verify hosted behavior before tuning concurrency or adding infrastructure. |
| Observability | Capture synthetic case ID, stage, elapsed time, and outcome for speech, queue delivery, and cleanup. Use redacted outcome codes for failure and retry. The implementer uses these records to distinguish browser, provider, and state failures before the cutoff. |
| Deployment | Official package launch, container replacement, speech matrix, core and replay smoke checks, then submit. Roll back to a compatible prior container only after checking storage compatibility. For incompatible migrations, fix forward and rerun the smoke checks. |
| Long term | The shared visit model and adapter can support a later pilot. Synthetic results establish event behavior. A clinical pilot would require separately governed validation. Single-instance storage is easy to keep for this event and requires a separate scale decision. |
| UX | The dedicated nurse handoff takes priority. Queues and audio retain stable layouts on transient failures. DESIGN.md governs styling. Test the live implementation for responsive layout, keyboard, and reduced motion after the build. |

```text
Patient/staff/caregiver -> role authorization -> shared visit transition -> SQLite
  accepted invitation -> intake -> routine wait or nurse handoff -> confirmed plan
  confirmed plan -> teach-back -> recheck or staff resolution -> current replay
  missing capture -> retry or type | unusable capture -> nurse handoff
  confirmed version committed -> provider audio -> validate current version -> publish
  revision/revocation/deletion -> invalidate access -> deny new media/range requests
  official package -> host probe -> persistence + speech checks -> core smoke -> submission
  broken deploy -> compatible prior image or forward fix -> role and microphone smoke
```

Review artifacts are used by the builder and participant to choose the release course. The old engineering architecture diagram still matches the single application and database. Keep the report with the epic until hosted acceptance is recorded.

### Autoplan design review

Native Codex review completed on `35dfec89623daafdca15fda3ee32fca49a56edd30a61b7fce0bfb7153726b198` with five findings. Claude Code review was disabled, so consensus is unavailable. The primary plan review used the approved wireframe and DESIGN.md. There is no rendered application to score. The installed image command is available and this workspace has no configured image key for new review variants.

| Pass | Before | After | Evidence and action |
| --- | --- | --- | --- |
| Initial | 8 | | Stable visit hierarchy and language tokens. Cross-role state transitions needed more detail. |
| 1. Hierarchy | 8 | 9 | First screen shows VisitEcho, language, and the current action. Nurse handoff and teach-back put the immediate instruction first. |
| 2. States | 7 | 9 | Distinct initial queue, waiting, revision, sharing, and deletion states. |
| 3. Journey | 8 | 9 | Intake wait resumes automatically. Teach-back offers a specific next action before home replay. |
| 4. Visual specificity | 8 | 8 | One voice anchor and restrained motion. Visual validation of welcome composition and small-screen layouts awaits a rendered app. |
| 5. System alignment | 9 | 9 | Canonical colors, three-script font stack, spacing, and approved motion roles. |
| 6. Responsive and access | 8 | 9 | Preserve current layout thresholds and test keyboard, status announcements, focus, and 375 px multilingual recovery flows. |
| 7. Decisions | | | Five structural findings accepted. No new aesthetic choice or scope deferral. |

Overall plan rating 7/10 to 8/10. Main walkthrough: welcome and language -> consent -> intake -> wait or nurse handoff -> confirmed plan -> correct one instruction -> private replay. On staff, queue -> case -> side-by-side confirmation or resolution. On caregiver, recap -> playback or unavailable recovery.

Primary litmus: brand is specified in the first screen, voice is the visual anchor, headings are scannable, each section has one job, grouping is reserved for comparisons and overlays, motion supports the current action, and overlays alone use elevation. No hard rejection in plan intent. Native reviewer corroborated hierarchy and specificity and did not report each litmus item separately. Claude Code and two-voice consensus are N/A for all seven items. Run visual QA on the implemented UI.

<!-- autoplan-accepted:design -->
- While the patient waits for staff or nurse review, refresh authorized visit status and recheck immediately when the tab returns to the foreground. Show a last-known state and connection warning with retry on a failed check. Restore the unfinished prompt when staff resumes intake, show consultation wait when advanced, and present the confirmed plan once available. Verify with separate patient and staff browsers, including a disconnect during the handoff.
- Use the current confirmed instruction as the teach-back heading and keep it visible during assessment. Offer speaking and typing. If repeated speech is unavailable, keep the confirmed text and offer clinic staff help. When staff review is required, show the next step and keep confirmed replay available. For a revised plan, announce “Your care plan was updated,” open the latest confirmed plan, and start its teach-back. Verify partial, unavailable audio, and concurrent revision at 375 px.
- Distinguish initial staff queue loading, initial error with retry, successful empty queue, and subsequent outage with a last-known snapshot. Preserve the draft when confirmation fails. If confirmation is stale, explain that the plan changed and show the latest source and patient-facing comparison for a new explicit confirmation. Verify initial network failure and two simultaneous staff sessions.
- Explain in the caregiver preview that anyone with the link can play the recap for up to seven days unless access ends earlier. After successful sharing, show Copy and Revoke with outcome feedback and a selectable link when copy fails. After deletion starts, communicate that access has ended and cleanup is in progress. Confirm cleanup completion without restoring access or exposing any visit content. Verify share cancellation, failed copy, revoke, pending cleanup, and cleanup completion.
- Put “తెలుగు”, “हिन्दी”, and “English” on the first view with the selected state visible. Separate interface language from the detected language of the next spoken and written intake prompt. Keep manual prompt language override available in a stable location. Declined or expired invitation screens show an actionable way to obtain a fresh link from staff. Test the opening, denied microphone, and language-switch paths at 375 px, including keyboard and screen reader.
<!-- /autoplan-accepted:design -->

### Autoplan developer experience review

Mode: DX Polish for the maintainer of the local app and event package. This is an application workspace. Docker and Compose commands are present on this machine, and the Linux engine was unreachable. No startup command, source tree, or README exists. Time to first useful result is unmeasured. Use five minutes as the initial warm-cache target from a fresh checkout with Docker running to opening a staff-issued patient invitation. Record cold-cache separately and document the full invite-to-replay walkthrough.

**Developer perspective.** I can read what the patient and staff should see. My first practical question is which command I run in PowerShell and what success looks like. If the Docker engine is stopped, I need the check to tell me that before I start looking for configuration. My first useful result is opening the invitation from a separate browser after signing in as synthetic staff. It proves the role boundaries and shared state are reachable. After that, I can deliberately exercise a failed transcript or retry audio. If a request times out, I need to know whether the visit changed before repeating it. When the official template arrives, I need a clear way to verify the switch to hosted speech and persistent storage. Those are requirements for the future quickstart, since there is no runtime to observe yet.

| Stage | Maintainer action | Plan response |
| --- | --- | --- |
| Discover | Read the root setup and build context | Link the epic and release prerequisites |
| Install | Start the running Docker engine and build the local image | One documented command, explicit fixture opt-in |
| First result | Sign in locally and open a private invitation in another browser | Synthetic bootstrap and ready URL |
| Real use | Complete one fixture-backed visit with a corrected instruction | Walkthrough checked from a clean checkout |
| Debug | Distinguish role, provider, database, and deployment failures | Consistent error codes and safe next actions |
| Upgrade | Replace the container or apply a compatible schema update | Keep the volume, recover or fix forward, rerun smoke checks |

Compare setup choices with the [Docker Compose quickstart](https://docs.docker.com/compose/gettingstarted/) and [FastAPI full-stack template](https://fastapi.tiangolo.com/project-generation/). Both illustrate documented Compose setup. They use different first-result boundaries and provide no comparable observed timings. The target is an estimate for this project.

| Dimension | Initial | Amended |
| --- | --- | --- |
| Getting started | 4 | 8 |
| API and tooling | 5 | 8 |
| Errors | 3 | 8 |
| Documentation | 4 | 8 |
| Upgrade and rollback | 7 | 8 |
| Environment | 5 | 8 |
| Support and ecosystem | 7 | 7 |
| Measurement | 5 | 8 |

Overall plan score by lowest applicable dimension: 3/10 to 7/10. Native Codex independently raised two remedy bundles on `a776db4c96ac4c51fbad78f71a085860e9d3105e5952a4ef74e9d9fb3b8decb7`. Its findings cover setup, guessable configuration, errors, and documentation. Upgrade and environmental timing depend on implementation. Claude Code review was disabled. All six dual-voice comparisons are N/A. This repo needs a maintainer handoff and organizer support route. It has no standalone CLI, public SDK, or developer community to design.

- [ ] Verify a single documented start command on Windows PowerShell using an empty checkout and running Docker.
- [ ] Record warm and cold time to authorized invitation, separately from the full first-visit walkthrough.
- [ ] Verify consistent problem responses, safe retry guidance, correlation, and redaction through role routes.
- [ ] Exercise configured fixture opt-in, fixture rejection in hosted mode, and startup or readiness failure on invalid settings.
- [ ] Verify container replacement and rollback instructions against the synthetic volume.

<!-- autoplan-accepted:dx -->
- Add a root quickstart for the builder. Document Docker prerequisites and a single local start command, the ready URL, explicit local fixture opt-in, synthetic staff bootstrap, private invitation in a separate browser, normal stop, and persistent-volume behavior. Say how to check whether the Docker engine is running. Link the approved full synthetic walkthrough, configuration and error reference, and event packaging prerequisites. Confirm the command and its outputs after scaffolding. Keep real-provider credentials out of local fixture setup and prevent fixture mode in hosted configuration. Measure a warm and cold start, with a five-minute warm target from a checkout with Docker running to opening one authorized invitation.
- Use a shared role-safe problem response for API errors with HTTP status, stable problem type, a caller-safe next action, and a correlation ID for unexpected errors. Keep identifiers, clinical content, provider payloads, and credentials out of routine diagnostics and errors. Distinguish provider timeout, unusable transcription, invalid authorization, and state conflict. Normal business outcomes retain their existing application responses. Document configuration precedence and recovery without inventing a second CLI. Test a validation denial, an unknown-outcome write followed by reconciliation, a provider timeout, a cleanup failure, and an unexpected failure with redaction and correlation.
<!-- /autoplan-accepted:dx -->

### Autoplan engineering review

Native Codex review matched `2d2f20d91c230e683ae334e7c2a306cfe32ccc3345bfaaa88a2f9a91c6520565` and raised seven findings. Claude Code review was disabled. Architecture, test coverage, performance, access, error paths, and deployment have no two-voice consensus. The workspace has no app code or Git history. Reuse the approved design, wireframe, test plan, and pending event template. The initial source file count is an estimate. Keep one deployment, one visit state owner, one adapter, and the local fixture path. Diagnosis, live clinic systems, public evaluator endpoints, and separate queue services stay outside scope.

```text
React patient ----- patient grant ------+
React staff ------- staff session -----+---- FastAPI role routes -> shared visit logic -> SQLite volume
React caregiver --- recap grant -------+                                  |
                                                         validated data + transactional jobs
                                                                           |
                                                       speech adapter / private media and cleanup
```

| Test flow | Proof | Failure defused |
| --- | --- | --- |
| Invitation -> consent -> intake | Browser flow and SQLite two-client integration | Double visit, late decline, access before consent |
| Stop -> adapter -> prompt or urgent handoff | Controlled adapter, stale result schedules, target browser recording, live voice matrix | Wrong prompt, silent lost answer, missed alert |
| Staff queue -> case -> patient transition | Two browsers, network interruption and hosted timing | False empty queue, stale focus, patient awaiting a completed action |
| Confirm -> persisted job -> current media | SQLite and container failure injection | Forever preparing, wrong version, duplicate or orphan audio |
| Current plan -> speak/type -> scorer -> staff resolution | Frozen labeled fixture and real browser flow | Stale score, critical false pass, early completion or sharing |
| Replay -> share -> revoke -> delete | Role API, media/range, restart and cleanup integration | Cross-visit access, stale authorization, restored data |
| Startup -> ready -> official release -> rollback | Windows quickstart, host smoke and volume replacement | Configuration ambiguity, lost data, incompatible rollback |

The [Autoplan engineering test plan](../testing/engineering-test-plan.md) adds controlled schedules, measurement origins, and assertion boundaries to the earlier suite. Build the core state and route contract first. Fixture playback setup and static UI layout can follow independently, with all state-transition changes sequenced. File paths and test commands depend on the template. No test execution is claimed.

| Failure | Recovery | Planned proof |
| --- | --- | --- |
| Provider timeout or unusable result | Keep the patient-safe outcome and record redacted diagnostics | Real capture plus controlled timeout, malformed and late responses |
| Process exits around job creation | Reclaim unfinished work and bound retries | Abrupt replacement around commit and media staging |
| Retried or stale mutation | Reconcile safely or reject against current state | Both completion orders in SQLite and two browsers |
| Expired or revoked access | Deny the request and offer the role-appropriate recovery | Direct authorization and media-range coverage |
| Cleanup interrupted | Preserve revocation and resume cleanup | Restart during deletion, verify no stale media or content |
| Database busy or queue slow | Bound retry, preserve state and retry control, record timing | Concurrent synthetic load and visible hosted queue timing |
| Invalid hosting or migration | Stop release, run compatible rollback or fix forward | Container replacement and restore rehearsal |

No silent unowned failure remains in the proposed paths after these amendments. Performance baselines and runtime proofs remain pending. Use the existing two-second staff cadence and small queue projection, compare a visible baseline with concurrent synthetic visits, and record audio payload bounds and provider turnaround across supported languages. Avoid extra state stores and general-purpose workers. No new backlog item is required because the findings refine existing scope.

<!-- autoplan-accepted:eng -->
- In the confirmation transaction record one pending audio job for the visit, plan version, and language. Start provider work after commit. Reclaim unfinished jobs after restart, bound attempts, and deduplicate retries. Validate the current version and deletion state before publishing private audio and discard superseded artifacts. An interrupted or terminal job keeps the text readable and enables safe retry or staff support. Test process exit after commit and after staging, duplicate retry, revision, and deletion.
- Bind intake and teach-back requests and asynchronous results to a stable operation ID and the expected visit state, prompt or item, and applicable current version. Check and mutate in one SQLite transaction. Test both completion orders when a retry, correction, staff action, or plan revision overlaps a provider result. Reconcile an unknown write outcome before repeating it. Keep slow provider calls outside write transactions.
- Use opaque high-entropy credentials, separate invitation, private patient, caregiver, and staff scopes, and explicit lifetimes and revocation. Replacing a patient link invalidates access derived from the old credential. Recheck server-side permission and current visit scope for each protected operation. Protect cookie-authenticated writes against CSRF and prevent private links from reaching referrers, diagnostics, or third-party page requests. Test crossing visits and roles, replaced sessions, and direct media and range requests.
- Measure the five-second urgent queue target from end of recording or typed submit to visible arrival and record the triage commit timestamp separately. Bound transcription before taking the approved no-reliable-transcript handoff. Keep polling non-overlapping, indexed and bounded, and handle SQLite contention with bounded retry. Verify ten urgent cases with a visible hosted staff browser and rehearse concurrent synthetic visits and slow speech. Measure the separate four-second spoken-turn target from end of recording to the next spoken prompt.
- Freeze 30 labeled synthetic teach-back responses with critical incorrect, uncertain, negated, contradictory, multilingual, and timing or quantity cases. Score agreement per labeled response against the exact deployed scorer and provider configuration. Require at least 26 correct and zero critical false passes. Without configuration evidence or after aggregate failure send all items to staff. After a critical-only failure send all critical items to staff. Check 25 versus 26, both failure rules, the fresh-set recovery, and that sharing stays blocked for unresolved items.
- Verify official template volume paths for SQLite, related files, private media, and persisted jobs. Recreate the container after an abrupt stop during active work. Verify access and valid audio resume or regenerate, revocation survives, and pending cleanup completes. Define compatibility with a prior image and rehearse a forward fix for an incompatible schema on synthetic data.
- Set supported recording formats and duration and body-size limits from the target browser and provider probes. Validate provider output and document retention for the selected providers. Test denied microphone, empty and invalid capture, interrupted upload, oversized input, timeout, and late response. Offer retry or typing with no capture. Route captured input without a reliable transcript to the existing nurse handoff. Expose deletion progress only through a content-free status, and keep all visit grants revoked until and after cleanup.
<!-- /autoplan-accepted:eng -->

PLAN_REALITY: phase=eng rows=14/14 missing=none unverified=3 verdict=complete

<!-- AUTONOMOUS DECISION LOG -->
### Autoplan decision audit trail

| ID | Phase | Decision | Classification | Principle | Reason | Alternative |
| --- | --- | --- | --- | --- | --- | --- |
| C1 | Strategy | Verify organizer obligations and in-app speech separately | Auto | Completeness | Building with Wispr Flow and proving the actual hosted provider are separate requirements | Infer hosted speech from desktop dictation |
| C2 | Strategy | Assign independent release evidence and a cutoff-relative buffer | Auto | Completeness | The kit, storage, voice results, and submission artifacts fail independently | Assume a successful local walkthrough covers the release |
| C3 | Strategy | Carry approved consent, role access, intake, teach-back, privacy, and tokens into the epic | Auto | Existing decisions | The reviewer found approved behavior that was missing or ambiguous in the implementation plan | Make the builder infer these contracts |
| C4 | Strategy | Exercise one full fixture-backed visit early | Auto | Completeness | Finds integration gaps ahead of broad UI and language work | Validate individual screens until final integration |
| C5 | Strategy | Rehearse a mixed queue and walk the release from a fresh browser | Auto | Completeness | Shows staff actions, resolution, and replay across devices | Create a separate evaluator route or comparison study |
| D13 | Design | Connect staff status changes to patient waiting screens | Auto | Simplicity | Reuse visit status within the approved workflow | Leave the patient waiting for a manual reload |
| D14 | Design | Specify the teach-back repair and revision paths | Auto | Completeness | Preserves a clear action during provider failure and plan change | Display only a score or error |
| D15 | Design | Distinguish initial queue failure and preserve stale confirmation work | Auto | Completeness | An empty queue and a network failure require different actions | Treat all absent data as empty |
| D16 | Design | Specify sharing, clipboard, revocation, and deletion feedback | Auto | Completeness | The patient can tell whether access ended and cleanup succeeded | Infer completion from closing the dialog |
| D17 | Design | Make language and expired-invitation recovery explicit | Auto | Existing design | Settles interaction hierarchy without introducing a new surface | Hide three-language recovery behind settings |
| DX1 | Developer experience | Define a local quickstart and timing check | Auto | Simplicity | One existing Docker entry path can support the fixture visit | Introduce a standalone CLI |
| DX2 | Developer experience | Use one role-safe API problem contract | Auto | Completeness | Developers can reconcile ambiguous writes without duplicating them | Independent errors in each router |
| E6 | Engineering | Persist and recover audio jobs transactionally | Auto | Completeness | Prevent a committed plan from losing all scheduled audio work | Depend on process memory after confirmation |
| E7 | Engineering | Bind speech writes to current state and operation IDs | Auto | Completeness | Protects patient corrections and newer plan versions | Let the last provider response win |
| E8 | Engineering | Define credential scopes, replacement, and revocation | Auto | Completeness | Prevents a valid link from authorizing unrelated actions or old sessions | Share one token across roles |
| E9 | Engineering | Measure queue delay from submission through the visible update | Auto | Completeness | Captures both provider delay and polling | Time the poll only |
| E10 | Engineering | Bind scorer results to the deployed configuration | Auto | Completeness | Enforces the aggregate and critical-item gates when configuration changes | Treat any passing evaluator run as current |
| E11 | Engineering | Test abrupt container replacement | Auto | Completeness | Reveals lost jobs, media, and cleanup that a clean shutdown can miss | Test only graceful restart |
| E12 | Engineering | Validate browser input and provider boundaries | Auto | Completeness | Distinguishes empty capture from unreliable transcription and rejects stale results | Return one generic error for every condition |

### Autoplan approval status

Strategy, design, developer experience, and engineering reviewed. Local synthetic development has a viable path. The official template and cutoff, persistent event storage, and hosted language checks are still release dependencies. The user authorized implementation after review. There were no approved scope deferrals, so there is no new project backlog file.
