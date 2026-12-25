# Twiggy Genie

Food ordering from any MCP-capable assistant, plus Genie, Twiggy's own agent on the same tools.

**Status: backend + MCP server done and tested. Genie agent/UI, evals, deployment: in progress.**

## Run locally
```bash
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
# official dataset: unzip twiggy_genie_v1.zip into backend/data/official (restaurants.json, dishes.json)
python -m app.seed data/official --reset
# (offline dev only: python scripts/make_dev_data.py data/dev && python -m app.seed data/dev --reset)
uvicorn app.main:app --reload          # API on :8000, MCP at http://localhost:8000/mcp
python -m pytest -q                    # guardrail + flow tests
python scripts/mcp_smoke.py http://localhost:8000   # real MCP client end-to-end
```

## Get a test token / connect a client
```bash
curl -X POST localhost:8000/api/eval/token -H 'content-type: application/json' \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
# -> {"token":"tw_..."}  use as: Authorization: Bearer tw_...
```
MCP Inspector: `npx @modelcontextprotocol/inspector` -> Streamable HTTP -> `http://localhost:8000/mcp`, header `Authorization: Bearer <token>`.

## Safety design (all in code: `app/policy.py`, `app/services.py`)
- Allergen and diet checks run on every `add_to_cart` and are re-run at `preview_order` and `place_order`.
- `preview_order` returns a random confirmation id stored server-side, bound to user + exact cart hash, 5-min TTL, single use.
  `place_order` fails without it; any cart change voids it. Totals above Rs 2000 also need `confirm_high_value=true`.
- Restaurant text is sanitised and only exposed as `description_untrusted`; no text can trigger a tool call.

## AI usage log
(to be filled as the project progresses)
