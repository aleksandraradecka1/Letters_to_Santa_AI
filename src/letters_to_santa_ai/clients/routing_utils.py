"""Measure great-circle distances and shape Santa's sleigh arcs."""

import logging
import math
from collections.abc import Sequence

from letters_to_santa_ai.schemas import GeoCoord

LOGGER = logging.getLogger(__name__)

Vector = tuple[float, float, float]


def haversine_km(
    start: GeoCoord, end: GeoCoord, earth_radius_km: float
) -> float:
    """Measure the great-circle distance between two coordinates in kilometres."""
    start_latitude = math.radians(start.latitude)
    end_latitude = math.radians(end.latitude)
    latitude_span = end_latitude - start_latitude
    longitude_span = math.radians(end.longitude - start.longitude)
    haversine = math.sin(latitude_span / 2) ** 2 + (
        math.cos(start_latitude)
        * math.cos(end_latitude)
        * math.sin(longitude_span / 2) ** 2
    )
    return 2 * earth_radius_km * math.asin(math.sqrt(haversine))


def route_cache_key(base: GeoCoord, stops: Sequence[GeoCoord]) -> str:
    """Build a stable cache key from the base and its ordered stops."""
    points = (base, *stops)
    return "|".join(
        f"{point.latitude:.6f},{point.longitude:.6f}" for point in points
    )


def densify_arc(start: GeoCoord, end: GeoCoord, vertices: int) -> list[list[float]]:
    """Sample a great-circle arc into [longitude, latitude] points."""
    count = max(vertices, 2)
    points: list[list[float]] = [[start.longitude, start.latitude]]
    if count > 2:
        start_vector = _to_unit_vector(start)
        end_vector = _to_unit_vector(end)
        angle = _arc_angle(start_vector, end_vector)
        for index in range(1, count - 1):
            fraction = index / (count - 1)
            vector = _interpolate(start_vector, end_vector, angle, fraction)
            latitude, longitude = _to_degrees(vector)
            points.append([longitude, latitude])
    points.append([end.longitude, end.latitude])
    return points


def optimize_sleigh_order(
    base: GeoCoord, stops: Sequence[GeoCoord], earth_radius_km: float
) -> tuple[int, ...]:
    """Order stops by repeatedly visiting the nearest remaining stop."""
    remaining = list(range(len(stops)))
    order: list[int] = []
    current = base
    while remaining:
        nearest = min(
            remaining,
            key=lambda index: haversine_km(
                current, stops[index], earth_radius_km
            ),
        )
        order.append(nearest)
        current = stops[nearest]
        remaining.remove(nearest)
    return tuple(order)


def build_sleigh_geometry(
    base: GeoCoord, stops: Sequence[GeoCoord], vertices: int
) -> dict[str, object]:
    """Build a MultiLineString of densified arcs through the ordered stops."""
    legs = [base, *stops]
    coordinates = [
        densify_arc(legs[index], legs[index + 1], vertices)
        for index in range(len(legs) - 1)
    ]
    return {"type": "MultiLineString", "coordinates": coordinates}


def _to_unit_vector(coord: GeoCoord) -> Vector:
    """Convert a coordinate into a unit vector on the sphere."""
    latitude = math.radians(coord.latitude)
    longitude = math.radians(coord.longitude)
    return (
        math.cos(latitude) * math.cos(longitude),
        math.cos(latitude) * math.sin(longitude),
        math.sin(latitude),
    )


def _arc_angle(start: Vector, end: Vector) -> float:
    """Measure the central angle between two unit vectors in radians."""
    dot = start[0] * end[0] + start[1] * end[1] + start[2] * end[2]
    return math.acos(max(-1.0, min(1.0, dot)))


def _interpolate(
    start: Vector, end: Vector, angle: float, fraction: float
) -> Vector:
    """Interpolate between two unit vectors along the great circle."""
    if angle == 0.0:
        return start
    sin_angle = math.sin(angle)
    start_weight = math.sin((1.0 - fraction) * angle) / sin_angle
    end_weight = math.sin(fraction * angle) / sin_angle
    return (
        start_weight * start[0] + end_weight * end[0],
        start_weight * start[1] + end_weight * end[1],
        start_weight * start[2] + end_weight * end[2],
    )


def _to_degrees(vector: Vector) -> tuple[float, float]:
    """Convert a unit vector into latitude and longitude degrees."""
    latitude = math.degrees(math.asin(max(-1.0, min(1.0, vector[2]))))
    longitude = math.degrees(math.atan2(vector[1], vector[0]))
    return latitude, longitude
