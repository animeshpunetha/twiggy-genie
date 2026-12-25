"""Entry point: creates the FastAPI application."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api import accounts, chat, commerce
from app.api.errors import handle_app_error
from app.config import REPO_ROOT
from app.db.seed import prepare_database
from app.errors import AppError
from app.mcp.server import mcp, mcp_app


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    prepare_database()
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="Twiggy Genie", lifespan=lifespan)
app.add_exception_handler(AppError, handle_app_error)
app.include_router(accounts.router)
app.include_router(commerce.router)
app.include_router(chat.router)
app.add_route("/mcp", mcp_app)


@app.get("/health")
def health() -> dict[str, str]:
    """Lets Render (and us) check that the server is up."""
    return {"status": "ok"}


# The built website. Added last, so it only gets the paths that nothing above has claimed.
website = REPO_ROOT / "frontend" / "dist"
if website.is_dir():
    app.mount("/", StaticFiles(directory=website, html=True))
