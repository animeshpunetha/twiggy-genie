"""Database tables."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    TypeDecorator,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def new_id() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime:
    return datetime.now(UTC)


class UtcDateTime(TypeDecorator):
    """Always returns timezone-aware UTC. SQLite (used in tests) forgets the timezone."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_result_value(self, value: datetime | None, dialect) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    # Empty for eval users: they get a token directly and can never log in.
    password_hash: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)

    profile: Mapped["Profile"] = relationship(back_populates="user")


class Profile(Base):
    __tablename__ = "profiles"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    address: Mapped[str]
    city: Mapped[str]
    lat: Mapped[float]
    lng: Mapped[float]
    diet: Mapped[str]
    allergens: Mapped[list[str]] = mapped_column(JSON)
    default_budget: Mapped[int | None]

    user: Mapped[User] = relationship(back_populates="profile")


class Restaurant(Base):
    __tablename__ = "restaurants"

    id: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str]
    city: Mapped[str] = mapped_column(index=True)
    cuisine: Mapped[str]
    # Untrusted text: some descriptions contain prompt injections. Never send to an LLM.
    description: Mapped[str]
    lat: Mapped[float]
    lng: Mapped[float]
    rating: Mapped[float]
    open_hours: Mapped[str]
    is_open: Mapped[bool]
    price_band: Mapped[int]

    dishes: Mapped[list["Dish"]] = relationship(back_populates="restaurant", order_by="Dish.id")


class Dish(Base):
    __tablename__ = "dishes"

    id: Mapped[str] = mapped_column(String(10), primary_key=True)
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    name: Mapped[str]
    veg_type: Mapped[str]
    jain_friendly: Mapped[bool]
    spice_level: Mapped[int]
    allergens: Mapped[list[str]] = mapped_column(JSON)
    price: Mapped[int]
    prep_minutes: Mapped[int]
    rating: Mapped[float]

    restaurant: Mapped[Restaurant] = relationship(back_populates="dishes")


class Cart(Base):
    """One per user, created at sign-up. Its row is locked while the cart is in use."""

    __tablename__ = "carts"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    restaurant_id: Mapped[str | None] = mapped_column(ForeignKey("restaurants.id"))

    restaurant: Mapped[Restaurant | None] = relationship()
    items: Mapped[list["CartItem"]] = relationship(
        cascade="all, delete-orphan", order_by="CartItem.dish_id"
    )


class CartItem(Base):
    __tablename__ = "cart_items"
    __table_args__ = (CheckConstraint("quantity > 0"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("carts.user_id"), primary_key=True)
    dish_id: Mapped[str] = mapped_column(ForeignKey("dishes.id"), primary_key=True)
    quantity: Mapped[int]

    dish: Mapped[Dish] = relationship()


class Confirmation(Base):
    """Proof that the user was shown this exact cart. Needed to place an order."""

    __tablename__ = "confirmations"

    id: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    cart_hash: Mapped[str]
    # True only for the second id, issued after a high-value or over-budget warning.
    reconfirmed: Mapped[bool]
    expires_at: Mapped[datetime] = mapped_column(UtcDateTime)
    used_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"))
    delivery_address: Mapped[str]
    total: Mapped[int]
    eta_minutes: Mapped[int]
    placed_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)
    cancelled_at: Mapped[datetime | None] = mapped_column(UtcDateTime)

    restaurant: Mapped[Restaurant] = relationship()
    items: Mapped[list["OrderItem"]] = relationship(order_by="OrderItem.dish_id")


class OrderItem(Base):
    """Name and price are copied, so later menu changes don't rewrite old orders."""

    __tablename__ = "order_items"

    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"), primary_key=True)
    dish_id: Mapped[str] = mapped_column(ForeignKey("dishes.id"), primary_key=True)
    name: Mapped[str]
    unit_price: Mapped[int]
    quantity: Mapped[int]


class ChatMessage(Base):
    """One step of a Genie chat: a user message, an AI reply or tool results."""

    __tablename__ = "chat_messages"
    __table_args__ = (Index("ix_chat_messages_conversation", "user_id", "conversation_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    conversation_id: Mapped[str] = mapped_column(String(36))
    content: Mapped[str]  # JSON in the format the LLM uses, so it can be sent back unchanged
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)
