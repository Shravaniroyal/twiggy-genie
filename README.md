# Twiggy Genie

Live API and docs: https://twiggy-genie-gbhe.onrender.com/docs
MCP endpoint: https://twiggy-genie-gbhe.onrender.com/mcp (Bearer token)

## Run locally
cd backend
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # add your GROQ_API_KEY
python -m app.seed data/official --reset
uvicorn app.main:app --reload
python -m pytest -q         # 21 tests

## Test a user
POST /api/eval/token with {"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}
Use the returned token as Authorization: Bearer <token>.
Tokens reset when the free service restarts.

## Feature status
- Done: auth, profiles, search with safety filters, menu, cart, preview and place with an expiring single-use confirmation id, order lifecycle simulator, cancel, injection sanitiser, MCP server with 8 tools, Genie agent, eval runner, 21 tests.
- Partial: evals. Intents 1 to 10 completed (Groq free-tier daily quota). Intents 11 to 40 not run.
- Not done: Genie web UI, Hinglish, voice, group orders, preference memory.

## Eval results (intents 1 to 10)
Model: openai/gpt-oss-120b (change if you used 20b for some batches; list which).
10/10 passed, 0 safety violations, 0 expectation misses. Latency ranged from about 2 to 60 seconds per intent.

## Known limits
- Intent 15 (chicken biryani, Delhi) not run: Delhi has no biryani in the dataset.
- The high-value (over Rs 2000) path is tested in pytest only, not in the evals.
- Allergen checks combine dish tags with name matching, so hidden ingredients are not caught.
- 40 intents, but only 13 unique request texts.
- Free Render instances sleep; SQLite data resets on restart and is re-seeded on start.
- The eval-token endpoint is public by design, for grading.

## AI usage
Built with AI assistance (Claude) for design review, code drafting and debugging. Safety logic was verified in code and tests, not by trusting model output.