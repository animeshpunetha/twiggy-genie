"""Sign-up, login, tokens and profiles."""

from datetime import timedelta

import jwt
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.db.models import Cart, Profile, User, new_id, utc_now
from app.domain.eta import CITY_CENTRES
from app.domain.safety import allergen_warnings
from app.errors import AppError, ErrorCode
from app.schemas import EvalTokenIn, LoginIn, ProfileIn, ProfileOut, SignupIn

TOKEN_LIFETIME = timedelta(days=30)
JWT_ALGORITHM = "HS256"

password_hasher = PasswordHash.recommended()
# Checked when the email is unknown, so both failures take the same time.
DUMMY_HASH = password_hasher.hash("not-a-real-password")


def create_token(user: User) -> str:
    claims = {"sub": user.id, "exp": utc_now() + TOKEN_LIFETIME}
    return jwt.encode(claims, settings.jwt_secret, algorithm=JWT_ALGORITHM)


def get_user_by_token(session: Session, token: str) -> User:
    invalid = AppError(ErrorCode.INVALID_TOKEN, "The token is missing, invalid or expired.")
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
    except jwt.InvalidTokenError:
        raise invalid from None
    user = session.get(User, claims["sub"])
    if user is None:
        raise invalid
    return user


def _apply_profile(profile: Profile, data: ProfileIn) -> None:
    profile.city = data.city
    profile.diet = data.diet
    profile.address = data.address or f"{data.city} city centre"
    profile.allergens = data.allergens
    profile.default_budget = data.default_budget
    # We have no geocoding service, so every address uses its city's centre.
    profile.lat, profile.lng = CITY_CENTRES[data.city]


def _create_user(session: Session, email: str, password_hash: str | None, data: ProfileIn) -> User:
    user = User(id=new_id(), email=email, password_hash=password_hash, profile=Profile())
    _apply_profile(user.profile, data)
    session.add(user)
    session.flush()
    session.add(Cart(user_id=user.id))
    session.commit()
    return user


def sign_up(session: Session, data: SignupIn) -> User:
    password_hash = password_hasher.hash(data.password)
    try:
        return _create_user(session, data.email.lower(), password_hash, data.profile)
    except IntegrityError:
        session.rollback()
        raise AppError(ErrorCode.EMAIL_TAKEN, "This email already has an account.") from None


def log_in(session: Session, data: LoginIn) -> User:
    user = session.scalar(select(User).where(User.email == data.email.lower()))
    stored_hash = user.password_hash if user and user.password_hash else DUMMY_HASH
    password_ok = password_hasher.verify(data.password, stored_hash)
    if user is None or user.password_hash is None or not password_ok:
        raise AppError(ErrorCode.INVALID_CREDENTIALS, "Wrong email or password.")
    return user


def create_eval_user(session: Session, data: EvalTokenIn) -> User:
    """A fresh user for automated tests. It has no password, so nobody can log in as it."""
    profile = ProfileIn(
        city=data.city, diet=data.diet, allergens=data.allergens, default_budget=data.budget
    )
    return _create_user(session, f"eval-{new_id()}@eval.invalid", None, profile)


def update_profile(session: Session, user: User, data: ProfileIn) -> ProfileOut:
    _apply_profile(user.profile, data)
    session.commit()
    return describe_profile(user.profile)


def describe_profile(profile: Profile) -> ProfileOut:
    return ProfileOut(
        city=profile.city,
        diet=profile.diet,
        address=profile.address,
        allergens=profile.allergens,
        default_budget=profile.default_budget,
        warnings=allergen_warnings(profile.allergens),
    )
