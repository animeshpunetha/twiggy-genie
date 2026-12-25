"""Preview and place. The only code that can create an order."""

import hashlib
import json
import secrets
from datetime import timedelta

from sqlalchemy.orm import Session

from app.db.models import Cart, Confirmation, Order, OrderItem, Profile, User, utc_now
from app.domain.safety import allergen_warnings
from app.errors import AppError, ErrorCode
from app.schemas import PlaceOrderOut, PlaceOrderResult, PreviewIn, PreviewOut
from app.services.cart import cart_total, describe_cart, empty_cart, lock_cart
from app.services.catalog import check_can_order, check_dish_is_safe
from app.services.orders import describe_order

CONFIRMATION_LIFETIME = timedelta(minutes=10)
HIGH_VALUE_LIMIT = 2000


def _check_cart(cart: Cart, profile: Profile) -> None:
    """Repeat the cart rules: the profile or restaurant may have changed since adding."""
    if not cart.items:
        raise AppError(ErrorCode.CART_EMPTY, "The cart is empty.")
    check_can_order(profile, cart.restaurant)
    for item in cart.items:
        check_dish_is_safe(profile, item.dish)


def _hash_cart(cart: Cart, profile: Profile) -> str:
    """Fingerprint of what the user agreed to: dishes, quantities, prices and address."""
    lines = sorted((item.dish_id, item.quantity, item.dish.price) for item in cart.items)
    return hashlib.sha256(json.dumps([lines, profile.address]).encode()).hexdigest()


def _cost_warnings(total: int, budget: int | None) -> list[str]:
    """Any warning here means the user must confirm twice."""
    warnings = []
    if total > HIGH_VALUE_LIMIT:
        warnings.append(f"The total is ₹{total}, above ₹{HIGH_VALUE_LIMIT}.")
    if budget is not None and total > budget:
        warnings.append(f"The total is ₹{total}, above the user's budget of ₹{budget}.")
    return warnings


def _issue_confirmation(
    session: Session, user: User, cart: Cart, *, reconfirmed: bool
) -> Confirmation:
    confirmation = Confirmation(
        id=secrets.token_urlsafe(24),
        user_id=user.id,
        cart_hash=_hash_cart(cart, user.profile),
        reconfirmed=reconfirmed,
        expires_at=utc_now() + CONFIRMATION_LIFETIME,
    )
    session.add(confirmation)
    return confirmation


def preview_order(session: Session, user: User, request: PreviewIn) -> PreviewOut:
    cart = lock_cart(session, user)
    _check_cart(cart, user.profile)

    total = cart_total(cart)
    if request.max_total is not None and total > request.max_total:
        raise AppError(
            ErrorCode.TOTAL_ABOVE_LIMIT,
            f"The cart costs ₹{total}, above the limit of ₹{request.max_total}.",
        )

    cost_warnings = _cost_warnings(total, user.profile.default_budget)
    confirmation = _issue_confirmation(session, user, cart, reconfirmed=False)
    preview = PreviewOut(
        confirmation_id=confirmation.id,
        expires_at=confirmation.expires_at,
        cart=describe_cart(cart, user.profile),
        delivery_address=user.profile.address,
        warnings=cost_warnings + allergen_warnings(user.profile.allergens),
        requires_reconfirmation=bool(cost_warnings),
    )
    session.commit()
    return preview


def _check_confirmation(session: Session, user: User, confirmation_id: str) -> Confirmation:
    confirmation = session.get(Confirmation, confirmation_id)
    # Same answer for "doesn't exist" and "someone else's", so ids can't be probed.
    if confirmation is None or confirmation.user_id != user.id:
        raise AppError(
            ErrorCode.CONFIRMATION_INVALID, "Unknown confirmation id. Preview the order first."
        )
    if confirmation.used_at is not None:
        raise AppError(ErrorCode.CONFIRMATION_USED, "This confirmation id was already used.")
    if confirmation.expires_at <= utc_now():
        raise AppError(
            ErrorCode.CONFIRMATION_EXPIRED, "The confirmation expired. Preview the order again."
        )
    return confirmation


def place_order(session: Session, user: User, confirmation_id: str) -> PlaceOrderOut:
    # The lock comes first: a second identical request waits here, then finds the id used.
    cart = lock_cart(session, user)
    confirmation = _check_confirmation(session, user, confirmation_id)
    _check_cart(cart, user.profile)
    if confirmation.cart_hash != _hash_cart(cart, user.profile):
        raise AppError(
            ErrorCode.CART_CHANGED, "The cart or address changed. Preview the order again."
        )

    confirmation.used_at = utc_now()
    cost_warnings = _cost_warnings(cart_total(cart), user.profile.default_budget)

    if cost_warnings and not confirmation.reconfirmed:
        second = _issue_confirmation(session, user, cart, reconfirmed=True)
        session.commit()
        return PlaceOrderOut(
            result=PlaceOrderResult.RECONFIRMATION_REQUIRED,
            message=" ".join(cost_warnings)
            + " NOT ordered yet. Ask the user again, then use the new confirmation id.",
            confirmation_id=second.id,
        )

    order = _create_order(session, user, cart)
    session.commit()
    return PlaceOrderOut(
        result=PlaceOrderResult.PLACED, message="Order placed.", order=describe_order(order)
    )


def _create_order(session: Session, user: User, cart: Cart) -> Order:
    order = Order(
        user_id=user.id,
        restaurant=cart.restaurant,
        delivery_address=user.profile.address,
        total=cart_total(cart),
        eta_minutes=describe_cart(cart, user.profile).eta_minutes,
        items=[
            OrderItem(
                dish_id=item.dish_id,
                name=item.dish.name,
                unit_price=item.dish.price,
                quantity=item.quantity,
            )
            for item in cart.items
        ],
    )
    session.add(order)
    empty_cart(cart)
    return order
