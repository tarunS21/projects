# Local rollout verification — 1 October 2026

The selected Conversation UI is wired to the authenticated API and real model in ReCoX.

- Eight focused backend tests passed: cross-runtime persistence, reload/history, duplicate
  request handling, authorization/input rejection, invalid source references, provider failure,
  timeouts, concurrent turns, interrupted execution, and peer tool behavior.
- Frontend lifecycle checks passed: StrictMode loading, session inventory refresh without
  resetting conversation, submission, saved answer reload, and failure/reconciliation states.
- Existing demo registration checks, scoped Biome checks and the TypeScript/Vite build passed.
  The build emitted existing KaTeX font and plugin timing warnings.
- Three controlled real `gpt-6-luna` scenarios passed: current preferences override saved
  interests; a follow-up through another session retains context; an unsupported booking and
  quote request returns a limitation without invented recommendations.
- Live Chrome verification covered answer cards, exact peer feedback, keyboard disclosure,
  reload, desktop and 390/320-pixel mobile layouts, dark mode, offline failure and recovery.
  The final browser console error query returned no errors.
- Verification runtimes were stopped and cleanup confirmed. Completed conversations remained
  readable from the shared product database after stopping.

`evaluation/verification.json` records live scenario outputs, turn IDs and their effective
implementation fingerprints. `evaluation/conversation-desktop.jpg` shows the actual live UI.
Unit and frontend checks use simulated providers; the three API scenarios and browser answers
used the real model. Provider token counts were zero in the returned usage metadata, so no
token-cost measurement is claimed. This is local demo proof, not production certification.

## Corrected dark Conversation reference

The first palette-only pass selected the wrong light variant and did not preserve
reference layout. The operator's Image 1 now owns the visual contract.
The actual browser measured #18231f canvas, #223029 cards, #e4eee8 text and
#a4cfad headings/actions. The layout now preserves the full-width header,
wide content, large heading, nature/mountain icons, cards, spacing and composer.
It remains independent of ReCoX light/dark. A fresh live-model request produced
Coorg and Munnar cards with source-backed peer feedback. This is live content;
the design's illustrative Coorg/Pokhara answer is not hard-coded.
The 320px layout had no overflow and traveler selection still opened correctly.
Frontend lifecycle checks, scoped Biome and TypeScript passed. Browser error logs
were empty. Screenshot: `evaluation/conversation-reference-corrected.jpg`.
