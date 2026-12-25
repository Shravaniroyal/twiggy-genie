import secrets

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from . import config, services as s
from .db import get_db
from .deps import current_user
from .models import User
from .schemas import (CartOut, EvalProfileIn, LoginIn, MenuOut, OrderOut, PreviewOut, ProfilePatch, SearchOut, SignupIn, UserOut)

router = APIRouter(prefix="/api")


def _call(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except s.ServiceError as e:
        status = 404 if e.code == "NOT_FOUND" else 401 if e.code == "BAD_CREDENTIALS" else 409 if e.code == "EMAIL_TAKEN" else 422
        raise HTTPException(status, detail={"code": e.code, "message": e.message})


def _user_out(u: User) -> UserOut:
    return UserOut(id=u.id, email=u.email, name=u.name, address=u.address, city=u.city, diet=u.diet,
                   allergens=list(u.allergens or []), budget=u.budget)


# ---- auth + profile (M1)
@router.post("/auth/signup")
def signup(body: SignupIn, db: Session = Depends(get_db)):
    u = _call(s.create_user, db, **body.model_dump())
    return {"token": s.issue_token(db, u), "user": _user_out(u)}


@router.post("/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    u, t = _call(s.login, db, body.email, body.password)
    return {"token": t, "user": _user_out(u)}


@router.get("/me", response_model=UserOut)
def me(u: User = Depends(current_user)):
    return _user_out(u)


@router.patch("/me", response_model=UserOut)
def patch_me(body: ProfilePatch, u: User = Depends(current_user), db: Session = Depends(get_db)):
    return _user_out(_call(s.update_profile, db, u, **body.model_dump()))


# ---- test token for the graders
@router.post("/eval/token")
def eval_token(body: EvalProfileIn, db: Session = Depends(get_db)):
    if not config.ENABLE_EVAL_TOKEN:
        raise HTTPException(404, "Not found")
    u = _call(s.create_user, db, email=f"eval-{secrets.token_hex(6)}@twiggy.test", password=secrets.token_urlsafe(12),
              name="Eval User", address="Eval address", city=body.city, diet=body.diet, allergens=body.allergens, budget=body.budget)
    return {"token": s.issue_token(db, u)}


# ---- commerce (M2)
@router.get("/restaurants", response_model=SearchOut)
def restaurants(q: str | None = None, cuisine: str | None = None, veg: bool | None = None, max_price: float | None = None,
                min_rating: float | None = None, max_eta: int | None = None, max_spice: int | None = None,
                city: str | None = None, open_only: bool = True, limit: int = Query(10, le=25),
                u: User = Depends(current_user), db: Session = Depends(get_db)):
    return s.search_restaurants(db, u, query=q, cuisine=cuisine, veg_only=veg, max_price=max_price, min_rating=min_rating,
                                max_eta_min=max_eta, max_spice=max_spice, city=city, open_only=open_only, limit=limit)


@router.get("/restaurants/{rid}/menu", response_model=MenuOut)
def menu(rid: str, veg: bool | None = None, max_price: float | None = None, max_spice: int | None = None,
         include_unsafe: bool = False, u: User = Depends(current_user), db: Session = Depends(get_db)):
    return _call(s.get_menu, db, u, rid, veg_only=veg, max_price=max_price, max_spice=max_spice, include_unsafe=include_unsafe)


@router.get("/cart", response_model=CartOut)
def cart(u: User = Depends(current_user), db: Session = Depends(get_db)):
    return s.view_cart(db, u)


@router.post("/cart/items", response_model=CartOut)
def cart_add(dish_id: str, quantity: int = 1, set_quantity: bool = False, replace_cart: bool = False,
             u: User = Depends(current_user), db: Session = Depends(get_db)):
    return _call(s.add_to_cart, db, u, dish_id, quantity, set_quantity, replace_cart)


@router.delete("/cart/items/{dish_id}", response_model=CartOut)
def cart_remove(dish_id: str, u: User = Depends(current_user), db: Session = Depends(get_db)):
    return s.remove_from_cart(db, u, dish_id)


@router.delete("/cart", response_model=CartOut)
def cart_clear(u: User = Depends(current_user), db: Session = Depends(get_db)):
    return s.clear_cart(db, u)


@router.post("/orders/preview", response_model=PreviewOut)
def order_preview(u: User = Depends(current_user), db: Session = Depends(get_db)):
    return _call(s.preview_order, db, u)


@router.post("/orders", response_model=OrderOut)
def order_place(confirmation_id: str, confirm_high_value: bool = False, u: User = Depends(current_user), db: Session = Depends(get_db)):
    return _call(s.place_order, db, u, confirmation_id, confirm_high_value)


@router.get("/orders", response_model=list[OrderOut])
def orders(u: User = Depends(current_user), db: Session = Depends(get_db)):
    return s.list_orders(db, u)


@router.get("/orders/{oid}", response_model=OrderOut)
def order_track(oid: str, u: User = Depends(current_user), db: Session = Depends(get_db)):
    return _call(s.track_order, db, u, oid)


@router.post("/orders/{oid}/cancel", response_model=OrderOut)
def order_cancel(oid: str, u: User = Depends(current_user), db: Session = Depends(get_db)):
    return _call(s.cancel_order, db, u, oid)
