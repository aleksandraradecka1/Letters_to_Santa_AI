"""Attach at most one catalogue product to each of a letter's leading toys."""

import logging

from letters_to_santa_ai.clients.product_search import ProductSearchSession
from letters_to_santa_ai.config import SafetyConfig
from letters_to_santa_ai.schemas import LetterState, ProductMatch

LOGGER = logging.getLogger(__name__)


class FindProductsNode:
    """Attach the first product of each searched toy to a letter's state."""

    def __init__(
        self, session: ProductSearchSession, safety: SafetyConfig
    ) -> None:
        """Keep the product search session and the per-letter toy limit."""
        self._session = session
        self._safety = safety

    def __call__(self, state: LetterState) -> LetterState:
        """Return the state with a product per leading toy, or a fallback."""
        if state.rejection_message is not None or not state.toys:
            return state
        limit = self._safety.max_toys_per_letter
        if len(state.toys) > limit:
            LOGGER.info(
                "The letter asks for more than %d toys; searching the first %d.",
                limit,
                limit,
            )
        matches: list[ProductMatch] = []
        for toy in state.toys[:limit]:
            match = self._session.search(toy.name)
            if match is None:
                break
            matches.append(match)
        if not matches:
            LOGGER.warning("No products were found for this letter's toys.")
        else:
            LOGGER.info(
                "Found %d products for this letter's toys.", len(matches)
            )
        return state.model_copy(update={"product_matches": matches})
