"""Resolve the letter's address into coordinates for routing."""

import logging

from letters_to_santa_ai.clients.geocoding import (
    GeocodingClient,
    GeocodingUnavailable,
)
from letters_to_santa_ai.schemas import LetterState

LOGGER = logging.getLogger(__name__)


class GeocodeAddressesNode:
    """Resolve the letter's address to a coordinate when possible."""

    def __init__(self, geocoder: GeocodingClient) -> None:
        """Store the geocoder used to resolve addresses."""
        self._geocoder = geocoder

    def __call__(self, state: LetterState) -> LetterState:
        """Return the letter state with a resolved coordinate when possible."""
        if state.rejection_message is not None:
            return state
        query = state.geocoding_address or state.address
        if query is None:
            return state
        try:
            coordinate = self._geocoder.geocode(query)
        except GeocodingUnavailable:
            LOGGER.warning("The geocoding service could not be reached.")
            return state.model_copy(update={"geocoded_address": None})
        if coordinate is None:
            LOGGER.warning("Could not find the letter's address.")
            return state.model_copy(update={"geocoded_address": None})
        LOGGER.info("Resolved the letter's address to a coordinate.")
        return state.model_copy(update={"geocoded_address": coordinate})
