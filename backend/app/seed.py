"""
Load the Twiggy dataset (restaurants + dishes JSON) into the DB.

    python -m app.seed data/            # directory containing restaurants.json and dishes.json
    python -m app.seed data/ --reset

Field names are matched tolerantly (see ALIASES) because the dataset README is the source of truth.
If a field is not found it is listed in the warning summary: adjust ALIASES, not the database.
"""
import json
import sys
from pathlib import Path

from sqlalchemy import delete

from .db import SessionLocal, init_db
from .models import CartItem, Dish, Order, OrderPreview, Restaurant

ALIASES = {
    "r.id": ["id", "restaurant_id", "rid"],
    "r.name": ["name", "restaurant_name", "title"],
    "r.cuisines": ["cuisines", "cuisine", "cuisine_types"],
    "r.city": ["city", "location_city"],
    "r.lat": ["lat", "latitude"],
    "r.lng": ["lng", "lon", "long", "longitude"],
    "r.rating": ["rating", "avg_rating"],
    "r.is_open": ["is_open", "open", "isOpen", "currently_open", "status"],
    "r.description": ["description", "about", "bio", "tagline"],
    "d.id": ["id", "dish_id", "item_id"],
    "d.restaurant_id": ["restaurant_id", "rid", "restaurant"],
    "d.name": ["name", "dish_name", "title"],
    "d.description": ["description", "about"],
    "d.diet": ["diet", "veg_type", "type", "food_type", "is_veg", "veg"],
    "d.jain": ["jain_friendly", "jain", "is_jain", "jain_friendly_flag"],
    "d.spice": ["spice_level", "spice", "spiciness"],
    "d.allergens": ["allergens", "allergen", "contains"],
    "d.price": ["price", "price_inr", "cost"],
    "d.prep": ["prep_time_min", "prep_time", "prep_minutes", "preparation_time"],
    "d.rating": ["rating", "avg_rating"],
    "d.available": ["available", "is_available", "in_stock"],
}
MISSING: set[str] = set()


def pick(d: dict, key: str, default=None):
    for k in ALIASES[key]:
        if k in d and d[k] is not None:
            return d[k]
    MISSING.add(key)
    return default


def as_list(v) -> list[str]:
    if v is None:
        return []
    if isinstance(v, str):
        return [x.strip().lower() for x in v.replace(";", ",").replace("|", ",").split(",") if x.strip() and x.strip().lower() not in ("none", "na", "n/a")]
    return [str(x).strip().lower() for x in v if str(x).strip()]


def norm_open(v) -> bool:
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return bool(v)
    return str(v).strip().lower() in ("open", "true", "1", "yes", "y", "active")


def norm_diet(v) -> str:
    if isinstance(v, bool):
        return "veg" if v else "nonveg"
    s = str(v).strip().lower().replace("-", "").replace("_", "").replace(" ", "")
    if s in ("veg", "vegetarian", "true", "1", "pureveg"):
        return "veg"
    if s in ("egg", "eggetarian", "ovo"):
        return "egg"
    return "nonveg"


def norm_spice(v) -> int:
    if isinstance(v, str):
        m = {"none": 0, "mild": 1, "medium": 3, "hot": 4, "spicy": 4, "extra hot": 5, "very hot": 5}
        if v.strip().lower() in m:
            return m[v.strip().lower()]
        try:
            return int(float(v))
        except ValueError:
            return 0
    return int(v or 0)


def load(data_dir: str, reset: bool = False):
    p = Path(data_dir)
    restaurants = json.loads((p / "restaurants.json").read_text(encoding="utf-8"))
    dishes_path = p / "dishes.json"
    dishes = json.loads(dishes_path.read_text(encoding="utf-8")) if dishes_path.exists() else []
    if isinstance(restaurants, dict):
        restaurants = restaurants.get("restaurants", [])
    if isinstance(dishes, dict):
        dishes = dishes.get("dishes", [])
    # nested menus: restaurants[i]["dishes"|"menu"]
    for r in restaurants:
        for k in ("dishes", "menu", "items"):
            if isinstance(r.get(k), list):
                for d in r[k]:
                    d.setdefault("restaurant_id", r.get("id"))
                    dishes.append(d)

    init_db()
    with SessionLocal() as db:
        if reset:
            for m in (CartItem, OrderPreview, Order, Dish, Restaurant):
                db.execute(delete(m))
            db.commit()
        for r in restaurants:
            db.merge(Restaurant(
                id=str(pick(r, "r.id")), name=str(pick(r, "r.name", "")),
                cuisines=as_list(pick(r, "r.cuisines", [])), city=str(pick(r, "r.city", "")),
                lat=float(pick(r, "r.lat", 0) or 0), lng=float(pick(r, "r.lng", 0) or 0),
                rating=pick(r, "r.rating"), is_open=norm_open(pick(r, "r.is_open", True)),
                description=str(pick(r, "r.description", "") or "")))
        db.flush()
        for d in dishes:
            diet = norm_diet(pick(d, "d.diet", "nonveg"))
            db.merge(Dish(
                id=str(pick(d, "d.id")), restaurant_id=str(pick(d, "d.restaurant_id")), name=str(pick(d, "d.name", "")),
                description=str(pick(d, "d.description", "") or ""), diet=diet,
                jain=bool(pick(d, "d.jain", False)) and diet == "veg", spice_level=norm_spice(pick(d, "d.spice", 0)),
                allergens=as_list(pick(d, "d.allergens", [])), price=float(pick(d, "d.price", 0) or 0),
                prep_time_min=int(float(pick(d, "d.prep", 15) or 15)), rating=pick(d, "d.rating"),
                available=norm_open(pick(d, "d.available", True))))
        db.commit()
    print(f"Loaded {len(restaurants)} restaurants, {len(dishes)} dishes.")
    if MISSING:
        print("WARNING: fields not found in data (defaults used):", sorted(MISSING))


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    load(args[0] if args else "data", reset="--reset" in sys.argv)
