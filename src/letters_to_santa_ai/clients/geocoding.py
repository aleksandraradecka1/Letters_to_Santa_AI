"""Resolve addresses to coordinates through the Nominatim geocoding service."""

import logging
import time
from collections.abc import Callable
from enum import Enum
from typing import Protocol
from urllib.parse import urlparse

from geopy.adapters import RequestsAdapter
from geopy.exc import GeopyError
from geopy.geocoders import Nominatim

from letters_to_santa_ai.clients.geocoding_utils import normalize_address
from letters_to_santa_ai.config import (
    AppConfig,
    NominatimServiceConfig,
    SafetyConfig,
)
from letters_to_santa_ai.schemas import GeoCoord

LOGGER = logging.getLogger(__name__)

type Sleeper = Callable[[float], None]
type Clock = Callable[[], float]


class GeocodingFailureReason(str, Enum):
    """Enumerate why a geocoding request could not be completed."""

    TRANSPORT = "transport"


class GeocodingUnavailable(Exception):
    """Report that the geocoding service could not be reached."""

    def __init__(self, reason: GeocodingFailureReason) -> None:
        """Store the failure reason and build the exception message."""
        self.reason = reason
        super().__init__(reason.value)


class GeocoderAdapter(Protocol):
    """Describe the address-to-coordinate lookup used by the workflow."""

    def geocode(self, query: str) -> GeoCoord | None:
        """Resolve an address to a coordinate or return None when unmatched."""
        ...


class NominatimGeocoder:
    """Resolve addresses through geopy's Nominatim client."""

    def __init__(self, geocoder: Nominatim) -> None:
        """Store the configured geopy geocoder."""
        self.geocoder = geocoder

    @classmethod
    def from_config(
        cls, nominatim: NominatimServiceConfig, safety: SafetyConfig
    ) -> "NominatimGeocoder":
        """Build a geocoder honoring the service policy and timeout."""
        domain = urlparse(nominatim.endpoint).netloc
        geocoder = Nominatim(
            user_agent=nominatim.user_agent,
            domain=domain,
            timeout=safety.nominatim_timeout_seconds,
            adapter_factory=lambda proxies, ssl_context: RequestsAdapter(
                proxies=proxies, ssl_context=ssl_context, max_retries=0
            ),
        )
        return cls(geocoder)

    def geocode(self, query: str) -> GeoCoord | None:
        """Resolve an address or report an unreachable service."""
        try:
            location = self.geocoder.geocode(query)
        except GeopyError as error:
            raise GeocodingUnavailable(GeocodingFailureReason.TRANSPORT) from error
        if location is None:
            return None
        return GeoCoord(latitude=location.latitude, longitude=location.longitude)


class GeocodingClient:
    """Cache lookups, pace requests, and retry transient geocoding failures."""

    def __init__(
        self,
        adapter: GeocoderAdapter,
        requests_per_second: float,
        max_retries: int,
        sleeper: Sleeper | None = None,
        clock: Clock | None = None,
    ) -> None:
        """Store the adapter, pacing settings and injected timing helpers."""
        self._adapter = adapter
        self._max_retries = max_retries
        self._interval = 1.0 / requests_per_second
        self._sleeper = sleeper or time.sleep
        self._clock = clock or time.monotonic
        self._last_call: float | None = None
        self._cache: dict[str, GeoCoord | None] = {}

    @classmethod
    def from_config(
        cls, config: AppConfig, adapter: GeocoderAdapter | None = None
    ) -> "GeocodingClient":
        """Build a client from configuration, creating the geocoder if needed."""
        resolved = adapter or NominatimGeocoder.from_config(
            config.services.nominatim, config.safety
        )
        return cls(
            resolved,
            config.services.nominatim.requests_per_second,
            config.safety.nominatim_max_retries,
        )

    def geocode(self, query: str) -> GeoCoord | None:
        """Return a cached coordinate or resolve the address once."""
        key = normalize_address(query)
        if key in self._cache:
            return self._cache[key]
        result = self._resolve(query)
        self._cache[key] = result
        return result

    def _resolve(self, query: str) -> GeoCoord | None:
        """Resolve one address within the configured retry policy."""
        retries_used = 0
        while True:
            self._wait_for_slot()
            try:
                return self._adapter.geocode(query)
            except GeocodingUnavailable:
                if retries_used >= self._max_retries:
                    raise
                retries_used += 1
                LOGGER.warning(
                    "The geocoding service did not answer; trying again."
                )

    def _wait_for_slot(self) -> None:
        """Sleep until the configured interval has passed since the last call."""
        if self._last_call is not None:
            delay = self._interval - (self._clock() - self._last_call)
            if delay > 0:
                self._sleeper(delay)
        self._last_call = self._clock()
