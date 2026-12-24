"""Dipendenze condivise degli endpoint."""

from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy.orm import Session, sessionmaker

from running_coach import config
from running_coach.db.session import session_factory


@lru_cache(maxsize=4)
def _factory(url: str) -> sessionmaker[Session]:
    return session_factory(url)


def get_session() -> Iterator[Session]:
    with _factory(config.database_url())() as session:
        yield session
