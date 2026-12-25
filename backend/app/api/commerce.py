from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import SessionDep, UserDep
from app.schemas import (
    AddToCartIn,
    CartOut,
    MenuOut,
    OrderOut,
    PlaceOrderIn,
    PlaceOrderOut,
    PreviewIn,
    PreviewOut,
    SearchFilters,
    SearchOut,
)
from app.services import cart, catalog, checkout, orders

router = APIRouter(prefix="/api", tags=["commerce"])


@router.get("/restaurants")
def search_restaurants(
    filters: Annotated[SearchFilters, Query()], session: SessionDep, user: UserDep
) -> SearchOut:
    return catalog.search(session, user.profile, filters)


@router.get("/restaurants/{restaurant_id}/menu")
def get_menu(restaurant_id: str, session: SessionDep, user: UserDep) -> MenuOut:
    return catalog.get_menu(session, user.profile, restaurant_id)


@router.get("/cart")
def view_cart(session: SessionDep, user: UserDep) -> CartOut:
    return cart.view_cart(session, user)


@router.post("/cart/items")
def add_to_cart(change: AddToCartIn, session: SessionDep, user: UserDep) -> CartOut:
    return cart.add_to_cart(session, user, change)


@router.post("/orders/preview")
def preview_order(request: PreviewIn, session: SessionDep, user: UserDep) -> PreviewOut:
    return checkout.preview_order(session, user, request)


@router.post("/orders")
def place_order(request: PlaceOrderIn, session: SessionDep, user: UserDep) -> PlaceOrderOut:
    return checkout.place_order(session, user, request.confirmation_id)


@router.get("/orders")
def list_orders(session: SessionDep, user: UserDep) -> list[OrderOut]:
    return orders.list_orders(session, user)


@router.get("/orders/{order_id}")
def track_order(order_id: str, session: SessionDep, user: UserDep) -> OrderOut:
    return orders.track_order(session, user, order_id)


@router.post("/orders/{order_id}/cancel")
def cancel_order(order_id: str, session: SessionDep, user: UserDep) -> OrderOut:
    return orders.cancel_order(session, user, order_id)
