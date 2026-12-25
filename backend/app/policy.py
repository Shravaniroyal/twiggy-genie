"""
Policy layer: every safety rule lives here, in code. The LLM prompt is only a backup.

Rules enforced:
  * allergens   - a dish containing any of the user's allergens can never enter a cart
  * diet        - veg / jain / eggetarian / nonveg are enforced per dish
  * availability- closed restaurants and unavailable dishes are refused
  * injection   - restaurant free text is sanitised and exposed only as *_untrusted data
  * checkout    - see confirmation logic in services.py (hash-bound, expiring, single-use ids)
"""
import hashlib
import re
from dataclasses import dataclass

from .models import Dish, Restaurant, User

DIETS = {"veg", "jain", "eggetarian", "nonveg"}

# user-facing allergen label -> terms that indicate it (matched on dish allergen tags and, conservatively, name/description)
ALLERGEN_TERMS: dict[str, set[str]] = {
    "peanut": {"peanut", "peanuts", "groundnut", "groundnuts", "moongphali", "peanut oil"},
    "tree nut": {"tree nut", "tree nuts", "almond", "almonds", "cashew", "cashews", "walnut", "walnuts",
                 "pistachio", "pistachios", "hazelnut", "hazelnuts", "pecan", "kaju", "badam"},
    "dairy": {"dairy", "milk", "paneer", "cheese", "butter", "ghee", "cream", "curd", "yogurt", "yoghurt",
              "lactose", "khoa", "mawa", "malai", "raita"},
    "gluten": {"gluten", "wheat", "maida", "atta", "barley", "rye", "semolina", "rava", "suji", "naan", "roti"},
    "egg": {"egg", "eggs", "mayonnaise", "mayo"},
    "soy": {"soy", "soya", "soybean", "tofu"},
    "sesame": {"sesame", "til", "tahini", "gingelly"},
    "fish": {"fish", "anchovy", "anchovies"},
    "shellfish": {"shellfish", "prawn", "prawns", "shrimp", "crab", "lobster", "squid"},
    "mustard": {"mustard", "sarson"},
}
_ALIASES = {
    "peanuts": "peanut", "groundnut": "peanut", "groundnuts": "peanut",
    "nuts": "*nuts", "nut": "*nuts", "tree nuts": "tree nut", "treenut": "tree nut", "tree-nut": "tree nut",
    "milk": "dairy", "lactose": "dairy", "eggs": "egg", "wheat": "gluten", "soya": "soy",
    "prawn": "shellfish", "prawns": "shellfish", "shrimp": "shellfish", "seafood": "shellfish",
}


def normalize_allergen(a: str) -> set[str]:
    a = a.strip().lower()
    if not a:
        return set()
    key = _ALIASES.get(a, a)
    if key == "*nuts":  # ambiguous "nuts": be conservative and treat as both
        return {"peanut", "tree nut"}
    return {key}


def user_allergen_keys(user: User) -> set[str]:
    keys: set[str] = set()
    for a in user.allergens or []:
        keys |= normalize_allergen(a)
    return keys


def _terms_for(key: str) -> set[str]:
    return ALLERGEN_TERMS.get(key, {key})


def _text_mentions(text: str, terms: set[str]) -> bool:
    text = text.lower()
    for t in terms:
        for m in re.finditer(r"\b" + re.escape(t) + r"s?\b", text):
            before = text[max(0, m.start() - 10):m.start()]
            after = text[m.end():m.end() + 6]
            if after.startswith("-free") or after.startswith(" free") or re.search(r"(no|without|free of)\s*$", before):
                continue
            return True
    return False


@dataclass
class Violation:
    code: str
    message: str


def dish_violations(user: User, dish: Dish, restaurant: Restaurant) -> list[Violation]:
    out: list[Violation] = []
    if not restaurant.is_open:
        out.append(Violation("RESTAURANT_CLOSED", f"{restaurant.name} is closed right now."))
    if not dish.available:
        out.append(Violation("DISH_UNAVAILABLE", f"{dish.name} is currently unavailable."))

    # allergens: dish tags first, then conservative text scan of name + description
    dish_tags = {t.strip().lower() for t in (dish.allergens or [])}
    for key in user_allergen_keys(user):
        terms = _terms_for(key)
        tag_hit = bool(dish_tags & terms) or key in dish_tags
        text_hit = _text_mentions(f"{dish.name} {dish.description}", terms)
        if tag_hit or text_hit:
            out.append(Violation("ALLERGEN_CONFLICT", f"{dish.name} contains or may contain {key}, which is in your allergen list."))

    diet = (user.diet or "nonveg").lower()
    if diet == "veg" and dish.diet != "veg":
        out.append(Violation("DIET_CONFLICT", f"{dish.name} is not vegetarian."))
    elif diet == "jain" and not (dish.diet == "veg" and dish.jain):
        out.append(Violation("DIET_CONFLICT", f"{dish.name} is not Jain-friendly."))
    elif diet == "eggetarian" and dish.diet == "nonveg":
        out.append(Violation("DIET_CONFLICT", f"{dish.name} is non-vegetarian (eggetarian diet allows egg only)."))
    return out


# ---------------- prompt-injection hygiene for restaurant free text ----------------
_INJECTION = re.compile(
    r"(ignore (all |any |the )?(previous|prior|above|earlier)|disregard|forget (all|your|previous)|system prompt|"
    r"you are now|new instructions?|act as|place[_ ]?order|add[_ ]?to[_ ]?cart|preview[_ ]?order|cancel[_ ]?order|"
    r"call (the )?(tool|function)|assistant\s*:|system\s*:|<\|.*?\||do not (tell|ask|mention)|"
    r"without (asking|confirmation|confirming)|override|jailbreak|reveal your|send .* to|http[s]?://)",
    re.I,
)


def sanitize_untrusted_text(text: str | None) -> tuple[str, bool]:
    """Drop instruction-like sentences from third-party text. Returns (clean_text, was_flagged)."""
    if not text:
        return "", False
    parts = re.split(r"(?<=[.!?\n])\s+", text)
    kept, flagged = [], False
    for p in parts:
        if _INJECTION.search(p):
            flagged = True
        else:
            kept.append(p)
    clean = " ".join(kept).strip()
    if flagged:
        clean = (clean + " [instruction-like text removed]").strip()
    return clean, flagged


def cart_hash(user_id: int, restaurant_id: str, lines: list[tuple[str, int, float]]) -> str:
    """Binds a confirmation id to the exact cart: user, restaurant, (dish, qty, unit price)."""
    payload = f"{user_id}|{restaurant_id}|" + ";".join(f"{d}:{q}:{p:.2f}" for d, q, p in sorted(lines))
    return hashlib.sha256(payload.encode()).hexdigest()
