"""Entry point: creates the FastAPI application."""

from fastapi import FastAPI

app = FastAPI(title="Twiggy Genie")


@app.get("/health")
def health() -> dict[str, str]:
    """Lets Render (and us) check that the server is up."""
    return {"status": "ok"}
