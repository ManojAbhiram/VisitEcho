# VisitEcho Autoplan engineering test plan

Generated 30 November 2026. Local-only workspace. Use these cases with the [standalone engineering test plan](baseline-test-plan.md). The official template will determine route paths and runner commands.

## Affected pages and routes

- Staff sign-in, invitation, queue, plan confirmation, and resolution.
- Patient consent, intake, handoff, confirmation wait, teach-back, replay, share, and deletion.
- Caregiver recap, media and range requests, and the provider and cleanup jobs.
- Container startup, readiness, schema handling, and persistent storage.

## Key interactions to verify

- Run one local fixture-backed visit across separate staff and patient sessions, resolve one missed item, and reopen the same confirmed instructions from the private link. Use the quickstart on Windows with cold and warm Docker caches.
- Verify language selection, text and spoken prompts, loading and error recovery, stale plan announcements, queue focus, and caregiver share status. Check patient screens at 375 px, staff at the approved breakpoints, and both keyboard and reduced-motion paths.
- Run the exact hosted configuration against English, Telugu, and Hindi for intake and teach-back recognition and spoken output. Run all three scripted mixed-language turns and record the next-prompt language. Missing required cases leave voice acceptance unmet.
- Measure all ten urgent synthetic fixtures on a visible hosted staff tab. Record end of recording or typed submission, triage commit, and visible queue arrival. Measure the separate four-second spoken-turn target to the start of the next spoken prompt. Run an additional rehearsal with simultaneous synthetic visits, writes, and an intentionally slow provider.

## Edge cases

- Retry a speech submission after losing its response. Pause the original provider request while the patient corrects the text, staff handles an urgent task, or a clinician revises the confirmed plan. Release the old result in each order.
  - Value: protects=one current prompt, handoff or teach-back mutation; fails_when=duplicate task, overwritten correction, or stale assessment; why_new=overlapping speech and role actions; seam=real SQLite and controlled provider; no_claim=provider timing.
- Load a fresh queue during a disconnect, then reconnect. Separately disconnect after a successful snapshot during a nurse handoff. Change staff state on another browser.
  - Value: protects=distinct queue errors, preserved snapshot and handoff recovery; fails_when=empty queue is shown for an error or patient waits after reconnection; why_new=cross-role refresh; seam=two browser sessions; no_claim=host capacity.
- Attempt direct protected operations across visits and roles, use a replaced private link and its existing session, revoke a caregiver link, and request audio ranges under each role.
  - Value: protects=role and version confinement; fails_when=stale grant, wrong role, or caregiver recap fields leak, or independent patient replay breaks; why_new=multiple credential types; seam=actual authorization and media routes; no_claim=removal of buffered bytes.
- Exercise zero-byte capture, interrupted upload, unsupported browser recording format, oversized input, provider timeout, and late or malformed provider results.
  - Value: protects=the correct retry, typing, or urgent handoff; fails_when=unusable captured audio silently advances or empty capture creates unsupported urgency; why_new=speech adapter; seam=target browsers and controlled provider; no_claim=language capabilities of event provider.
- Exercise lost responses during a committed write, a validation denial, denied media or delete request, terminal cleanup failure, and an unexpected error containing synthetic secret values.
  - Value: protects=one write, revoked access, safe recovery and diagnostic redaction; fails_when=duplicate work, restored access, leaked data, or missing correlation; why_new=shared error contract and retained jobs; seam=FastAPI and SQLite with controlled failures; no_claim=third-party retention.

## Critical paths

- Stop the process after the confirmation transaction and before a worker claims audio. Repeat after private audio is staged and before it is attached. Replace the container against the durable volume and complete or retry the job. Repeat for revision and deletion.
  - Value: protects=committed plan persistence and current-version media; fails_when=stuck preparation, orphaned published media, stale playback or duplicated jobs; why_new=commit and provider work cross process boundaries; seam=actual container and volume; no_claim=multiple service instances.
- Test a frozen 30-response labeled teach-back set with partial, uncertain, negative, contradictory, critical incorrect, and multilingual cases. Exercise 25 and 26 correct outcomes, one critical false pass with otherwise passing agreement, and a deployed configuration without results.
  - Value: protects=85% threshold, zero critical false passes, and correct staff-review gating; fails_when=automatic completion escapes either failed gate or sharing opens with a remaining gap; why_new=configuration-bound scoring; seam=labeled synthetic fixtures; no_claim=clinical validation.
- Verify container replacement after abrupt stop during a persisted job or deletion. The authorized visit resumes, valid audio plays or regenerates, revoked grants remain revoked, and interrupted cleanup resumes. Dry-run compatible image restore and incompatible schema fix-forward using synthetic data.
  - Value: protects=hosted continuity and rollback integrity; fails_when=access or cleanup rolls back to stale state; why_new=single-instance persistent deployment; seam=official package and mounted volume; no_claim=high availability.

## Tests to retire

None. The application test suite has yet to be built.

## Pending evidence

Official template, hosting volume and exact release cutoff, real provider access, in-browser format verification, and measured timing. Keep the local fixture path available while event inputs are pending.
