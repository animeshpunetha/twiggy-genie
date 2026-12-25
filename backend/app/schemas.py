"""Typed inputs and outputs, shared by the HTTP API and the MCP tools."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import AfterValidator, BaseModel, EmailStr, Field

from app.domain.enums import City, Cuisine, Diet
from app.domain.order_status import OrderStatus
from app.domain.safety import normalize_allergens

Allergens = Annotated[list[str], AfterValidator(normalize_allergens)]
Budget = Annotated[int, Field(gt=0, description="Rupees per order")]


# --- Accounts ---------------------------------------------------------------


class ProfileIn(BaseModel):
    city: City
    diet: Diet
    address: str = Field(default="", max_length=300)
    allergens: Allergens = []
    default_budget: Budget | None = None


class ProfileOut(BaseModel):
    city: City
    diet: Diet
    address: str
    allergens: list[str]
    default_budget: int | None
    warnings: list[str]


class SignupIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    profile: ProfileIn


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class EvalTokenIn(BaseModel):
    """Field names are fixed by the brief ("budget", not "default_budget")."""

    diet: Diet
    allergens: Allergens = []
    city: City
    budget: Budget | None = None


class TokenOut(BaseModel):
    token: str


# --- Catalogue --------------------------------------------------------------


class SearchFilters(BaseModel):
    query: str | None = Field(
        default=None, max_length=100, description="Dish or restaurant name, e.g. 'paneer biryani'"
    )
    cuisine: Cuisine | None = None
    veg_only: bool = False
    max_price: int | None = Field(default=None, gt=0, description="Highest price per dish, rupees")
    min_rating: float | None = Field(default=None, ge=0, le=5, description="Restaurant rating")
    max_eta_minutes: int | None = Field(default=None, gt=0)
    min_spice: int | None = Field(default=None, ge=0, le=5, description="4 or more is spicy")
    max_spice: int | None = Field(default=None, ge=0, le=5, description="2 or less is mild")


class RestaurantOut(BaseModel):
    """Has no description on purpose: that text is untrusted."""

    id: str
    name: str
    city: str
    cuisine: str
    rating: float
    open_hours: str
    is_open: bool
    price_band: int


class DishOut(BaseModel):
    id: str
    name: str
    price: int
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    rating: float
    eta_minutes: int


class MenuDishOut(DishOut):
    allowed: bool
    blocked_reason: str | None


class MenuOut(BaseModel):
    restaurant: RestaurantOut
    can_order: bool
    dishes: list[MenuDishOut]
    warnings: list[str]


class RestaurantMatch(BaseModel):
    restaurant: RestaurantOut
    matching_dishes: int
    top_dishes: list[DishOut]


class SearchOut(BaseModel):
    total_restaurants: int
    restaurants: list[RestaurantMatch]
    closed_restaurants: list[str] = Field(description="Matched, but closed right now")
    blocked_dishes: int = Field(description="Matched, but unsafe for this user's diet or allergies")
    warnings: list[str]


# --- Cart -------------------------------------------------------------------


class CartMode(StrEnum):
    ADD = "add"
    SET = "set"


class AddToCartIn(BaseModel):
    dish_id: str = Field(max_length=10, examples=["D0001"])
    quantity: int = Field(default=1, ge=0, le=50)
    mode: CartMode = Field(
        default=CartMode.ADD,
        description="'add' increases the quantity. 'set' replaces it, and set 0 removes the dish.",
    )
    replace_cart: bool = Field(
        default=False, description="Empty the cart first, e.g. to switch restaurants"
    )


class CartItemOut(BaseModel):
    dish_id: str
    name: str
    unit_price: int
    quantity: int
    line_total: int


class CartOut(BaseModel):
    restaurant: RestaurantOut | None
    items: list[CartItemOut]
    total: int
    eta_minutes: int | None


# --- Checkout and orders ----------------------------------------------------


class PreviewIn(BaseModel):
    max_total: int | None = Field(
        default=None, gt=0, description="Refuse the preview if the cart costs more than this"
    )


class PreviewOut(BaseModel):
    confirmation_id: str
    expires_at: datetime
    cart: CartOut
    delivery_address: str
    warnings: list[str]
    requires_reconfirmation: bool


class PlaceOrderIn(BaseModel):
    confirmation_id: str = Field(max_length=100)


class OrderOut(BaseModel):
    id: str
    status: OrderStatus
    restaurant_name: str
    items: list[CartItemOut]
    total: int
    delivery_address: str
    eta_minutes: int
    placed_at: datetime
    can_cancel: bool


class PlaceOrderResult(StrEnum):
    PLACED = "PLACED"
    RECONFIRMATION_REQUIRED = "RECONFIRMATION_REQUIRED"


class PlaceOrderOut(BaseModel):
    result: PlaceOrderResult
    message: str
    order: OrderOut | None = None
    # A new id, set only when the user has to confirm a second time.
    confirmation_id: str | None = None
