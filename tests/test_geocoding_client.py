"""Test the geocoding client's caching, rate limiting and failure handling."""

import logging

import pytest

from letters_to_santa_ai.clients.geocoding import (
    GeocodingClient,
    GeocodingFailureReason,
    GeocodingUnavailable,
)
from letters_to_santa_ai.schemas import GeoCoord


class FakeGeocoder:
    """Record queries and replay scripted coordinates or failures."""

    def __init__(self, results: list[object]) -> None:
        """Store the scripted results to replay in order."""
        self._results = list(results)
        self.queries: list[str] = []

    def geocode(self, query: str) -> GeoCoord | None:
        """Record the query and return or raise the next scripted result."""
        self.queries.append(query)
        result = self._results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


class FakeClock:
    """Advance a virtual clock by the amounts slept."""

    def __init__(self) -> None:
        """Start the virtual clock at zero."""
        self.now = 0.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        """Return the current virtual time."""
        return self.now

    def sleep(self, seconds: float) -> None:
        """Record the sleep and advance the virtual clock."""
        self.sleeps.append(seconds)
        self.now += seconds


def test_returns_geocoded_coordinate() -> None:
    """Return the coordinate the adapter resolves."""
    clock = FakeClock()
    adapter = FakeGeocoder([GeoCoord(latitude=66.5039, longitude=25.7294)])
    client = GeocodingClient(
        adapter, 1.0, max_retries=0, sleeper=clock.sleep, clock=clock
    )
    result = client.geocode("Rovaniemi, Finland")
    assert result == GeoCoord(latitude=66.5039, longitude=25.7294)


def test_caches_repeated_queries() -> None:
    """Resolve a repeated address from the cache without a second request."""
    clock = FakeClock()
    adapter = FakeGeocoder([GeoCoord(latitude=1.0, longitude=2.0)])
    client = GeocodingClient(
        adapter, 1.0, max_retries=0, sleeper=clock.sleep, clock=clock
    )
    first = client.geocode("  Rovaniemi, Finland ")
    second = client.geocode("rovaniemi, finland")
    assert first == second
    assert adapter.queries == ["  Rovaniemi, Finland "]
    assert clock.sleeps == []


def test_caches_no_match_results() -> None:
    """Cache an address that resolves to no match."""
    clock = FakeClock()
    adapter = FakeGeocoder([None])
    client = GeocodingClient(
        adapter, 1.0, max_retries=0, sleeper=clock.sleep, clock=clock
    )
    assert client.geocode("Nowhere at all") is None
    assert client.geocode("Nowhere at all") is None
    assert len(adapter.queries) == 1


def test_does_not_cache_transport_failures() -> None:
    """Retry a transport failure on the next call instead of caching it."""
    clock = FakeClock()
    failure = GeocodingUnavailable(GeocodingFailureReason.TRANSPORT)
    adapter = FakeGeocoder([failure, GeoCoord(latitude=1.0, longitude=2.0)])
    client = GeocodingClient(
        adapter, 1.0, max_retries=0, sleeper=clock.sleep, clock=clock
    )
    with pytest.raises(GeocodingUnavailable):
        client.geocode("Rovaniemi")
    result = client.geocode("Rovaniemi")
    assert result == GeoCoord(latitude=1.0, longitude=2.0)
    assert len(adapter.queries) == 2


def test_separates_requests_by_configured_delay() -> None:
    """Wait one second between requests at one request per second."""
    clock = FakeClock()
    adapter = FakeGeocoder(
        [
            GeoCoord(latitude=1.0, longitude=2.0),
            GeoCoord(latitude=3.0, longitude=4.0),
        ]
    )
    client = GeocodingClient(
        adapter, 1.0, max_retries=0, sleeper=clock.sleep, clock=clock
    )
    client.geocode("Rovaniemi")
    client.geocode("Helsinki")
    assert clock.sleeps == [1.0]
    assert adapter.queries == ["Rovaniemi", "Helsinki"]


def test_scales_delay_with_requests_per_second() -> None:
    """Wait half a second between requests at two requests per second."""
    clock = FakeClock()
    adapter = FakeGeocoder(
        [
            GeoCoord(latitude=1.0, longitude=2.0),
            GeoCoord(latitude=3.0, longitude=4.0),
        ]
    )
    client = GeocodingClient(
        adapter, 2.0, max_retries=0, sleeper=clock.sleep, clock=clock
    )
    client.geocode("Rovaniemi")
    client.geocode("Helsinki")
    assert clock.sleeps == [0.5]


def test_query_never_logged(caplog: pytest.LogCaptureFixture) -> None:
    """Keep the geocoded address out of the logs."""
    clock = FakeClock()
    adapter = FakeGeocoder([GeoCoord(latitude=1.0, longitude=2.0)])
    client = GeocodingClient(
        adapter, 1.0, max_retries=0, sleeper=clock.sleep, clock=clock
    )
    with caplog.at_level(logging.DEBUG):
        client.geocode("Secret Street 12, Rovaniemi")
    assert "Secret Street" not in caplog.text


def test_retries_a_transport_failure() -> None:
    """Resolve the address on the retry after one failed request."""
    clock = FakeClock()
    failure = GeocodingUnavailable(GeocodingFailureReason.TRANSPORT)
    adapter = FakeGeocoder([failure, GeoCoord(latitude=1.0, longitude=2.0)])
    client = GeocodingClient(
        adapter, 1.0, max_retries=1, sleeper=clock.sleep, clock=clock
    )
    result = client.geocode("Rovaniemi")
    assert result == GeoCoord(latitude=1.0, longitude=2.0)
    assert len(adapter.queries) == 2
    assert clock.sleeps == [1.0]


def test_gives_up_when_the_retries_are_used() -> None:
    """Report the failure once the configured retries are exhausted."""
    clock = FakeClock()
    failure = GeocodingUnavailable(GeocodingFailureReason.TRANSPORT)
    adapter = FakeGeocoder([failure, failure, failure])
    client = GeocodingClient(
        adapter, 1.0, max_retries=1, sleeper=clock.sleep, clock=clock
    )
    with pytest.raises(GeocodingUnavailable):
        client.geocode("Rovaniemi")
    assert len(adapter.queries) == 2


def test_does_not_retry_an_unmatched_address() -> None:
    """Treat a no-match answer as final instead of asking again."""
    clock = FakeClock()
    adapter = FakeGeocoder([None])
    client = GeocodingClient(
        adapter, 1.0, max_retries=1, sleeper=clock.sleep, clock=clock
    )
    assert client.geocode("Nowhere at all") is None
    assert len(adapter.queries) == 1
    assert clock.sleeps == []
