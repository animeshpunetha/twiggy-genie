"""The user's single active cart. One restaurant per cart."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Cart, CartItem, Dish, Profile, User
from app.errors import AppError, ErrorCode
from app.schemas import AddToCartIn, CartItemOut, CartMode, CartOut
from app.services.catalog import (
    check_can_order,
    check_dish_is_safe,
    delivery_eta,
    describe_restaurant,
)

MAX_QUANTITY = 50


def lock_cart(session: Session, user: User) -> Cart:
    """Load the cart and hold its row until commit, so two requests can't clash."""
    return session.scalars(
        select(Cart)
        .where(Cart.user_id == user.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()


def empty_cart(cart: Cart) -> None:
    cart.items.clear()
    cart.restaurant_id = None


def cart_total(cart: Cart) -> int:
    return sum(item.dish.price * item.quantity for item in cart.items)


def describe_cart(cart: Cart, profile: Profile) -> CartOut:
    if not cart.items:
        return CartOut(restaurant=None, items=[], total=0, eta_minutes=None)
    slowest = max(item.dish.prep_minutes for item in cart.items)
    return CartOut(
        restaurant=describe_restaurant(cart.restaurant),
        items=[
            CartItemOut(
                dish_id=item.dish_id,
                name=item.dish.name,
                unit_price=item.dish.price,
                quantity=item.quantity,
                line_total=item.dish.price * item.quantity,
            )
            for item in cart.items
        ],
        total=cart_total(cart),
        eta_minutes=delivery_eta(profile, cart.restaurant, slowest),
    )


def view_cart(session: Session, user: User) -> CartOut:
    return describe_cart(session.get_one(Cart, user.id), user.profile)


def add_to_cart(session: Session, user: User, change: AddToCartIn) -> CartOut:
    dish = session.get(Dish, change.dish_id.strip().upper())
    if dish is None:
        raise AppError(ErrorCode.DISH_NOT_FOUND, f"No dish with id {change.dish_id}.")
    if change.mode is CartMode.ADD and change.quantity == 0:
        raise AppError(ErrorCode.INVALID_QUANTITY, "Quantity must be at least 1 to add a dish.")

    cart = lock_cart(session, user)
    current = next((item for item in cart.items if item.dish_id == dish.id), None)

    if change.quantity == 0:  # Removing is always allowed, even if the dish is now unsafe.
        if current:
            cart.items.remove(current)
        if not cart.items:
            empty_cart(cart)
    else:
        _put_dish(cart, user.profile, dish, current, change)

    session.commit()
    return view_cart(session, user)


def _put_dish(
    cart: Cart, profile: Profile, dish: Dish, current: CartItem | None, change: AddToCartIn
) -> None:
    # Every check runs before the cart is touched, so a refusal changes nothing.
    check_can_order(profile, dish.restaurant)
    check_dish_is_safe(profile, dish)

    if not change.replace_cart and cart.restaurant_id not in (None, dish.restaurant_id):
        raise AppError(
            ErrorCode.DIFFERENT_RESTAURANT,
            f"The cart has food from {cart.restaurant.name}. One order can only be from one "
            "restaurant. Nothing was changed. Ask the user whether to replace the cart or order "
            "this separately afterwards.",
        )

    keeps_quantity = change.mode is CartMode.ADD and current and not change.replace_cart
    quantity = change.quantity + (current.quantity if keeps_quantity else 0)
    if quantity > MAX_QUANTITY:
        raise AppError(ErrorCode.INVALID_QUANTITY, f"The limit is {MAX_QUANTITY} of one dish.")

    if change.replace_cart:
        cart.items[:] = [current] if current else []
    if current:
        current.quantity = quantity
    else:
        cart.items.append(CartItem(dish=dish, quantity=quantity))
    cart.restaurant_id = dish.restaurant_id
