from fastapi import APIRouter, Depends

from app.api.deps import SessionDep, UserDep
from app.api.rate_limit import RateLimit
from app.schemas import EvalTokenIn, LoginIn, ProfileIn, ProfileOut, SignupIn, TokenOut
from app.services import accounts

router = APIRouter(prefix="/api", tags=["accounts"])


@router.post("/auth/signup", dependencies=[Depends(RateLimit(20))])
def sign_up(data: SignupIn, session: SessionDep) -> TokenOut:
    return TokenOut(token=accounts.create_token(accounts.sign_up(session, data)))


@router.post("/auth/login", dependencies=[Depends(RateLimit(20))])
def log_in(data: LoginIn, session: SessionDep) -> TokenOut:
    return TokenOut(token=accounts.create_token(accounts.log_in(session, data)))


@router.post("/eval/token", dependencies=[Depends(RateLimit(120))])
def create_eval_token(data: EvalTokenIn, session: SessionDep) -> TokenOut:
    """Required by the brief: creates a fresh user with this profile for automated tests."""
    return TokenOut(token=accounts.create_token(accounts.create_eval_user(session, data)))


@router.get("/profile")
def get_profile(user: UserDep) -> ProfileOut:
    return accounts.describe_profile(user.profile)


@router.put("/profile")
def update_profile(data: ProfileIn, session: SessionDep, user: UserDep) -> ProfileOut:
    return accounts.update_profile(session, user, data)
