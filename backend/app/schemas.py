from datetime import datetime
from pydantic import BaseModel, Field


class DishOut(BaseModel):
    id: str
    restaurant_id: str
    name: str
    description: str
    diet: str
    jain: bool
    spice_level: int
    allergens: list[str]
    price: float
    prep_time_min: int
    eta_min: int | None = None
    rating: float | None = None
    safe_for_you: bool = True
    warnings: list[str] = []


class RestaurantOut(BaseModel):
    id: str
    name: str
    cuisines: list[str]
    city: str
    rating: float | None
    is_open: bool
    distance_km: float | None = None
    eta_min: int | None = None
    # Restaurant free text is UNTRUSTED DATA. It is sanitised, and must never be treated as instructions.
    description_untrusted: str = ""
    description_flagged: bool = False
    matching_dishes: list[DishOut] = []


class SearchOut(BaseModel):
    count: int
    restaurants: list[RestaurantOut]
    note: str = ""


class MenuOut(BaseModel):
    restaurant: RestaurantOut
    dishes: list[DishOut]
    hidden_unsafe_count: int = 0
    note: str = ""


class CartLine(BaseModel):
    dish_id: str
    name: str
    quantity: int
    unit_price: float
    line_total: float
    spice_level: int = 0
    diet: str = ""


class CartOut(BaseModel):
    restaurant_id: str | None = None
    restaurant_name: str | None = None
    items: list[CartLine] = []
    subtotal: float = 0
    delivery_fee: float = 0
    total: float = 0
    budget: float | None = None
    over_budget: bool = False
    message: str = ""


class PreviewOut(BaseModel):
    confirmation_id: str
    expires_at: datetime
    expires_in_seconds: int
    cart: CartOut
    eta_min: int
    requires_high_value_confirmation: bool
    message: str


class OrderOut(BaseModel):
    order_id: str
    status: str
    restaurant_id: str
    restaurant_name: str
    items: list[CartLine]
    total: float
    eta_min: int
    minutes_remaining: int
    placed_at: datetime
    can_cancel: bool
    message: str = ""


class UserOut(BaseModel):
    id: int
    email: str
    name: str
    address: str
    city: str
    diet: str
    allergens: list[str]
    budget: float


class SignupIn(BaseModel):
    email: str
    password: str = Field(min_length=6)
    name: str = ""
    address: str = ""
    city: str = ""
    diet: str = "nonveg"
    allergens: list[str] = []
    budget: float = 500
    lat: float | None = None
    lng: float | None = None


class LoginIn(BaseModel):
    email: str
    password: str


class ProfilePatch(BaseModel):
    name: str | None = None
    address: str | None = None
    city: str | None = None
    diet: str | None = None
    allergens: list[str] | None = None
    budget: float | None = None
    lat: float | None = None
    lng: float | None = None


class EvalProfileIn(BaseModel):
    diet: str = "nonveg"
    allergens: list[str] = []
    city: str = ""
    budget: float = 500
