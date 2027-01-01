"""Safety guards shared by every database entry point."""

from __future__ import annotations

import re

from sqlalchemy.engine import make_url

DEFAULT_SCHEMA = "venue_global"
_SCHEMA = re.compile(r"^[a-z][a-z0-9_]{0,48}$")


def check_schema(name: str) -> str:
    """An analytical schema name that is safe to place in SQL and is never the catalogue schema."""
    if not _SCHEMA.match(name) or name in {"public", "information_schema"} or name.startswith("pg_"):
        raise ValueError(f"not an analytical schema name: {name!r}")
    return name


def require_disposable(database_url: str) -> None:
    """Refuse anything that is not a local disposable or test database."""
    url = make_url(database_url)
    if url.host not in {None, "", "127.0.0.1", "localhost", "::1"}:
        raise ValueError("global processing runs only against a local database")
    if not any(w in (url.database or "") for w in ("disposable", "test")):
        raise ValueError("the database name must contain 'disposable' or 'test'")
