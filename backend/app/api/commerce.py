import asyncio
from collections.abc import AsyncIterator
from typing import Annotated

from anyio.to_thread import run_sync
from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse

from app.api.deps import SessionDep, UserDep
from app.api.sse import format_event, stream_events
from app.db.models import User
from app.db.session import SessionLocal
from app.domain.order_status import OrderStatus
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

SECONDS_BETWEEN_CHECKS = 3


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


@router.get("/orders/{order_id}/events")
def follow_order(order_id: str, session: SessionDep, user: UserDep) -> StreamingResponse:
    """Sends the order each time its status changes, until it is delivered or cancelled."""
    orders.track_order(session, user, order_id)  # a wrong id fails here, before the stream starts
    user_id = user.id
    session.close()  # the stream lasts for minutes, so give the database connection back now
    return stream_events(_order_updates(user_id, order_id))


async def _order_updates(user_id: str, order_id: str) -> AsyncIterator[str]:
    last_status = None
    while last_status not in (OrderStatus.DELIVERED, OrderStatus.CANCELLED):
        if last_status:
            await asyncio.sleep(SECONDS_BETWEEN_CHECKS)
        order = await run_sync(_load_order, user_id, order_id)
        if order.status != last_status:
            last_status = order.status
            yield format_event(order.model_dump(mode="json"))


def _load_order(user_id: str, order_id: str) -> OrderOut:
    with SessionLocal() as session:
        return orders.track_order(session, session.get_one(User, user_id), order_id)
