"""Contract-test the Channel 3 adapter against the recorded fixture."""

import json
from collections.abc import Callable
from pathlib import Path

import httpx

from letters_to_santa_ai.clients.product_search import (
    Channel3ProductSearchClient,
    ProductSearchUnavailable,
)
from letters_to_santa_ai.config import AppConfig, ConfigLoader
from letters_to_santa_ai.schemas import Channel3SearchResponse

FIXTURE_PATH = (
    Path(__file__).resolve().parent
    / "fixtures"
    / "channel3_search_fire_truck.json"
)


def _fixture_payload() -> dict[str, object]:
    """Read the recorded search fixture as a JSON mapping."""
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def _config() -> AppConfig:
    """Load the repository configuration once per test."""
    return ConfigLoader().load()


def _client(
    config: AppConfig, handler: Callable[[httpx.Request], httpx.Response]
) -> Channel3ProductSearchClient:
    """Build a client whose HTTP transport is mocked."""
    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    return Channel3ProductSearchClient.from_config(
        config, "c3-test", http_client=http_client
    )


def test_recorded_fixture_is_a_valid_search_response() -> None:
    """Validate the recorded fixture against the search envelope schema."""
    response = Channel3SearchResponse.model_validate(_fixture_payload())
    assert len(response.products) == 5
    assert response.products[0].id == "3IR50yQ"
    assert response.products[0].title == "Fire Truck"
    assert response.next_page_token


def test_client_posts_the_toy_query_and_parses_the_fixture() -> None:
    """Send one query as the toy description and read the recorded reply."""
    config = _config()
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        """Capture the request and replay the fixture reply."""
        captured["method"] = request.method
        captured["url"] = str(request.url)
        captured["headers"] = dict(request.headers)
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json=_fixture_payload())

    response = _client(config, handler).search("a red fire truck")
    assert response.products[0].title == "Fire Truck"
    assert captured["method"] == "POST"
    assert captured["url"] == config.services.channel3.endpoint
    headers = captured["headers"]
    assert isinstance(headers, dict)
    assert headers[config.services.channel3.auth_header] == "c3-test"
    assert captured["body"] == {"query": "a red fire truck"}


def test_client_translates_a_forbidden_response() -> None:
    """Turn a rejected key into an unavailability error with its status."""
    config = _config()

    def handler(request: httpx.Request) -> httpx.Response:
        """Replay a forbidden response."""
        return httpx.Response(403, json={"message": "Forbidden"})

    try:
        _client(config, handler).search("a red fire truck")
    except ProductSearchUnavailable as error:
        assert error.status_code == 403
    else:
        raise AssertionError("expected an unavailability error")
