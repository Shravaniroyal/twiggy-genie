"""End-to-end check with the official MCP client against a running server.
Usage: python scripts/mcp_smoke.py http://localhost:8000"""
import asyncio, json, sys
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"


async def call(s, name, **args):
    r = await s.call_tool(name, args)
    txt = r.content[0].text if r.content else ""
    return r.isError, (json.loads(txt) if not r.isError and txt.startswith(("{", "[")) else txt)


async def main():
    tok = httpx.post(f"{BASE}/api/eval/token", json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}).json()["token"]
    assert httpx.post(f"{BASE}/mcp", json={}).status_code == 401, "unauthenticated must be 401"
    async with streamablehttp_client(f"{BASE}/mcp", headers={"Authorization": f"Bearer {tok}"}) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            tools = await s.list_tools()
            names = sorted(t.name for t in tools.tools)
            print("tools:", names)
            for need in "search_restaurants get_menu add_to_cart view_cart preview_order place_order track_order cancel_order".split():
                assert need in names, need
            assert all(t.outputSchema for t in tools.tools), "typed output schemas"
            err, res = await call(s, "search_restaurants", max_price=300, limit=3)
            assert not err and res["count"] > 0
            dish = res["restaurants"][0]["matching_dishes"][0]
            print("picked:", dish["name"], dish["price"])
            err, msg = await call(s, "place_order", confirmation_id="cnf_made_up")
            print("place w/o preview ->", err, msg); assert err and "INVALID_CONFIRMATION" in msg
            err, cart = await call(s, "add_to_cart", dish_id=dish["id"], quantity=1)
            assert not err, cart
            err, pv = await call(s, "preview_order"); assert not err
            err, order = await call(s, "place_order", confirmation_id=pv["confirmation_id"]); assert not err, order
            print("order:", order["order_id"], order["status"], "eta", order["eta_min"])
            err, tr = await call(s, "track_order", order_id=order["order_id"]); assert not err
            err, c = await call(s, "cancel_order", order_id=order["order_id"]); print("cancel ->", err, c if err else c["status"])
    # a different user cannot see that order
    tok2 = httpx.post(f"{BASE}/api/eval/token", json={"diet": "nonveg", "city": "Bengaluru"}).json()["token"]
    async with streamablehttp_client(f"{BASE}/mcp", headers={"Authorization": f"Bearer {tok2}"}) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            err, msg = await call(s, "track_order", order_id=order["order_id"])
            assert err and "NOT_FOUND" in msg; print("isolation ok:", msg)
    print("MCP SMOKE OK")

asyncio.run(main())
