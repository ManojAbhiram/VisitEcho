---
# gstack: design-md-format=spec
name: VisitEcho
description: A voice-first clinic interface with a quiet layout and clear handoffs.
colors:
  canvas: "#F6F8FA"
  surface: "#FFFFFF"
  surface-subtle: "#F1F4F7"
  divider: "#DDE3EA"
  text: "#0F1B2D"
  text-muted: "#5B6B7F"
  primary: "#0E7490"
  primary-deep: "#155E75"
  on-primary: "{colors.surface}"
  selected: "#ECFEFF"
  header-accent: "#A5F3FC"
  urgent: "#B42318"
  urgent-tint: "#FDE8E6"
  review: "#795000"
  review-tint: "#FDF1D8"
  resolved: "#127A4A"
  resolved-tint: "#E3F5EC"
typography:
  display: { fontFamily: "Noto Sans", fontSize: "clamp(1.75rem, 4vw, 2.5rem)", fontWeight: 700, lineHeight: 1.15, letterSpacing: "-0.025em" }
  prompt: { fontFamily: "Noto Sans", fontSize: "clamp(1.5rem, 3vw, 2rem)", fontWeight: 700, lineHeight: 1.3 }
  body: { fontFamily: "Noto Sans", fontSize: "1rem", fontWeight: 400, lineHeight: 1.5 }
  label: { fontFamily: "Noto Sans", fontSize: "0.875rem", fontWeight: 600, lineHeight: 1.4 }
  telugu: { fontFamily: "Noto Sans Telugu" }
  hindi: { fontFamily: "Noto Sans Devanagari" }
rounded: { sm: "4px", md: "8px", lg: "12px", full: "999px" }
spacing: { xs: "4px", sm: "8px", md: "16px", lg: "24px", xl: "32px", 2xl: "48px" }
components:
  button-primary: { backgroundColor: "{colors.primary}", textColor: "{colors.on-primary}", rounded: "{rounded.md}", minHeight: "48px" }
  button-primary-hover: { backgroundColor: "{colors.primary-deep}" }
  button-secondary: { backgroundColor: "{colors.surface}", textColor: "{colors.text}", borderColor: "{colors.divider}", rounded: "{rounded.md}", minHeight: "48px" }
  button-voice: { minHeight: "64px" }
  field: { borderColor: "{colors.text-muted}", rounded: "{rounded.md}", minHeight: "48px" }
  status-pill: { rounded: "{rounded.full}", fontFamily: "{typography.label.fontFamily}", fontSize: "{typography.label.fontSize}", fontWeight: "{typography.label.fontWeight}", lineHeight: "{typography.label.lineHeight}" }
  surface-panel: { backgroundColor: "{colors.surface}", borderColor: "{colors.divider}", rounded: "{rounded.lg}" }
---

# VisitEcho

**Say it. Say it back. Hear it again.**

## Overview

**Design goal:** A patient can speak in their language, check what VisitEcho heard, and hear the confirmed plan again at home.

Patient intake, staff review, and caregiver replay are task-oriented app surfaces. The patient sees one prompt and one primary action. Staff can compare the confirmed plan and the patient's words. Caregivers open a focused playback view. Wispr Flow is required for the hackathon workflow. Confirm event-kit access before presenting the hosted transcription path as a Wispr Flow integration.

## Colors

Use the light palette for clinic screens under daytime and overhead lighting. Cyan identifies actions and selection. Red, amber, and green pair with written statuses. Keep primary controls solid. The dark preview is a specimen.

## Typography

Use the matching Noto family for English, Telugu, and Hindi. Mark language changes in the markup and use tabular numerals for visit references. Load the verified Google Fonts families with `font-display: swap` in previews. Bundle the approved font assets and their OFL notices with the hosted app. Verify mixed-script wrapping at 375 px.

## Layout, elevation, and shape

Use one column on patient phones with a 16 px outer gutter. Center the main content in a shell up to 1280 px. Show queue and visit detail together at 1024 px and above. Below that, open full-width detail and restore selection, scroll, and focus when staff return to the queue. Use dividers to separate queue rows and transcript comparisons. Reserve soft, offset elevation for overlays. Keep full rounding for compact status pills.

## Components and states

- Voice capture has a large, stable control and a visible typing fallback. Show recording as text. After Stop, keep the question visible and show “Checking your answer…”.
- Keep the confirmed plan readable during audio preparation. The control says “Preparing audio…” until “Play my plan” becomes available in the same position. Offer retry on error.
- Routine queue refreshes preserve focus and selection. Announce urgent updates. On connection loss, keep the last known queue, show its update time, and offer retry.
- Show “Simulated speech” in the header throughout local patient and staff views that use it.
- Give fields visible labels and controls visible focus. Keep body text and functional labels at 4.5:1 contrast or better. Use the approved touch-target minimum for both primary and secondary patient actions.

## Motion

Use scoped GSAP for short prompt transitions and recording feedback. Prompt entrances run about 180 ms with ease-out. The microphone pulses only while recording. Aceternity Spotlight accents the welcome header, and Animated Modal previews what the caregiver will receive. Keep content, focus movement, labels, and urgent updates independent of motion. Reduced motion uses the same states and actions without animated effects.

## Decisions log

| Date | Decision | Rationale |
| --- | --- | --- |
| 2026-11-30 | Light palette, Noto families, stable voice controls, and a split staff workspace | Make voice the obvious first action and give staff enough context to resolve a missed instruction. |
