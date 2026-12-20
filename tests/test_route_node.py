"""Test the route node's mode rule, stop ordering and sleigh fallback."""

from collections.abc import Sequence

import pytest

from letters_to_santa_ai.clients.routing import (
    RoadRoute,
    RoutingFailureReason,
    RoutingUnavailable,
)
from letters_to_santa_ai.config import AppConfig, ConfigLoader
from letters_to_santa_ai.schemas import GeoCoord
from letters_to_santa_ai.workflow.route import RouteMode, RouteNode, RouteResult

BASE = GeoCoord(latitude=66.5039, longitude=25.7294)
NEAR = GeoCoord(latitude=66.51, longitude=25.75)
ALSO_NEAR = GeoCoord(latitude=66.49, longitude=25.70)
FAR = GeoCoord(latitude=60.1699, longitude=24.9384)
JUST_UNDER_50_KM = GeoCoord(latitude=66.9446, longitude=25.7294)
AT_50_KM = GeoCoord(latitude=66.9536, longitude=25.7294)


class FakeRouter:
    """Replay one scripted road route or failure."""

    def __init__(self, result: RoadRoute | Exception) -> None:
        """Store the scripted result to replay."""
        self._result = result
        self.calls: list[tuple[GeoCoord, tuple[GeoCoord, ...]]] = []

    def route(self, base: GeoCoord, stops: Sequence[GeoCoord]) -> RoadRoute:
        """Record the call and return or raise the scripted result."""
        self.calls.append((base, tuple(stops)))
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


def _config() -> AppConfig:
    """Load the application configuration."""
    return ConfigLoader().load()


def _node(router: FakeRouter) -> RouteNode:
    """Build a route node over the given router and the real configuration."""
    config = _config()
    return RouteNode(router, config.safety, config.routing, config.notices)


def _road(order: tuple[int, ...] = (0,)) -> RoadRoute:
    """Build a scripted road route."""
    return RoadRoute(
        geometry={"type": "LineString", "coordinates": [[25.0, 66.0], [26.0, 67.0]]},
        order=order,
    )


def test_near_stops_travel_by_xmas_car() -> None:
    """Send a short route through the road router."""
    router = FakeRouter(_road((0, 1)))
    result = _node(router)(BASE, [NEAR, ALSO_NEAR])
    assert result is not None
    assert result.mode is RouteMode.XMAS_CAR
    assert result.fallback_notice is None
    assert len(router.calls) == 1


def test_car_route_keeps_the_router_stop_order() -> None:
    """Present the stops in the order the road router recommends."""
    router = FakeRouter(_road((1, 0)))
    result = _node(router)(BASE, [NEAR, ALSO_NEAR])
    assert result is not None
    assert result.stops == (ALSO_NEAR, NEAR)


def test_car_route_uses_the_router_geometry() -> None:
    """Show the road geometry the router returned."""
    router = FakeRouter(_road((0, 1)))
    result = _node(router)(BASE, [NEAR, ALSO_NEAR])
    assert result is not None
    assert result.geometry == {
        "type": "LineString",
        "coordinates": [[25.0, 66.0], [26.0, 67.0]],
    }


def test_a_far_stop_switches_the_whole_route_to_sleigh() -> None:
    """Fly the whole route when any stop is far from the base."""
    router = FakeRouter(_road())
    result = _node(router)(BASE, [NEAR, FAR])
    assert result is not None
    assert result.mode is RouteMode.SLEIGH_MODE
    assert result.fallback_notice is None
    assert router.calls == []


def test_sleigh_mode_orders_stops_by_distance() -> None:
    """Visit the nearest stop first in sleigh mode."""
    router = FakeRouter(_road())
    result = _node(router)(BASE, [FAR, NEAR])
    assert result is not None
    assert result.stops == (NEAR, FAR)


def test_a_stop_just_under_fifty_km_stays_on_the_road() -> None:
    """Keep the car when every stop is under fifty kilometres away."""
    router = FakeRouter(_road((0,)))
    result = _node(router)(BASE, [JUST_UNDER_50_KM])
    assert result is not None
    assert result.mode is RouteMode.XMAS_CAR


def test_a_stop_at_fifty_km_switches_to_sleigh() -> None:
    """Fly the whole route once a stop reaches fifty kilometres away."""
    router = FakeRouter(_road())
    result = _node(router)(BASE, [AT_50_KM])
    assert result is not None
    assert result.mode is RouteMode.SLEIGH_MODE


def test_sleigh_geometry_has_one_arc_per_leg() -> None:
    """Draw one densified arc from the base through each stop."""
    router = FakeRouter(_road())
    result = _node(router)(BASE, [FAR, NEAR])
    assert result is not None
    lines = result.geometry["coordinates"]
    assert isinstance(lines, list)
    assert result.geometry["type"] == "MultiLineString"
    assert len(lines) == 2
    assert len(lines[0]) == _config().routing.sleigh_arc_vertices


def test_road_failure_falls_back_to_sleigh_with_the_notice() -> None:
    """Fly the whole route and label it when the road router fails."""
    router = FakeRouter(
        RoutingUnavailable(RoutingFailureReason.RETRIES_EXHAUSTED)
    )
    result = _node(router)(BASE, [NEAR, ALSO_NEAR])
    assert result is not None
    assert result.mode is RouteMode.SLEIGH_MODE
    assert result.fallback_notice == (
        "Santa will come by sleigh for this delivery!"
    )


def test_no_stops_means_no_route() -> None:
    """Return no route when there are no delivery stops."""
    router = FakeRouter(_road())
    assert _node(router)(BASE, []) is None
    assert router.calls == []


def test_sleigh_fallback_is_recorded_internally(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Record the sleigh fallback in the internal log."""
    router = FakeRouter(
        RoutingUnavailable(RoutingFailureReason.TRANSPORT)
    )
    with caplog.at_level("WARNING"):
        _node(router)(BASE, [NEAR])
    assert "sleigh" in caplog.text.lower()
