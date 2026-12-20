"""Pin the OSRM routing contract with recorded live responses."""

import json
from pathlib import Path

import httpx

from letters_to_santa_ai.clients.routing import OsrmRoutingClient
from letters_to_santa_ai.config import AppConfig, ConfigLoader
from letters_to_santa_ai.schemas import GeoCoord

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _config() -> AppConfig:
    """Load the application configuration."""
    return ConfigLoader().load()


def _fixture(name: str) -> dict[str, object]:
    """Read a recorded routing response."""
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _client(payload: dict[str, object]) -> OsrmRoutingClient:
    """Build a routing client that answers with the given recorded response."""
    http_client = httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload))
    )
    return OsrmRoutingClient.from_config(_config(), http_client=http_client)


def test_recorded_route_response_is_parsed() -> None:
    """Read the road geometry and single-leg order from a recorded route."""
    result = _client(_fixture("osrm_route_rovaniemi.json")).route(
        GeoCoord(latitude=66.5039, longitude=25.7294),
        [GeoCoord(latitude=66.51, longitude=25.75)],
    )
    assert result.order == (0,)
    assert result.geometry["type"] == "LineString"
    coordinates = result.geometry["coordinates"]
    assert isinstance(coordinates, list)
    assert coordinates[0] == [25.729397, 66.503886]
    assert coordinates[-1] == [25.753552, 66.508236]


def test_recorded_trip_response_keeps_the_router_order() -> None:
    """Read the travel-optimized stop order from a recorded trip."""
    result = _client(_fixture("osrm_trip_reordered.json")).route(
        GeoCoord(latitude=66.5039, longitude=25.7294),
        [
            GeoCoord(latitude=66.56, longitude=25.82),
            GeoCoord(latitude=66.505, longitude=25.735),
        ],
    )
    assert result.order == (1, 0)
    assert result.geometry["type"] == "LineString"
    coordinates = result.geometry["coordinates"]
    assert isinstance(coordinates, list)
    assert len(coordinates) > 2
