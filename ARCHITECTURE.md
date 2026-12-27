# Architecture

Client (AI assistant over MCP, or Genie chat)
  → MCP server (/mcp), REST (/api), or Genie agent (Groq tool loop)
    → services.py (search, cart, preview, place, simulator)
      → policy.py (allergens, diet, closed restaurants, injection sanitiser, cart hash)
        → SQLite or Postgres (users, tokens, restaurants, dishes, carts, previews, orders)

## Key decisions
- Confirmation id lives in code. preview_order stores a random cnf_ id server-side, bound to a hash of user, restaurant and exact items. It expires after 5 minutes, is single-use, and is voided by any cart change or newer preview. The model cannot invent, reuse or rebind one.
- The agent never receives place_order. A message counts as yes only if the previous turn showed a preview and the text matches a strict yes pattern. Totals above Rs 2000 need two yeses.
- Policy runs on every cart add, search result and menu item, not only in the prompt.
- Lazy simulator. Order status is computed from elapsed time on read; there is no background worker.
- Untrusted text. Restaurant descriptions are sanitised; six injected restaurants are flagged.
- Trade-off: the eval-token endpoint is public so graders can get a test user. It can be turned off with ENABLE_EVAL_TOKEN.