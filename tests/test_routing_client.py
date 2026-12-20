"""Test the OSRM routing client's requests, retries and failure handling."""

import logging
from collections.abc import Callable

import httpx
import pytest

from letters_to_santa_ai.clients.routing import (
    OsrmRoutingClient,
    RoutingFailureReason,
    RoutingUnavailable,
)
from letters_to_santa_ai.config import AppConfig, ConfigLoader
from letters_to_santa_ai.schemas import GeoCoord

type Handler = Callable[[httpx.Request], httpx.Response]


def _config() -> AppConfig:
    """Load the application configuration."""
    return ConfigLoader().load()


def _coord(latitude: float, longitude: float) -> GeoCoord:
    """Build a coordinate from decimal degrees."""
    return GeoCoord(latitude=latitude, longitude=longitude)


def _client(
    config: AppConfig, handler: Handler, sleeps: list[float] | None = None
) -> OsrmRoutingClient:
    """Build a routing client over a mocked HTTP transport."""
    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    return OsrmRoutingClient.from_config(
        config, http_client=http_client, sleeper=(sleeps if sleeps is not None else []).append
    )


def _route_response() -> dict[str, object]:
    """Build a minimal OSRM route response."""
    return {
        "code": "Ok",
        "routes": [
            {
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[1.0, 2.0], [3.0, 4.0]],
                },
                "legs": [],
                "distance": 1.0,
                "duration": 1.0,
                "weight": 1.0,
                "weight_name": "routability",
            }
        ],
        "waypoints": [{"location": [1.0, 2.0]}, {"location": [3.0, 4.0]}],
    }


def _trip_response(indices: list[int]) -> dict[str, object]:
    """Build a minimal OSRM trip response with the given waypoint order."""
    locations = [[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]]
    return {
        "code": "Ok",
        "trips": [
            {
                "geometry": {"type": "LineString", "coordinates": locations},
                "legs": [],
                "distance": 1.0,
                "duration": 1.0,
                "weight": 1.0,
                "weight_name": "routability",
            }
        ],
        "waypoints": [
            {"location": locations[index], "waypoint_index": indices[index]}
            for index in range(len(locations))
        ],
    }


def test_single_stop_uses_the_route_endpoint() -> None:
    """Ask the route endpoint for a single delivery leg."""
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=_route_response())

    result = _client(_config(), handler).route(
        _coord(66.5039, 25.7294), [_coord(66.5100, 25.7500)]
    )
    assert requests[0].url.path == "/route/v1/driving/25.7294,66.5039;25.75,66.51"
    assert result.order == (0,)
    assert result.geometry["type"] == "LineString"


def test_multiple_stops_use_the_trip_endpoint_with_trip_flags() -> None:
    """Ask the trip endpoint with the fixed first stop for several deliveries."""
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=_trip_response([0, 1, 2]))

    _client(_config(), handler).route(
        _coord(66.5039, 25.7294),
        [_coord(66.5100, 25.7500), _coord(66.4900, 25.7000)],
    )
    url = requests[0].url
    assert "/trip/v1/driving/" in url.path
    assert url.params["source"] == "first"
    assert url.params["destination"] == "any"
    assert url.params["roundtrip"] == "false"
    assert url.params["geometries"] == "geojson"


def test_returns_the_travel_optimized_stop_order() -> None:
    """Return stops in the order the router recommends."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_trip_response([0, 2, 1]))

    result = _client(_config(), handler).route(
        _coord(66.5039, 25.7294),
        [_coord(66.5100, 25.7500), _coord(66.4900, 25.7000)],
    )
    assert result.order == (1, 0)


def test_retries_once_after_a_server_error() -> None:
    """Retry a transient server error once after a short pause."""
    sleeps: list[float] = []
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        if len(calls) == 1:
            return httpx.Response(503)
        return httpx.Response(200, json=_route_response())

    result = _client(_config(), handler, sleeps).route(
        _coord(66.5039, 25.7294), [_coord(66.5100, 25.7500)]
    )
    assert len(calls) == 2
    assert sleeps == [1.0]
    assert result.order == (0,)


def test_gives_up_after_the_retry_budget() -> None:
    """Report exhausted retries when the router keeps failing."""
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(503)

    with pytest.raises(RoutingUnavailable) as caught:
        _client(_config(), handler).route(
            _coord(66.5039, 25.7294), [_coord(66.5100, 25.7500)]
        )
    assert caught.value.reason is RoutingFailureReason.RETRIES_EXHAUSTED
    assert len(calls) == 2


def test_transport_failure_is_reported_as_transport() -> None:
    """Report a broken connection as a transport failure."""

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom")

    with pytest.raises(RoutingUnavailable) as caught:
        _client(_config(), handler).route(
            _coord(66.5039, 25.7294), [_coord(66.5100, 25.7500)]
        )
    assert caught.value.reason is RoutingFailureReason.TRANSPORT


def test_refused_request_is_not_retried() -> None:
    """Report a rejected request without retrying."""
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(400)

    with pytest.raises(RoutingUnavailable) as caught:
        _client(_config(), handler).route(
            _coord(66.5039, 25.7294), [_coord(66.5100, 25.7500)]
        )
    assert caught.value.reason is RoutingFailureReason.REQUEST_REFUSED
    assert len(calls) == 1


def test_invalid_response_is_reported() -> None:
    """Report a response the client cannot read."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"not json")

    with pytest.raises(RoutingUnavailable) as caught:
        _client(_config(), handler).route(
            _coord(66.5039, 25.7294), [_coord(66.5100, 25.7500)]
        )
    assert caught.value.reason is RoutingFailureReason.INVALID_RESPONSE


def test_unreadable_response_is_not_retried() -> None:
    """Give up on an unreadable answer without spending the retry."""
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(200, content=b"not json")

    with pytest.raises(RoutingUnavailable) as caught:
        _client(_config(), handler).route(
            _coord(66.5039, 25.7294), [_coord(66.5100, 25.7500)]
        )
    assert caught.value.reason is RoutingFailureReason.INVALID_RESPONSE
    assert len(calls) == 1


def test_transport_failure_gets_the_single_retry() -> None:
    """Retry a dropped connection once before reporting it."""
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        raise httpx.ConnectError("boom")

    with pytest.raises(RoutingUnavailable) as caught:
        _client(_config(), handler).route(
            _coord(66.5039, 25.7294), [_coord(66.5100, 25.7500)]
        )
    assert caught.value.reason is RoutingFailureReason.TRANSPORT
    assert len(calls) == 2


def test_identical_routes_are_served_from_the_cache() -> None:
    """Reuse one router answer for an identical base and stop list."""
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(200, json=_route_response())

    client = _client(_config(), handler)
    base = _coord(66.5039, 25.7294)
    stops = [_coord(66.5100, 25.7500)]
    first = client.route(base, stops)
    second = client.route(base, stops)
    assert len(calls) == 1
    assert first == second


def test_different_routes_are_not_shared_in_the_cache() -> None:
    """Ask the router again when the stop list changes."""
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(200, json=_route_response())

    client = _client(_config(), handler)
    base = _coord(66.5039, 25.7294)
    client.route(base, [_coord(66.5100, 25.7500)])
    client.route(base, [_coord(66.4900, 25.7000)])
    assert len(calls) == 2


def test_coordinates_are_never_logged(caplog: pytest.LogCaptureFixture) -> None:
    """Never write the delivery coordinates to the application log."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_route_response())

    with caplog.at_level(logging.DEBUG):
        _client(_config(), handler).route(
            _coord(66.5039, 25.7294), [_coord(66.5100, 25.7500)]
        )
    application_messages = [
        record.getMessage()
        for record in caplog.records
        if record.name.startswith("letters_to_santa_ai")
    ]
    assert not any("66.5039" in message for message in application_messages)
    assert not any("25.7294" in message for message in application_messages)
