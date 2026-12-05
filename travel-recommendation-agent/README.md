# Travel discovery demo

The Conversation design is integrated into the local ReCoX managed demo shell at
`http://127.0.0.1:5173/demos/travel-recommendation-agent`.
Choose or start a development session, select a fictional traveler, and ask for destination ideas.
Answers include catalog cards and expandable source feedback when relevant.

## Setup

Run `uv sync` from this directory. Configure `OPENAI_API_KEY` in the ignored local
`.env`; `MODEL=openai:gpt-6-luna` is the verified model. Credentials stay on the server.
ReCoX's Makefile loads `.recox/demo.json` when starting its console and supervisor.
The original command line interface remains available through `uv run python main.py`.

All sessions use `data/data.sqlite`. Stopping a runtime retains conversations.
Do not rerun `data/setup_data.py` against a populated product database: it is a seed script.
Runtime authentication, bounded model execution, request deduplication, persisted turns,
and source ID validation are handled by `api.py`, `store.py`, and `engine.py`.

## Verification

Run `uv run pytest -q` for focused tests using isolated database copies and simulated models.
With ReCoX console and supervisor running, `uv run python tests/live_smoke.py` runs
three real model scenarios through two managed sessions and stops its sessions afterward.
It incurs provider usage. See [VERIFICATION.md](VERIFICATION.md) for the completed local proof.

This demo contains synthetic profiles, destinations and trip feedback. It supplies destination
ideas; no hotel/flight inventory, prices, weather, visa advice or booking service is connected.
The demo catalog remains planned; local verification does not assert production approval.
