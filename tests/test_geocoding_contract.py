"""Test the geocoding adapter against a recorded Nominatim response."""

import json
from pathlib import Path
from typing import Any

import pytest
from geopy.adapters import BaseSyncAdapter
from geopy.exc import GeocoderUnavailable
from geopy.geocoders import Nominatim

from letters_to_santa_ai.clients.geocoding import (
    GeocodingFailureReason,
    GeocodingUnavailable,
    NominatimGeocoder,
)
from letters_to_santa_ai.config import ConfigLoader
from letters_to_santa_ai.schemas import GeoCoord

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "nominatim_rovaniemi.json"


class RecordingAdapter(BaseSyncAdapter):
    """Record geopy requests and replay a recorded Nominatim payload."""

    def __init__(
        self,
        payload: object,
        error: Exception | None = None,
    ) -> None:
        """Store the payload to replay and an optional error to raise."""
        super().__init__(proxies=None, ssl_context=None)
        self._payload = payload
        self._error = error
        self.requests: list[dict[str, Any]] = []

    def get_json(
        self, url: str, *, timeout: float, headers: dict[str, str]
    ) -> object:
        """Record the request and return the payload or raise the error."""
        self.requests.append(
            {"url": url, "timeout": timeout, "headers": dict(headers)}
        )
        if self._error is not None:
            raise self._error
        return self._payload

    def get_text(
        self, url: str, *, timeout: float, headers: dict[str, str]
    ) -> str:
        """Report that text responses are not supported."""
        raise NotImplementedError


def _fixture() -> object:
    """Load the recorded Nominatim response."""
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _wrapped(
    adapter: RecordingAdapter,
    user_agent: str = "letters-to-santa-ai/0.1 (public demo)",
    timeout: float = 10.0,
) -> NominatimGeocoder:
    """Wrap a geopy geocoder that uses the recording adapter."""
    geocoder = Nominatim(
        user_agent=user_agent,
        domain="nominatim.openstreetmap.org",
        timeout=timeout,
        adapter_factory=lambda proxies, ssl_context: adapter,
    )
    return NominatimGeocoder(geocoder)


def test_parses_recorded_response() -> None:
    """Parse the recorded Nominatim response into a coordinate."""
    adapter = RecordingAdapter(_fixture())
    result = _wrapped(adapter).geocode("Rovaniemi, Finland")
    assert result == GeoCoord(latitude=66.5039, longitude=25.7294)


def test_sends_query_with_identifying_user_agent_and_timeout() -> None:
    """Send the address with the configured User-Agent and timeout."""
    config = ConfigLoader().load()
    adapter = RecordingAdapter(_fixture())
    geocoder = _wrapped(
        adapter,
        user_agent=config.services.nominatim.user_agent,
        timeout=config.safety.nominatim_timeout_seconds,
    )
    geocoder.geocode("Rovaniemi, Finland")
    request = adapter.requests[0]
    assert "q=Rovaniemi%2C+Finland" in request["url"]
    assert request["headers"]["User-Agent"] == config.services.nominatim.user_agent
    assert request["timeout"] == config.safety.nominatim_timeout_seconds


def test_empty_response_is_no_match() -> None:
    """Treat an empty Nominatim result as no match."""
    adapter = RecordingAdapter([])
    assert _wrapped(adapter).geocode("Nowhere at all") is None


def test_service_error_reports_transport_failure() -> None:
    """Translate a geopy service error into an unavailable geocoder."""
    adapter = RecordingAdapter(None, error=GeocoderUnavailable("boom"))
    with pytest.raises(GeocodingUnavailable) as info:
        _wrapped(adapter).geocode("Rovaniemi, Finland")
    assert info.value.reason is GeocodingFailureReason.TRANSPORT


def test_from_config_applies_service_policy() -> None:
    """Configure geopy with the user agent, timeout and no retries."""
    config = ConfigLoader().load()
    geocoder = NominatimGeocoder.from_config(
        config.services.nominatim, config.safety
    )
    assert (
        geocoder.geocoder.headers["User-Agent"]
        == config.services.nominatim.user_agent
    )
    assert geocoder.geocoder.timeout == config.safety.nominatim_timeout_seconds
    mounted = geocoder.geocoder.adapter.session.get_adapter(
        config.services.nominatim.endpoint
    )
    assert mounted.max_retries.total == 0
