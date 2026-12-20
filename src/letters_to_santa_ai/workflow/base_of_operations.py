"""Resolve Santa's Base of Operations from a search query."""

import logging
from dataclasses import dataclass

from letters_to_santa_ai.clients.geocoding import (
    GeocodingClient,
    GeocodingUnavailable,
)
from letters_to_santa_ai.config import NoticesConfig
from letters_to_santa_ai.schemas import GeoCoord

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class BaseResolution:
    """Hold the resolved base and any notice to show the visitor."""

    base: GeoCoord
    notice: str | None


class BaseOfOperationsResolver:
    """Resolve a searched base, keeping the previous one on failure."""

    def __init__(
        self,
        geocoder: GeocodingClient,
        default_base: GeoCoord,
        notices: NoticesConfig,
    ) -> None:
        """Store the geocoder, the default base and the notices."""
        self._geocoder = geocoder
        self._default_base = default_base
        self._notices = notices

    def resolve(
        self, query: str, previous: GeoCoord | None = None
    ) -> BaseResolution:
        """Resolve a searched base or keep the previous base on failure."""
        fallback = previous or self._default_base
        if not query.strip():
            return BaseResolution(base=fallback, notice=None)
        try:
            coordinate = self._geocoder.geocode(query)
        except GeocodingUnavailable:
            LOGGER.warning("The geocoding service could not be reached.")
            return BaseResolution(
                base=fallback, notice=self._notices.base_not_found
            )
        if coordinate is None:
            LOGGER.warning("Could not find the searched base.")
            return BaseResolution(
                base=fallback, notice=self._notices.base_not_found
            )
        LOGGER.info("Moved Santa's base to the searched location.")
        return BaseResolution(base=coordinate, notice=None)
