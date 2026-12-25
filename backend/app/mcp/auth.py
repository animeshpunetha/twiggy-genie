"""Who is calling an MCP tool? The same login token as the HTTP API, sent as a bearer token."""

from collections.abc import Iterator
from contextlib import contextmanager

from anyio.to_thread import run_sync
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.mcpserver.exceptions import ToolError
from sqlalchemy.orm import Session

from app.db.models import User
from app.db.session import SessionLocal
from app.errors import AppError
from app.services.accounts import get_user_by_token


def _find_user_id(token: str) -> str | None:
    with SessionLocal() as session:
        try:
            return get_user_by_token(session, token).id
        except AppError:
            return None


class UserTokenVerifier(TokenVerifier):
    """The SDK calls this before every request, and answers 401 when it returns None."""

    async def verify_token(self, token: str) -> AccessToken | None:
        # The database call blocks, so it runs in a thread and other requests keep moving.
        user_id = await run_sync(_find_user_id, token)
        if user_id is None:
            return None
        return AccessToken(token=token, client_id="twiggy-user", scopes=[], subject=user_id)


@contextmanager
def signed_in() -> Iterator[tuple[Session, User]]:
    """Give a tool its database session and user, and report business errors to the AI."""
    with SessionLocal() as session:
        user = session.get_one(User, get_access_token().subject)
        try:
            yield session, user
        except AppError as error:
            raise ToolError(f"{error.code}: {error.message}") from error
