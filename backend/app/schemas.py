"""Typed inputs and outputs, shared by the HTTP API and the MCP tools."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated
from uuid import UUID, uuid4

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


# Named field types, so the HTTP API and the MCP tools share one set of limits and hints.
Query = Annotated[
    str | None, Field(max_length=100, description="Dish or restaurant name, e.g. 'paneer biryani'")
]
MaxPrice = Annotated[int | None, Field(gt=0, description="Highest price per dish, rupees")]
MinRating = Annotated[float | None, Field(ge=0, le=5, description="Lowest restaurant rating")]
MaxEta = Annotated[int | None, Field(gt=0, description="Longest delivery time in minutes")]
MinSpice = Annotated[int | None, Field(ge=0, le=5, description="4 or more is spicy")]
MaxSpice = Annotated[int | None, Field(ge=0, le=5, description="2 or less is mild")]


class SearchFilters(BaseModel):
    query: Query = None
    cuisine: Cuisine | None = None
    veg_only: bool = False
    max_price: MaxPrice = None
    min_rating: MinRating = None
    max_eta_minutes: MaxEta = None
    min_spice: MinSpice = None
    max_spice: MaxSpice = None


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


DishId = Annotated[str, Field(max_length=10, examples=["D0001"])]
Quantity = Annotated[int, Field(ge=0, le=50)]
Mode = Annotated[
    CartMode,
    Field(
        description="'add' increases the quantity. 'set' replaces it, and set 0 removes the dish."
    ),
]
ReplaceCart = Annotated[
    bool,
    Field(
        description="Removes ALL food already in the cart first. Only if the user wants something "
        "else instead, never when they are adding to it"
    ),
]


class AddToCartIn(BaseModel):
    dish_id: DishId
    quantity: Quantity = 1
    mode: Mode = CartMode.ADD
    replace_cart: ReplaceCart = False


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


MaxTotal = Annotated[
    int | None, Field(gt=0, description="Refuse the preview if the cart costs more than this")
]
ConfirmationId = Annotated[
    str, Field(max_length=100, description="From preview_order, or from a reconfirmation")
]


class PreviewIn(BaseModel):
    max_total: MaxTotal = None


class PreviewOut(BaseModel):
    confirmation_id: str
    expires_at: datetime
    cart: CartOut
    delivery_address: str
    warnings: list[str]
    requires_reconfirmation: bool


class PlaceOrderIn(BaseModel):
    confirmation_id: ConfirmationId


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


# --- Genie chat -------------------------------------------------------------


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    conversation_id: UUID = Field(default_factory=uuid4, description="Leave out to start a chat")
