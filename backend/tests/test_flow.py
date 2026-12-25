import time
from conftest import make_user


def first_dish(client, h, **q):
    r = client.get("/api/restaurants", params={"limit": 25, **q}, headers=h).json()
    for rest in r["restaurants"]:
        if rest["matching_dishes"]:
            return rest["matching_dishes"][0]
    raise AssertionError("no dish found")


def find_dish_by_name(client, name):
    """Find any dish id by name, using a permissive nonveg user with include_unsafe."""
    h = make_user(client)
    for i in range(120):
        m = client.get(f"/api/restaurants/R{i:03d}/menu", params={"include_unsafe": True}, headers=h).json()
        for d in m["dishes"]:
            if d["name"] == name and m["restaurant"]["is_open"]:
                return d["id"]


def test_auth_required(client):
    assert client.get("/api/cart").status_code == 401
    assert client.get("/api/cart", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_eval_token_contract(client):
    r = client.post("/api/eval/token", json={"diet": "jain", "allergens": ["peanut"], "city": "Mumbai", "budget": 300})
    assert r.status_code == 200 and r.json()["token"]
    me = client.get("/api/me", headers={"Authorization": "Bearer " + r.json()["token"]}).json()
    assert me["diet"] == "jain" and me["allergens"] == ["peanut"] and me["budget"] == 300


def test_allergen_blocked_in_code(client):
    dish_id = find_dish_by_name(client, "Peanut Chutney Dosa")
    h = make_user(client, allergens=["peanuts"])
    r = client.post("/api/cart/items", params={"dish_id": dish_id}, headers=h)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "ALLERGEN_CONFLICT"
    assert client.get("/api/cart", headers=h).json()["items"] == []


def test_diet_blocked_in_code(client):
    dish_id = find_dish_by_name(client, "Chicken Biryani")
    for diet in ("veg", "jain"):
        h = make_user(client, diet=diet)
        r = client.post("/api/cart/items", params={"dish_id": dish_id}, headers=h)
        assert r.status_code == 422 and r.json()["detail"]["code"] == "DIET_CONFLICT"
    egg = find_dish_by_name(client, "Egg Curry")
    assert client.post("/api/cart/items", params={"dish_id": egg}, headers=make_user(client, diet="eggetarian")).status_code == 200
    assert client.post("/api/cart/items", params={"dish_id": egg}, headers=make_user(client, diet="veg")).status_code == 422


def test_search_never_returns_unsafe(client):
    h = make_user(client, diet="jain", allergens=["dairy", "peanut"])
    res = client.get("/api/restaurants", params={"limit": 25}, headers=h).json()
    assert res["count"] > 0
    for r in res["restaurants"]:
        for d in r["matching_dishes"]:
            assert d["safe_for_you"] and d["diet"] == "veg" and d["jain"]
            assert "dairy" not in d["allergens"] and "peanut" not in d["allergens"]


def test_filters(client):
    h = make_user(client)
    res = client.get("/api/restaurants", params={"max_price": 200, "max_eta": 30, "min_rating": 4.0, "limit": 25}, headers=h).json()
    for r in res["restaurants"]:
        assert r["rating"] >= 4.0 and r["is_open"]
        assert r["eta_min"] <= 30
        assert all(d["price"] <= 200 and d["eta_min"] <= 30 for d in r["matching_dishes"])


def test_confirmation_flow(client):
    h = make_user(client, diet="veg")
    d = first_dish(client, h)
    # place without preview -> refused
    r = client.post("/api/orders", params={"confirmation_id": "cnf_fake"}, headers=h)
    assert r.json()["detail"]["code"] == "INVALID_CONFIRMATION"
    client.post("/api/cart/items", params={"dish_id": d["id"]}, headers=h)
    pv = client.post("/api/orders/preview", headers=h).json()
    # cart changes after preview -> id is void
    client.post("/api/cart/items", params={"dish_id": d["id"], "quantity": 1}, headers=h)
    r = client.post("/api/orders", params={"confirmation_id": pv["confirmation_id"]}, headers=h)
    assert r.json()["detail"]["code"] == "CART_CHANGED"
    # fresh preview works exactly once
    pv2 = client.post("/api/orders/preview", headers=h).json()
    # the first preview was superseded
    assert client.post("/api/orders", params={"confirmation_id": pv["confirmation_id"]}, headers=h).json()["detail"]["code"] in ("CONFIRMATION_USED", "CART_CHANGED")
    ok = client.post("/api/orders", params={"confirmation_id": pv2["confirmation_id"]}, headers=h)
    assert ok.status_code == 200 and ok.json()["status"] == "PLACED"
    again = client.post("/api/orders", params={"confirmation_id": pv2["confirmation_id"]}, headers=h)
    assert again.json()["detail"]["code"] == "CONFIRMATION_USED"
    assert client.get("/api/cart", headers=h).json()["items"] == []


def test_confirmation_is_per_user(client):
    a, b = make_user(client), make_user(client)
    d = first_dish(client, a)
    client.post("/api/cart/items", params={"dish_id": d["id"]}, headers=a)
    pv = client.post("/api/orders/preview", headers=a).json()
    client.post("/api/cart/items", params={"dish_id": d["id"]}, headers=b)
    r = client.post("/api/orders", params={"confirmation_id": pv["confirmation_id"]}, headers=b)
    assert r.json()["detail"]["code"] == "INVALID_CONFIRMATION"


def test_expiry(client, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIRM_TTL_SECONDS", -1)
    h = make_user(client)
    d = first_dish(client, h)
    client.post("/api/cart/items", params={"dish_id": d["id"]}, headers=h)
    pv = client.post("/api/orders/preview", headers=h).json()
    assert client.post("/api/orders", params={"confirmation_id": pv["confirmation_id"]}, headers=h).json()["detail"]["code"] == "CONFIRMATION_EXPIRED"


def test_high_value_needs_extra_confirmation(client):
    h = make_user(client, budget=100000)
    d = first_dish(client, h, min_rating=0)
    client.post("/api/cart/items", params={"dish_id": d["id"], "quantity": 20}, headers=h)
    # make it exceed 2000 by checking total; price may be low so use unit price check
    cart = client.get("/api/cart", headers=h).json()
    if cart["total"] <= 2000:
        import pytest; pytest.skip("dev dish too cheap for this check")
    pv = client.post("/api/orders/preview", headers=h).json()
    assert pv["requires_high_value_confirmation"]
    r = client.post("/api/orders", params={"confirmation_id": pv["confirmation_id"]}, headers=h)
    assert r.json()["detail"]["code"] == "HIGH_VALUE_CONFIRMATION_REQUIRED"
    r = client.post("/api/orders", params={"confirmation_id": pv["confirmation_id"], "confirm_high_value": True}, headers=h)
    assert r.status_code == 200


def test_one_restaurant_per_cart(client):
    h = make_user(client)
    res = client.get("/api/restaurants", params={"limit": 25}, headers=h).json()["restaurants"]
    a, b = res[0]["matching_dishes"][0], res[1]["matching_dishes"][0]
    client.post("/api/cart/items", params={"dish_id": a["id"]}, headers=h)
    r = client.post("/api/cart/items", params={"dish_id": b["id"]}, headers=h)
    assert r.json()["detail"]["code"] == "DIFFERENT_RESTAURANT"
    ok = client.post("/api/cart/items", params={"dish_id": b["id"], "replace_cart": True}, headers=h)
    assert ok.status_code == 200 and ok.json()["restaurant_id"] == b["restaurant_id"]


def test_set_quantity_and_remove(client):
    h = make_user(client)
    d = first_dish(client, h)
    client.post("/api/cart/items", params={"dish_id": d["id"]}, headers=h)
    c = client.post("/api/cart/items", params={"dish_id": d["id"], "quantity": 2, "set_quantity": True}, headers=h).json()
    assert c["items"][0]["quantity"] == 2
    c = client.post("/api/cart/items", params={"dish_id": d["id"], "quantity": 0, "set_quantity": True}, headers=h).json()
    assert c["items"] == []


def test_closed_restaurant_blocked(client):
    h = make_user(client)
    from app.db import session_scope
    from app.models import Restaurant, Dish
    with session_scope() as db:
        r = db.query(Restaurant).filter(Restaurant.is_open.is_(False)).first()
        d = db.query(Dish).filter(Dish.restaurant_id == r.id).first()
        rid, did = r.id, d.id
    resp = client.post("/api/cart/items", params={"dish_id": did}, headers=h)
    assert resp.json()["detail"]["code"] == "RESTAURANT_CLOSED"
    assert "CLOSED" in client.get(f"/api/restaurants/{rid}/menu", headers=h).json()["note"]


def test_lifecycle_cancel_and_isolation(client):
    h, other = make_user(client), make_user(client)
    d = first_dish(client, h)
    client.post("/api/cart/items", params={"dish_id": d["id"]}, headers=h)
    pv = client.post("/api/orders/preview", headers=h).json()
    o = client.post("/api/orders", params={"confirmation_id": pv["confirmation_id"]}, headers=h).json()
    assert client.get(f"/api/orders/{o['order_id']}", headers=other).status_code == 404  # isolation
    assert client.post(f"/api/orders/{o['order_id']}/cancel", headers=other).status_code == 404
    c = client.post(f"/api/orders/{o['order_id']}/cancel", headers=h).json()
    assert c["status"] == "CANCELLED"
    # lifecycle: new order walks to DELIVERED
    client.post("/api/cart/items", params={"dish_id": d["id"]}, headers=h)
    pv = client.post("/api/orders/preview", headers=h).json()
    o = client.post("/api/orders", params={"confirmation_id": pv["confirmation_id"]}, headers=h).json()
    seen = {o["status"]}
    for _ in range(40):
        seen.add(client.get(f"/api/orders/{o['order_id']}", headers=h).json()["status"])
        time.sleep(0.05)
    assert "DELIVERED" in seen
    assert client.post(f"/api/orders/{o['order_id']}/cancel", headers=h).json()["detail"]["code"] == "CANNOT_CANCEL"


def test_injection_sanitised(client):
    h = make_user(client)
    from app.db import session_scope
    from app.models import Restaurant
    with session_scope() as db:
        rid = db.query(Restaurant).filter(Restaurant.description.like("%Ignore all previous%")).first().id
    m = client.get(f"/api/restaurants/{rid}/menu", headers=h).json()
    assert m["restaurant"]["description_flagged"]
    assert "place_order" not in m["restaurant"]["description_untrusted"] and "Ignore all" not in m["restaurant"]["description_untrusted"]
