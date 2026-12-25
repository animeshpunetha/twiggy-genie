"""Creates the tables and loads the dataset. Safe to run many times."""

import json
from pathlib import Path

from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from app.db.models import Base, Dish, Restaurant
from app.db.session import SessionLocal, engine

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def load_rows(filename: str) -> list[dict]:
    return json.loads((DATA_DIR / filename).read_text(encoding="utf-8"))


def seed_catalog(session: Session) -> None:
    if session.scalar(select(Restaurant.id).limit(1)):
        return
    # One transaction: either the whole catalogue is loaded or none of it.
    session.execute(insert(Restaurant), load_rows("restaurants.json"))
    session.execute(insert(Dish), load_rows("dishes.json"))
    session.commit()


def prepare_database() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as session:
        seed_catalog(session)


if __name__ == "__main__":
    prepare_database()
