"""Test the geocode_addresses workflow node."""

import logging

import pytest

from letters_to_santa_ai.clients.geocoding import (
    GeocodingFailureReason,
    GeocodingUnavailable,
)
from letters_to_santa_ai.schemas import GeoCoord, LetterState
from letters_to_santa_ai.workflow.geocode_addresses import GeocodeAddressesNode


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


def _state(**overrides: object) -> LetterState:
    """Build a letter state with sensible defaults for the node."""
    values: dict[str, object] = {
        "raw_input": "Dear Santa, please bring me a storybook.",
        "address": "Kluuvisi, Rovaniemi, Finland",
    }
    values.update(overrides)
    return LetterState(**values)


def test_rejected_letter_is_untouched() -> None:
    """Leave a rejected letter without a coordinate and skip geocoding."""
    geocoder = FakeGeocoder(GeoCoord(latitude=1.0, longitude=2.0))
    state = _state(rejection_message="Sorry, try again.")
    result = GeocodeAddressesNode(geocoder)(state)
    assert result.geocoded_address is None
    assert geocoder.queries == []


def test_letter_without_address_is_untouched() -> None:
    """Leave a letter without an address ungeocoded."""
    geocoder = FakeGeocoder(GeoCoord(latitude=1.0, longitude=2.0))
    state = _state(address=None)
    result = GeocodeAddressesNode(geocoder)(state)
    assert result.geocoded_address is None
    assert geocoder.queries == []


def test_resolves_address_to_coordinate() -> None:
    """Store the resolved coordinate on the letter state."""
    geocoder = FakeGeocoder(GeoCoord(latitude=66.5039, longitude=25.7294))
    result = GeocodeAddressesNode(geocoder)(_state())
    assert result.geocoded_address == GeoCoord(
        latitude=66.5039, longitude=25.7294
    )
    assert geocoder.queries == ["Kluuvisi, Rovaniemi, Finland"]


def test_unmatched_address_leaves_no_coordinate() -> None:
    """Leave the coordinate empty when the address cannot be matched."""
    geocoder = FakeGeocoder(None)
    result = GeocodeAddressesNode(geocoder)(_state())
    assert result.geocoded_address is None


def test_unavailable_geocoder_leaves_no_coordinate() -> None:
    """Keep the letter usable when the geocoding service is unreachable."""
    failure = GeocodingUnavailable(GeocodingFailureReason.TRANSPORT)
    geocoder = FakeGeocoder(failure)
    result = GeocodeAddressesNode(geocoder)(_state())
    assert result.geocoded_address is None


def test_preserves_other_letter_fields() -> None:
    """Keep the rest of the letter state intact after geocoding."""
    geocoder = FakeGeocoder(GeoCoord(latitude=1.0, longitude=2.0))
    state = _state(child_name="Joonas")
    result = GeocodeAddressesNode(geocoder)(state)
    assert result.child_name == "Joonas"
    assert result.address == "Kluuvisi, Rovaniemi, Finland"


def test_address_never_logged(caplog: pytest.LogCaptureFixture) -> None:
    """Keep the geocoded address out of the logs."""
    geocoder = FakeGeocoder(None)
    state = _state(address="Secret Street 12, Rovaniemi")
    with caplog.at_level(logging.DEBUG):
        GeocodeAddressesNode(geocoder)(state)
    assert "Secret Street" not in caplog.text
