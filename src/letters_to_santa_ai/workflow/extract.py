"""Fill one prepared letter's state from the extraction ladder or a fallback."""

import logging
from typing import Protocol

from letters_to_santa_ai.clients.extraction import (
    ExtractionFailed,
    ExtractionOutcome,
)
from letters_to_santa_ai.config import NoticesConfig
from letters_to_santa_ai.schemas import LetterImage, LetterState

LOGGER = logging.getLogger(__name__)


class ExtractionAdapter(Protocol):
    """Read the details of one letter through the extraction ladder."""

    def extract(
        self, letter_text: str, image: LetterImage | None
    ) -> ExtractionOutcome:
        """Return the extraction outcome or raise an extraction failure."""
        ...


class ExtractNode:
    """Enrich a prepared letter with validated extraction or a fallback notice."""

    def __init__(self, client: ExtractionAdapter, notices: NoticesConfig) -> None:
        """Keep the extraction adapter and the fallback notice."""
        self._client = client
        self._notices = notices

    def __call__(self, state: LetterState) -> LetterState:
        """Return the state with extracted details, or a fallback when reading fails."""
        if state.rejection_message is not None:
            return state
        try:
            outcome = self._client.extract(state.raw_input, state.image)
        except ExtractionFailed:
            return state.model_copy(
                update={"rejection_message": self._notices.extraction_failed}
            )
        result = outcome.result
        child_name = result.child_name.strip() or state.child_name
        address_text = result.address.strip() if result.address else ""
        address = address_text or None
        geocoding_text = (
            result.geocoding_address.strip() if result.geocoding_address else ""
        )
        geocoding_address = geocoding_text or None
        return state.model_copy(
            update={
                "is_letter_to_santa": result.is_letter_to_santa,
                "child_name": child_name,
                "toys": result.toys,
                "address": address,
                "geocoding_address": geocoding_address,
            }
        )
