"""Test setup. Uses a throwaway SQLite file, so tests never touch the Neon database.

To run on Postgres instead, set TEST_DATABASE_URL to an empty Postgres database.
"""

import os
import tempfile
from pathlib import Path

# Must be set before any app module is imported.
sqlite_file = Path(tempfile.mkdtemp()) / "test.db"
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{sqlite_file}"
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-for-hs256"
os.environ["GEMINI_API_KEY"] = ""  # tests must never call the real model

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402


class Shopper:
    """A logged-in test user."""

    def __init__(self, client: TestClient, token: str):
        self.client = client
        self.headers = {"Authorization": f"Bearer {token}"}

    def get(self, path: str, **params):
        return self.client.get(f"/api{path}", headers=self.headers, params=params)

    def post(self, path: str, body: dict | None = None):
        return self.client.post(f"/api{path}", headers=self.headers, json=body or {})

    def put(self, path: str, body: dict):
        return self.client.put(f"/api{path}", headers=self.headers, json=body)

    def add(self, dish_id: str, quantity: int = 1, **options):
        return self.post("/cart/items", {"dish_id": dish_id, "quantity": quantity, **options})

    def preview(self, **options) -> dict:
        response = self.post("/orders/preview", options)
        assert response.status_code == 200, response.text
        return response.json()

    def place(self, confirmation_id: str):
        return self.post("/orders", {"confirmation_id": confirmation_id})


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:  # "with" runs startup, which seeds the database
        yield test_client


@pytest.fixture
def new_shopper(client):
    """Creates a fresh user the same way the graders do."""

    def create(diet="nonveg", allergens=(), city="Bengaluru", budget=None) -> Shopper:
        body = {"diet": diet, "allergens": list(allergens), "city": city, "budget": budget}
        response = client.post("/api/eval/token", json=body)
        assert response.status_code == 200, response.text
        return Shopper(client, response.json()["token"])

    return create


@pytest.fixture
def session():
    with SessionLocal() as db_session:
        yield db_session


def error_code(response) -> str:
    return response.json()["error"]["code"]
