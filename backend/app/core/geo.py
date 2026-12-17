"""PostGIS helpers. All geometries are WGS84 (SRID 4326); distance math uses geography (metres)."""

from __future__ import annotations

from sqlalchemy import ColumnElement, func

from app.core.errors import ApiError, FieldError

MAX_RADIUS_M = 50_000
MAX_BBOX_DEG2 = 4.0  # ~ 220 km x 220 km at the equator


def point(lat: float, lon: float) -> ColumnElement:
    return func.geography(func.ST_SetSRID(func.ST_MakePoint(lon, lat), 4326))


def within_radius(col: ColumnElement, lat: float, lon: float, radius_m: float) -> ColumnElement[bool]:
    return func.ST_DWithin(col, point(lat, lon), radius_m)


def distance_m(col: ColumnElement, lat: float, lon: float) -> ColumnElement[float]:
    return func.ST_Distance(col, point(lat, lon))


def bbox_envelope(min_lon: float, min_lat: float, max_lon: float, max_lat: float) -> ColumnElement:
    return func.geography(func.ST_MakeEnvelope(min_lon, min_lat, max_lon, max_lat, 4326))


def validate_radius(radius_m: int) -> None:
    if not 50 <= radius_m <= MAX_RADIUS_M:
        raise ApiError(
            422,
            "validation_failed",
            "radius_m out of range.",
            [
                FieldError(
                    field="radius_m", code="out_of_range", message=f"radius_m must be between 50 and {MAX_RADIUS_M}"
                )
            ],
        )


def parse_bbox(bbox: str) -> tuple[float, float, float, float]:
    """`min_lon,min_lat,max_lon,max_lat` (antimeridian-crossing boxes are not supported)."""
    try:
        parts = [float(p) for p in bbox.split(",")]
        if len(parts) != 4:
            raise ValueError
    except ValueError as exc:
        raise _bbox_err("bbox must be 'min_lon,min_lat,max_lon,max_lat'") from exc
    min_lon, min_lat, max_lon, max_lat = parts
    if not (-180 <= min_lon < max_lon <= 180 and -90 <= min_lat < max_lat <= 90):
        raise _bbox_err("bbox coordinates out of range or inverted")
    if (max_lon - min_lon) * (max_lat - min_lat) > MAX_BBOX_DEG2:
        raise _bbox_err("bbox area too large")
    return min_lon, min_lat, max_lon, max_lat


def _bbox_err(msg: str) -> ApiError:
    return ApiError(422, "validation_failed", msg, [FieldError(field="bbox", code="invalid_bbox", message=msg)])


def snap(lat: float, lon: float, decimals: int = 3) -> tuple[float, float]:
    """Coarsen a coordinate (3 decimals ~ 110 m) before storing anything location-derived."""
    return round(lat, decimals), round(lon, decimals)


def lat_expr(col: ColumnElement) -> ColumnElement[float]:
    return func.ST_Y(func.geometry(col))


def lon_expr(col: ColumnElement) -> ColumnElement[float]:
    return func.ST_X(func.geometry(col))
