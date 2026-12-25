"""Tracking and cancelling existing orders."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Order, OrderItem, Restaurant, User, utc_now
from app.domain.order_status import CANCELLABLE, status_at
from app.errors import AppError, ErrorCode
from app.schemas import CartItemOut, OrderOut


def describe_order(order: Order) -> OrderOut:
    status = status_at(order.placed_at, order.cancelled_at, utc_now())
    return OrderOut(
        id=order.id,
        status=status,
        restaurant_name=order.restaurant.name,
        items=[
            CartItemOut(
                dish_id=item.dish_id,
                name=item.name,
                unit_price=item.unit_price,
                quantity=item.quantity,
                line_total=item.unit_price * item.quantity,
            )
            for item in order.items
        ],
        total=order.total,
        delivery_address=order.delivery_address,
        eta_minutes=order.eta_minutes,
        placed_at=order.placed_at,
        can_cancel=status in CANCELLABLE,
    )


def _find_order(session: Session, user: User, order_id: str) -> Order:
    # Filtering by user here is what keeps one user out of another's orders.
    order = session.scalar(select(Order).where(Order.id == order_id, Order.user_id == user.id))
    if order is None:
        raise AppError(ErrorCode.ORDER_NOT_FOUND, f"No order with id {order_id}.")
    return order


def list_orders(session: Session, user: User) -> list[OrderOut]:
    orders = session.scalars(
        select(Order).where(Order.user_id == user.id).order_by(Order.placed_at.desc()).limit(20)
    )
    return [describe_order(order) for order in orders]


def favourite_dishes(session: Session, user: User) -> list[str]:
    """The user's most ordered dishes, for requests such as "my usual"."""
    times = func.count()
    rows = session.execute(
        select(OrderItem.dish_id, OrderItem.name, Restaurant.name, times)
        .join(Order, OrderItem.order_id == Order.id)
        .join(Restaurant, Order.restaurant_id == Restaurant.id)
        .where(Order.user_id == user.id, Order.cancelled_at.is_(None))
        .group_by(OrderItem.dish_id, OrderItem.name, Restaurant.name)
        .order_by(times.desc(), func.max(Order.placed_at).desc())
        .limit(3)
    )
    return [
        f"{dish} from {restaurant} ({dish_id}, ordered {count}x)"
        for dish_id, dish, restaurant, count in rows
    ]


def track_order(session: Session, user: User, order_id: str) -> OrderOut:
    return describe_order(_find_order(session, user, order_id))


def cancel_order(session: Session, user: User, order_id: str) -> OrderOut:
    order = _find_order(session, user, order_id)
    status = status_at(order.placed_at, order.cancelled_at, utc_now())
    if status not in CANCELLABLE:
        raise AppError(ErrorCode.CANNOT_CANCEL, f"The order is {status}, too late to cancel.")
    order.cancelled_at = utc_now()
    session.commit()
    return describe_order(order)
