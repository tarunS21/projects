# Travel discovery design

Selected: Conversation, 2026-10-01. Owner: Recohut demo operator.
Scope: `/demos/travel-recommendation-agent` in ReCoX console-web.
Authority: approved in-chat Conversation design, then ReCoX `docs/recox-product-ui-rules.md`, shared UI primitives and semantic CSS tokens.

Chat is the primary path: selected fictional profile and interest chips, user question, concise assistant answer, then up to three destination cards. Cards show catalog location/pace, a reason and a native expandable peer-evidence disclosure. No booking, price, availability, invented recommendation score or simulated success.
Use shared Button, SelectField, SkeletonRows and ErrorPanel for behavior, with demo-local presentation. The operator's Image 1 is the authoritative dark Conversation reference: #18231f canvas, #223029 cards/composer, #405048 borders, #2d3f33 tags/user bubble, #a4cfad accents, #e4eee8 text and #b3c5b8 secondary text. This supersedes the mistaken light-palette implementation. The palette stays fixed independently of ReCoX light/dark.

Preserve the reference's full-width bordered stage/header, broad centered content, large heading, uppercase traveler line, rounded interest chips, right-aligned user bubble, borderless assistant answer, spacious destination cards and large composer. Match nature/mountain icons to actual catalog highlights. Reference copy is illustrative: actual model answers and validated destination cards remain authoritative. Traveler selection and New trip remain in collapsed Trip settings; Saved trips remains available below the main flow. No fake completed state is shown on an empty conversation.

Cards use two columns on desktop and stack below 650px. The content uses 84 percent of the stage, capped at 1440px; mobile uses 20px padding and must not overflow at 320px. Shared controls remain keyboard accessible. Demo colors, typography and geometry are defined locally in demoThemes.css rather than console-wide tokens.

States: initial directory loading shows skeleton; empty directory names missing profiles; directory/network error has Retry. Empty conversation invites a travel preference. Submission disables Send and shortcuts. Accepted running turns display a factual waiting label and poll server state, including after reload. Completed turns render only server-validated cards and evidence. Failed turns retain the user question and a Retry action which deliberately submits a new request ID. Uncertain transport acceptance preserves the original request ID and offers reconciliation with that same ID. Switching runtime/profile aborts pending reads and cannot render stale responses.

Saved conversations are shared product records, not browser-cache transcripts. The browser stores only the selected conversation ID. A conversation is permanently bound to its profile; changing profile starts a new trip. New trip creates a fresh conversation, without erasing previous evidence. In-flight runtime interruption becomes a terminal failure, not automatic resumption of a model call. No private reasoning, provider history, credentials or raw tool payloads are displayed. No human approval/booking/cancellation workflow is claimed.

Verification: backend source-reference/failure/idempotency tests, two-runtime shared-record readback, live first answer + follow-up + budget/unsupported request, browser reload, keyboard disclosure, light/dark and 390px layout. Demo color tokens are owned by `console-web/src/features/demos/demoThemes.css`; feature source is `TravelRecommendationWorkspace.tsx`.
