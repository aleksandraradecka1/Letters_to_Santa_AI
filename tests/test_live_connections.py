"""Exercise the real external services when explicitly enabled."""

import os

import pytest

from letters_to_santa_ai.clients.extraction import ExtractionClient
from letters_to_santa_ai.clients.geocoding import GeocodingClient
from letters_to_santa_ai.clients.product_search import Channel3ProductSearchClient
from letters_to_santa_ai.clients.routing import OsrmRoutingClient
from letters_to_santa_ai.config import AppConfig, ConfigLoader
from letters_to_santa_ai.schemas import GeoCoord
from letters_to_santa_ai.secrets import Secrets, SecretsLoader

LIVE_ENV = "LETTERS_TO_SANTA_LIVE_TESTS"
SAMPLE_LETTER = "Dear Santa, my name is Joonas. I would love a red fire truck."
SAMPLE_TOY = "a red fire truck"
SAMPLE_ADDRESS = "Rovaniemi, Finland"
SAMPLE_MAP_SEARCH_ADDRESS = "Sarmacka, 5, Warsaw, Poland"
SAMPLE_PROSE_LETTER = (
    "Dear Santa, my name is Joonas. I would love a red fire truck. "
    "I live at Sarmacka street number 5 appartment 10 in Warsaw (Poland)."
)

pytestmark = pytest.mark.skipif(
    os.environ.get(LIVE_ENV) != "1",
    reason="set LETTERS_TO_SANTA_LIVE_TESTS=1 to call the real services",
)


def _config() -> AppConfig:
    """Load the repository configuration."""
    return ConfigLoader().load()


def _secrets(config: AppConfig) -> Secrets:
    """Load the configured external-service secrets."""
    return SecretsLoader().load(config.services.secrets)


def test_openrouter_reads_a_real_letter() -> None:
    """Extract a real letter through the live OpenRouter ladder."""
    config = _config()
    key = _secrets(config).openrouter_api_key
    if key is None:
        pytest.fail("the live stage needs OPENROUTER_API_KEY configured")
    outcome = ExtractionClient.from_config(config, key).extract(SAMPLE_LETTER, None)
    assert outcome.result.is_letter_to_santa is True
    assert outcome.result.toys


def test_openrouter_writes_a_map_search_address() -> None:
    """Rewrite a prose address into the fixed map-search pattern."""
    config = _config()
    key = _secrets(config).openrouter_api_key
    if key is None:
        pytest.fail("the live stage needs OPENROUTER_API_KEY configured")
    outcome = ExtractionClient.from_config(config, key).extract(
        SAMPLE_PROSE_LETTER, None
    )
    geocoding_address = outcome.result.geocoding_address
    assert geocoding_address is not None
    assert "Sarmacka" in geocoding_address
    assert "street number" not in geocoding_address.lower()
    assert "appartment" not in geocoding_address.lower()
    assert "apartment" not in geocoding_address.lower()


def test_channel3_searches_a_real_toy() -> None:
    """Search the live Channel 3 catalogue for one toy."""
    config = _config()
    token = _secrets(config).channel3_token
    if token is None:
        pytest.fail("the live stage needs CHANNEL3_TOKEN configured")
    response = Channel3ProductSearchClient.from_config(config, token).search(SAMPLE_TOY)
    assert response.products


def test_nominatim_geocodes_a_real_address() -> None:
    """Resolve a real address through the live Nominatim service."""
    config = _config()
    coordinate = GeocodingClient.from_config(config).geocode(SAMPLE_ADDRESS)
    assert coordinate is not None


def test_nominatim_geocodes_the_map_search_pattern() -> None:
    """Resolve the fixed map-search pattern through the live Nominatim service."""
    config = _config()
    coordinate = GeocodingClient.from_config(config).geocode(SAMPLE_MAP_SEARCH_ADDRESS)
    assert coordinate is not None


def test_osrm_builds_a_real_road_route() -> None:
    """Build a real road route through the live OSRM service."""
    config = _config()
    default = config.routing.default_base
    base = GeoCoord(latitude=default.latitude, longitude=default.longitude)
    near = GeoCoord(
        latitude=default.latitude + 0.02, longitude=default.longitude + 0.02
    )
    result = OsrmRoutingClient.from_config(config).route(base, [near])
    assert result.geometry["type"] == "LineString"
