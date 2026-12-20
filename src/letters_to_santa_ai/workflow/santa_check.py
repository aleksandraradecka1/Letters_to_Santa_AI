"""Decide how a letter's wishes are answered after extraction."""

import logging

from letters_to_santa_ai.config import NoticesConfig
from letters_to_santa_ai.schemas import LetterState

LOGGER = logging.getLogger(__name__)


class SantaCheckNode:
    """Answer toy wishes, warm emotional wishes, or turn away other input."""

    def __init__(self, notices: NoticesConfig) -> None:
        """Keep the notice used when a wish asks for no toy."""
        self._notices = notices

    def __call__(self, state: LetterState) -> LetterState:
        """Return the state with the Santa check decision applied."""
        if state.rejection_message is not None:
            return state
        if state.toys:
            LOGGER.info("The letter asks for %d toys; continuing.", len(state.toys))
            return state
        if state.is_letter_to_santa:
            LOGGER.info("The letter is a wish from the heart; sending the magic reply.")
            return state.model_copy(
                update={"rejection_message": self._notices.emotional_wish}
            )
        LOGGER.warning("This letter is not for Santa; stopping at the Santa check.")
        return state.model_copy(
            update={"is_letter_to_santa": False, "rejection_message": None}
        )
