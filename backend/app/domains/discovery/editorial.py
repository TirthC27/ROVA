"""Editorial field protection: the contract between the editorial import and every catalogue refresh write path.

`destinations.editorial_fields` names the fields editorial content owns. A refresh path must keep the stored value of
a protected field and may keep updating every other field. A protected field stays protected when its value is empty
(an explicit clear), so cleared hours are not refilled from OpenStreetMap.

- `crowd_contribution_eligible` only gets more restrictive: protected means `stored AND incoming`.
- `photos` covers no column: a refresh path must not add photos to such a destination.
- `location` does not cover `boundary`; mapped boundaries keep refreshing.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from sqlalchemy import ColumnElement, and_, any_, case, literal

from app.domains.discovery.models import Destination

# Protectable field -> the destinations columns it owns.
FIELD_COLUMNS: dict[str, tuple[str, ...]] = {
    "name": ("name",),
    "category": ("category",),
    "description": ("description", "description_source_id"),
    "location": ("location",),
    "opening_hours": ("opening_hours", "hours_source_id", "hours_verified_at"),
    "alt_names": ("alt_names",),
    "locality": ("locality",),
    "admin_region": ("admin_region",),
    "timezone": ("timezone",),
    "crowd_contribution_eligible": ("crowd_contribution_eligible",),
    "photos": (),
}
PROTECTABLE_FIELDS = frozenset(FIELD_COLUMNS)
_COLUMN_FIELD = {column: field for field, columns in FIELD_COLUMNS.items() for column in columns}


def merge_fields(current: Iterable[str] | None, add: Iterable[str] = ()) -> list[str]:
    """The new `editorial_fields` value: sorted, without duplicates. Unknown names are an error."""
    fields = set(current or ()) | set(add)
    if unknown := fields - PROTECTABLE_FIELDS:
        raise ValueError(f"unknown editorial fields: {', '.join(sorted(unknown))}")
    return sorted(fields)


def keep_sql(column: str, incoming: str, current: str = "d") -> str:
    """SQL value for `column` in a refresh UPDATE: the stored value when protected, else `incoming`.
    `column`, `incoming` and `current` are code constants, never input. An unknown column is a KeyError."""
    field = _COLUMN_FIELD[column]
    keep = f"{current}.{column}"
    if column == "crowd_contribution_eligible":
        keep = f"{keep} AND ({incoming})"
    return f"CASE WHEN '{field}' = ANY({current}.editorial_fields) THEN {keep} ELSE {incoming} END"


def keep_expr(column: str, incoming: Any) -> ColumnElement[Any]:
    """`keep_sql` for SQLAlchemy `on_conflict_do_update(set_=...)` and `update().values(...)` on `Destination`."""
    field = _COLUMN_FIELD[column]
    stored = Destination.__table__.c[column]
    is_expression = isinstance(incoming, ColumnElement) or hasattr(incoming, "__clause_element__")
    value = incoming if is_expression else literal(incoming, type_=stored.type)
    keep = and_(stored, value) if column == "crowd_contribution_eligible" else stored
    return case((literal(field) == any_(Destination.__table__.c.editorial_fields), keep), else_=value)
