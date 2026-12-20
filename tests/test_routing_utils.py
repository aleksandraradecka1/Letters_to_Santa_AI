"""Test the great-circle geometry helpers that build Santa's route."""

import pytest

from letters_to_santa_ai.clients.routing_utils import (
    build_sleigh_geometry,
    densify_arc,
    haversine_km,
    optimize_sleigh_order,
)
from letters_to_santa_ai.schemas import GeoCoord

EARTH_RADIUS_KM = 6371.0088


def _coord(latitude: float, longitude: float) -> GeoCoord:
    """Build a coordinate from decimal degrees."""
    return GeoCoord(latitude=latitude, longitude=longitude)


def test_haversine_measures_no_distance_between_a_point_and_itself() -> None:
    """Measure no distance between a point and itself."""
    distance = haversine_km(_coord(10.0, 20.0), _coord(10.0, 20.0), EARTH_RADIUS_KM)
    assert distance == 0.0


def test_haversine_measures_one_degree_of_longitude_on_the_equator() -> None:
    """Measure one equatorial degree as pi times the radius over 180."""
    distance = haversine_km(_coord(0.0, 0.0), _coord(0.0, 1.0), EARTH_RADIUS_KM)
    assert distance == pytest.approx(111.195, abs=0.01)


def test_haversine_measures_half_the_equator_as_the_antipode() -> None:
    """Measure the antipodal distance as pi times the radius."""
    distance = haversine_km(_coord(0.0, 0.0), _coord(0.0, 180.0), EARTH_RADIUS_KM)
    assert distance == pytest.approx(3.141592653589793 * EARTH_RADIUS_KM, rel=1e-6)


def test_densify_arc_returns_the_requested_points_including_endpoints() -> None:
    """Return the requested number of points from start to end inclusive."""
    points = densify_arc(_coord(0.0, 0.0), _coord(0.0, 90.0), 4)
    assert len(points) == 4
    assert points[0] == [0.0, 0.0]
    assert points[-1] == [90.0, 0.0]


def test_densify_arc_spreads_points_evenly_along_the_great_circle() -> None:
    """Place intermediate points evenly along the equatorial arc."""
    points = densify_arc(_coord(0.0, 0.0), _coord(0.0, 90.0), 4)
    assert points[1] == pytest.approx([30.0, 0.0], abs=1e-6)
    assert points[2] == pytest.approx([60.0, 0.0], abs=1e-6)


def test_densify_arc_never_returns_fewer_than_two_points() -> None:
    """Clamp a tiny vertex count to the two endpoints."""
    points = densify_arc(_coord(0.0, 0.0), _coord(0.0, 90.0), 1)
    assert points == [[0.0, 0.0], [90.0, 0.0]]


def test_optimize_order_visits_the_nearest_stop_first() -> None:
    """Order stops by nearest neighbour from the base."""
    base = _coord(0.0, 0.0)
    stops = [_coord(0.0, 10.0), _coord(0.0, 1.0), _coord(0.0, 5.0)]
    assert optimize_sleigh_order(base, stops, EARTH_RADIUS_KM) == (1, 2, 0)


def test_optimize_order_is_empty_without_stops() -> None:
    """Return no order when there are no stops."""
    assert optimize_sleigh_order(_coord(0.0, 0.0), [], EARTH_RADIUS_KM) == ()


def test_build_sleigh_geometry_connects_base_and_stops_in_order() -> None:
    """Build one densified arc per leg from the base through the stops."""
    base = _coord(0.0, 0.0)
    stops = [_coord(0.0, 30.0), _coord(0.0, 60.0)]
    geometry = build_sleigh_geometry(base, stops, 3)
    assert geometry["type"] == "MultiLineString"
    lines = geometry["coordinates"]
    assert isinstance(lines, list)
    assert len(lines) == 2
    assert lines[0][0] == [0.0, 0.0]
    assert lines[0][-1] == [30.0, 0.0]
    assert lines[1][0] == [30.0, 0.0]
    assert lines[1][-1] == [60.0, 0.0]
    assert len(lines[0]) == 3


def test_build_sleigh_geometry_handles_a_single_stop() -> None:
    """Build a single arc when there is one stop."""
    geometry = build_sleigh_geometry(_coord(0.0, 0.0), [_coord(0.0, 30.0)], 3)
    lines = geometry["coordinates"]
    assert isinstance(lines, list)
    assert len(lines) == 1
