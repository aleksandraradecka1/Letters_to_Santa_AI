"""Choose Santa's travel mode and build one continuous route from the base."""

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum

from letters_to_santa_ai.clients.routing import RoutingAdapter, RoutingUnavailable
from letters_to_santa_ai.clients.routing_utils import (
    build_sleigh_geometry,
    haversine_km,
    optimize_sleigh_order,
)
from letters_to_santa_ai.config import NoticesConfig, RoutingConfig, SafetyConfig
from letters_to_santa_ai.schemas import GeoCoord

LOGGER = logging.getLogger(__name__)


class RouteMode(str, Enum):
    """Name the two ways Santa travels a route."""

    XMAS_CAR = "car"
    SLEIGH_MODE = "sleigh"


@dataclass(frozen=True)
class RouteResult:
    """Hold the chosen mode, ordered stops, geometry and fallback label."""

    mode: RouteMode
    stops: tuple[GeoCoord, ...]
    geometry: dict[str, object]
    fallback_notice: str | None


class RouteNode:
    """Choose the travel mode and build the route from the base to the stops."""

    def __init__(
        self,
        router: RoutingAdapter,
        safety: SafetyConfig,
        routing: RoutingConfig,
        notices: NoticesConfig,
    ) -> None:
        """Store the road router, guardrails, geometry settings and notices."""
        self._router = router
        self._safety = safety
        self._routing = routing
        self._notices = notices

    def __call__(
        self, base: GeoCoord, stops: Sequence[GeoCoord]
    ) -> RouteResult | None:
        """Build Santa's one-way route from the base through the stops."""
        if not stops:
            return None
        if self._needs_sleigh(base, stops):
            return self._sleigh_result(base, stops, fallback_notice=None)
        try:
            road = self._router.route(base, stops)
        except RoutingUnavailable:
            LOGGER.warning(
                "Santa's road route is unavailable; the whole route will go by sleigh."
            )
            return self._sleigh_result(
                base, stops, fallback_notice=self._notices.sleigh_fallback
            )
        ordered = self._ordered_stops(stops, road.order)
        return RouteResult(
            mode=RouteMode.XMAS_CAR,
            stops=ordered,
            geometry=road.geometry,
            fallback_notice=None,
        )

    def _needs_sleigh(self, base: GeoCoord, stops: Sequence[GeoCoord]) -> bool:
        """Check whether any stop is far enough to fly the whole route."""
        threshold = self._safety.sleigh_mode_distance_km
        return any(
            haversine_km(base, stop, self._routing.earth_radius_km) >= threshold
            for stop in stops
        )

    def _sleigh_result(
        self,
        base: GeoCoord,
        stops: Sequence[GeoCoord],
        fallback_notice: str | None,
    ) -> RouteResult:
        """Order the stops and build the great-circle route."""
        order = optimize_sleigh_order(base, stops, self._routing.earth_radius_km)
        ordered = self._ordered_stops(stops, order)
        geometry = build_sleigh_geometry(
            base, ordered, self._routing.sleigh_arc_vertices
        )
        return RouteResult(
            mode=RouteMode.SLEIGH_MODE,
            stops=ordered,
            geometry=geometry,
            fallback_notice=fallback_notice,
        )

    def _ordered_stops(
        self, stops: Sequence[GeoCoord], order: tuple[int, ...]
    ) -> tuple[GeoCoord, ...]:
        """Arrange the stops in the given visiting order."""
        return tuple(stops[index] for index in order)
