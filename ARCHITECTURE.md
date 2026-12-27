# Architecture

## Diagram

```mermaid
flowchart TD
    subgraph Clients
        A1[AI assistant over MCP<br/>Claude, ChatGPT, MCP Inspector]
        A2[Genie chat<br/>Groq tool loop]
        A3[REST clients<br/>/docs]
    end

    subgraph Backend [FastAPI backend - Render]
        M[MCP server /mcp<br/>8 typed tools<br/>bearer auth middleware]
        R[REST API /api]
        G[Genie agent agent.py<br/>code gate for place_order]
        S[services.py<br/>search, cart, preview,<br/>place, order simulator]
        P[policy.py<br/>allergens, diet, closed,<br/>injection sanitiser, cart hash]
    end

    DB[(SQLite locally,<br/>Postgres-ready)]

    A1 --> M
    A2 --> G
    A3 --> R
    G --> S
    M --> S
    R --> S
    S --> P
    S --> DB
```

## Data model

| Table | Key fields | Purpose |
|---|---|---|
| User | id, email, diet, allergens, budget, city, lat, lng | Profile; every cart and order belongs to one user |
| AuthToken | token, user_id | Bearer token for REST and MCP |
| Restaurant | id, name, city, cuisines, rating, is_open, lat, lng, description | 120 restaurants from the dataset |
| Dish | id, restaurant_id, name, diet, jain, spice_level, allergens, price, prep_time_min | 3,000 dishes from the dataset |
| CartItem | user_id, dish_id, quantity | One cart per user, one restaurant at a time |
| OrderPreview | id (cnf_...), user_id, cart_hash, total, expires_at, used | Confirmation id, bound to the exact cart |
| Order | id, user_id, restaurant_id, items, total, status, placed_at | Status is computed from elapsed time |

## Request flow for an order

1. Client searches. `search_restaurants` returns only dishes that pass `policy.dish_violations`.
2. Client adds a dish. `add_to_cart` re-checks policy in code and refuses allergen or diet conflicts.
3. Client calls `preview_order`. The server stores a `cnf_` id bound to the cart hash, with a 5-minute expiry.
4. The user replies yes. The agent's code gate checks that the previous turn showed a preview and the reply is a strict yes.
5. `place_order` re-checks the id, expiry, single use, cart hash and high-value confirmation, then creates the order.

## Key decisions and trade-offs

- **Confirmation id lives in code.** The model cannot invent, reuse or rebind one. Only the server issues and consumes it, so injected text cannot create an order.
- **The agent never receives `place_order`.** The server places orders only after a yes to a preview it just showed. Totals above Rs 2,000 need two yeses.
- **Policy runs on every cart add, search result and menu item,** not only in the prompt.
- **Lazy simulator.** Order status is computed from elapsed time on read. No background worker is needed, at the cost of status only updating when someone reads it.
- **Untrusted text.** Restaurant descriptions are sanitised; six injected restaurants (R023, R041, R058, R096, R111, R118) are flagged.
- **Allergen checks** use dish tags plus name matching. Hidden ingredients are not caught, which is a known limit.
- **Public eval-token endpoint** so graders can get a test user. It can be turned off with `ENABLE_EVAL_TOKEN`.