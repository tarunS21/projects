# Travel discovery demo

Use the shared agent-development skill directly from
`/Users/sparshagarwal/Desktop/work/recohut/recohutlabs/recox-demo-template/.codex/skills/agent-development/SKILL.md`.
Do not copy shared skills into this product. Follow [DESIGN.md](DESIGN.md) for UI work.
All runtimes use the same product-owned `data/data.sqlite`; profile and trip data is synthetic.
The model reads catalog data only. Server-owned conversation persistence may write chat/run tables.
Run focused tests with `uv run pytest tests/test_travel.py`. Live tests require real provider evidence.
