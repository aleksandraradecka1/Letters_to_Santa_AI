"""Resolve Santa's road route through the OSRM router with one retry."""

import logging
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import Enum
from typing import Protocol

import httpx

from letters_to_santa_ai.clients.routing_utils import route_cache_key
from letters_to_santa_ai.config import AppConfig, OsrmServiceConfig, SafetyConfig
from letters_to_santa_ai.schemas import GeoCoord

LOGGER = logging.getLogger(__name__)

type Sleeper = Callable[[float], None]


class RoutingFailureReason(str, Enum):
    """Name why the road router could not answer a route."""

    TRANSPORT = "transport"
    INVALID_RESPONSE = "invalid_response"
    REQUEST_REFUSED = "request_refused"
    RETRIES_EXHAUSTED = "retries_exhausted"


class RoutingTransportError(Exception):
    """Signal one failed routing call before retries are considered."""

    def __init__(
        self,
        status_code: int | None = None,
        invalid_response: bool = False,
    ) -> None:
        """Store the HTTP status and whether the reply was unreadable."""
        self.status_code = status_code
        self.invalid_response = invalid_response
        message = (
            f"HTTP {status_code}" if status_code is not None else "no response"
        )
        super().__init__(message)


class RoutingUnavailable(Exception):
    """Signal that the road router is unavailable for this route."""

    def __init__(
        self,
        reason: RoutingFailureReason,
        status_code: int | None = None,
    ) -> None:
        """Store the failure reason and optional HTTP status."""
        self.reason = reason
        self.status_code = status_code
        super().__init__(reason.value)


@dataclass(frozen=True)
class RoadRoute:
    """Hold one road geometry and the travel-optimized stop order."""

    geometry: dict[str, object]
    order: tuple[int, ...]


class RoutingAdapter(Protocol):
    """Resolve one continuous road route through the stops."""

    def route(self, base: GeoCoord, stops: Sequence[GeoCoord]) -> RoadRoute:
        """Return the road geometry and optimized order or raise."""
        ...


class OsrmRoutingClient:
    """Call the OSRM router with one bounded retry and a result cache."""

    def __init__(
        self,
        osrm: OsrmServiceConfig,
        safety: SafetyConfig,
        http_client: httpx.Client | None = None,
        sleeper: Sleeper | None = None,
    ) -> None:
        """Store the endpoint, guardrails, and injected collaborators."""
        self._osrm = osrm
        self._safety = safety
        self._http_client = (
            http_client
            if http_client is not None
            else httpx.Client(timeout=safety.osrm_timeout_seconds)
        )
        self._sleeper = sleeper if sleeper is not None else time.sleep
        self._cache: dict[str, RoadRoute] = {}

    @classmethod
    def from_config(
        cls,
        config: AppConfig,
        http_client: httpx.Client | None = None,
        sleeper: Sleeper | None = None,
    ) -> "OsrmRoutingClient":
        """Build a client wired to the OSRM service settings."""
        return cls(config.services.osrm, config.safety, http_client, sleeper)

    def route(self, base: GeoCoord, stops: Sequence[GeoCoord]) -> RoadRoute:
        """Return a cached road route or resolve it once through the router."""
        key = route_cache_key(base, stops)
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        result = self._resolve(base, stops)
        self._cache[key] = result
        return result

    def _resolve(self, base: GeoCoord, stops: Sequence[GeoCoord]) -> RoadRoute:
        """Resolve one road route within the retry policy."""
        retries_used = 0
        while True:
            try:
                return self._send(base, stops)
            except RoutingTransportError as error:
                if self._should_retry(error, retries_used):
                    retries_used += 1
                    delay = self._safety.retry_backoff_seconds[0]
                    LOGGER.warning(
                        "Santa's road route is busy; retrying in %.1f seconds.",
                        delay,
                    )
                    self._sleeper(delay)
                    continue
                reason = self._classify(error)
                LOGGER.warning(
                    "Santa's road route could not be built (%s).", reason.value
                )
                raise RoutingUnavailable(reason, error.status_code) from error

    def _send(self, base: GeoCoord, stops: Sequence[GeoCoord]) -> RoadRoute:
        """Send one routing request and parse its response."""
        is_trip = len(stops) > 1
        url, params = self._build_request(base, stops, is_trip)
        try:
            response = self._http_client.get(url, params=params)
        except httpx.TransportError as error:
            raise RoutingTransportError() from error
        if not response.is_success:
            raise RoutingTransportError(status_code=response.status_code)
        try:
            payload = response.json()
        except ValueError as error:
            raise RoutingTransportError(invalid_response=True) from error
        return self._parse(payload, is_trip)

    def _build_request(
        self, base: GeoCoord, stops: Sequence[GeoCoord], is_trip: bool
    ) -> tuple[str, dict[str, str]]:
        """Build the router URL and query for one or many stops."""
        coordinates = self._format_coordinates(base, stops)
        params = {"geometries": "geojson", "overview": "full"}
        service = "trip" if is_trip else "route"
        if is_trip:
            params.update(
                {"source": "first", "destination": "any", "roundtrip": "false"}
            )
        url = f"{self._osrm.endpoint}/{service}/v1/{self._osrm.profile}/{coordinates}"
        return url, params

    def _format_coordinates(
        self, base: GeoCoord, stops: Sequence[GeoCoord]
    ) -> str:
        """Format the base and stops as longitude,latitude pairs."""
        points = [base, *stops]
        return ";".join(
            f"{point.longitude},{point.latitude}" for point in points
        )

    def _parse(self, payload: dict[str, object], is_trip: bool) -> RoadRoute:
        """Read the geometry and stop order from a router response."""
        try:
            if is_trip:
                geometry = payload["trips"][0]["geometry"]
                order = self._optimized_order(payload["waypoints"])
            else:
                geometry = payload["routes"][0]["geometry"]
                order = (0,)
        except (KeyError, IndexError, TypeError) as error:
            raise RoutingTransportError(invalid_response=True) from error
        if not isinstance(geometry, dict):
            raise RoutingTransportError(invalid_response=True)
        return RoadRoute(geometry=geometry, order=order)

    def _optimized_order(self, waypoints: object) -> tuple[int, ...]:
        """Read the stop order from the trip waypoints, base excluded."""
        try:
            stop_waypoints = [
                (waypoint["waypoint_index"], position - 1)
                for position, waypoint in enumerate(waypoints)
                if position != 0
            ]
            stop_waypoints.sort()
        except (KeyError, TypeError) as error:
            raise RoutingTransportError(invalid_response=True) from error
        return tuple(stop_index for _, stop_index in stop_waypoints)

    def _should_retry(
        self, error: RoutingTransportError, retries_used: int
    ) -> bool:
        """Check whether a failed call deserves the single retry."""
        if error.invalid_response:
            return False
        if retries_used >= self._safety.osrm_max_retries:
            return False
        return error.status_code is None or self._is_retryable(error.status_code)

    def _is_retryable(self, status_code: int | None) -> bool:
        """Check whether an HTTP status deserves the single retry."""
        if status_code is None:
            return False
        if status_code in self._safety.retryable_status_codes:
            return True
        return (
            self._safety.retryable_status_min
            <= status_code
            <= self._safety.retryable_status_max
        )

    def _classify(
        self, error: RoutingTransportError
    ) -> RoutingFailureReason:
        """Map one failed call to a routing failure reason."""
        if error.invalid_response:
            return RoutingFailureReason.INVALID_RESPONSE
        if error.status_code is None:
            return RoutingFailureReason.TRANSPORT
        if self._is_retryable(error.status_code):
            return RoutingFailureReason.RETRIES_EXHAUSTED
        return RoutingFailureReason.REQUEST_REFUSED
