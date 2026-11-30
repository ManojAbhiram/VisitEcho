# VisitEcho architecture

```text
React patient, staff, and caregiver pages
                   |
              FastAPI routes
                   |
       Visit rules and access checks
             /             \
      SQLite store     Speech adapter
             |
   Versioned audio and durable jobs
```

The web app uses one shared API client. Staff and patient state updates use bounded foreground polling. GSAP scopes short prompt and recording effects to the active screen. The dialog uses native focus containment with a reduced-motion-aware transition.

FastAPI checks the scope of staff sessions and patient and caregiver grants. The core module owns visit transitions, urgency, plan versioning, and assessment. The database module serializes visit mutations. Provider requests run outside SQLite write transactions. A confirmed plan and its pending audio job commit together. The audio job can resume after restart and can publish only for a current visit and version.

Speech is configured on the server. The local fixture adapter generates scripted transcripts. The real adapter uses a configured provider and keeps credentials server-side. Confirmed text remains readable during audio generation or failure.

Caregiver access is bound to a single confirmed plan version. Revocation, plan supersession, and visit deletion deny subsequent media requests. The caregiver view contains the confirmed instructions and playback only.

[Design system](../DESIGN.md) · [Engineering test plan](testing/engineering-test-plan.md)
