"""Test resolving Santa's Base of Operations from a search query."""

from letters_to_santa_ai.clients.geocoding import (
    GeocodingClient,
    GeocodingFailureReason,
    GeocodingUnavailable,
)
from letters_to_santa_ai.config import ConfigLoader
from letters_to_santa_ai.schemas import GeoCoord
from letters_to_santa_ai.workflow.base_of_operations import (
    BaseOfOperationsResolver,
)

CONFIG = ConfigLoader().load()
DEFAULT = GeoCoord(
    latitude=CONFIG.routing.default_base.latitude,
    longitude=CONFIG.routing.default_base.longitude,
)
PREVIOUS = GeoCoord(latitude=60.1699, longitude=24.9384)


class FakeGeocoder:
    """Record queries and replay a scripted coordinate or failure."""

    def __init__(self, result: object) -> None:
        """Store the scripted result to replay."""
        self._result = result
        self.queries: list[str] = []

    def geocode(self, query: str) -> GeoCoord | None:
        """Record the query and return or raise the scripted result."""
        self.queries.append(query)
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


def _client(geocoder: FakeGeocoder) -> GeocodingClient:
    """Wrap a scripted geocoder in a caching client."""
    return GeocodingClient(geocoder, requests_per_second=1.0, max_retries=0)


def _resolver(result: object) -> BaseOfOperationsResolver:
    """Build a resolver backed by a scripted geocoder."""
    return BaseOfOperationsResolver(
        _client(FakeGeocoder(result)), DEFAULT, CONFIG.notices
    )


def test_resolves_searched_base() -> None:
    """Move the base to the searched location on success."""
    resolver = _resolver(GeoCoord(latitude=60.1699, longitude=24.9384))
    resolution = resolver.resolve("Helsinki, Finland")
    assert resolution.base == GeoCoord(latitude=60.1699, longitude=24.9384)
    assert resolution.notice is None


def test_keeps_previous_base_on_no_match() -> None:
    """Keep the previous base and warn when the search finds nothing."""
    resolution = _resolver(None).resolve("Nowhere at all", previous=PREVIOUS)
    assert resolution.base == PREVIOUS
    assert resolution.notice == CONFIG.notices.base_not_found


def test_keeps_default_base_on_no_match() -> None:
    """Fall back to the default base when no previous base exists."""
    resolution = _resolver(None).resolve("Nowhere at all")
    assert resolution.base == DEFAULT
    assert resolution.notice == CONFIG.notices.base_not_found


def test_keeps_previous_base_on_service_failure() -> None:
    """Keep the previous base when the geocoding service is unreachable."""
    failure = GeocodingUnavailable(GeocodingFailureReason.TRANSPORT)
    resolution = _resolver(failure).resolve("Helsinki, Finland", previous=PREVIOUS)
    assert resolution.base == PREVIOUS
    assert resolution.notice == CONFIG.notices.base_not_found


def test_blank_query_keeps_previous_base_without_notice() -> None:
    """Ignore a blank search and keep the previous base silently."""
    geocoder = FakeGeocoder(GeoCoord(latitude=1.0, longitude=2.0))
    resolver = BaseOfOperationsResolver(
        _client(geocoder), DEFAULT, CONFIG.notices
    )
    resolution = resolver.resolve("   ", previous=PREVIOUS)
    assert resolution.base == PREVIOUS
    assert resolution.notice is None
    assert geocoder.queries == []


def test_blank_query_without_previous_keeps_default() -> None:
    """Ignore a blank search and keep the default base silently."""
    resolution = _resolver(GeoCoord(latitude=1.0, longitude=2.0)).resolve("")
    assert resolution.base == DEFAULT
    assert resolution.notice is None
