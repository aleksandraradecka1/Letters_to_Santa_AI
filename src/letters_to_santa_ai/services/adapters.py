"""Wrap the external adapters with live spend and breaker accounting."""

import logging
from collections.abc import Callable

from letters_to_santa_ai.clients.extraction import (
    ExtractionFailed,
    ExtractionOutcome,
)
from letters_to_santa_ai.clients.product_search import (
    Channel3SearchResponse,
    ProductSearchAdapter,
    ProductSearchFailureReason,
    ProductSearchUnavailable,
)
from letters_to_santa_ai.schemas import LetterImage
from letters_to_santa_ai.services.breaker import CircuitBreaker
from letters_to_santa_ai.workflow.extract import ExtractionAdapter

LOGGER = logging.getLogger(__name__)


class SpendRecordingExtraction:
    """Record each letter's actual LLM spend, whether extraction succeeds or fails."""

    def __init__(
        self,
        adapter: ExtractionAdapter,
        record_spend: Callable[[float], None],
    ) -> None:
        """Store the wrapped adapter and the spend sink."""
        self._adapter = adapter
        self._record_spend = record_spend

    def extract(
        self, letter_text: str, image: LetterImage | None
    ) -> ExtractionOutcome:
        """Extract the letter and record the spend the attempt incurred."""
        try:
            outcome = self._adapter.extract(letter_text, image)
        except ExtractionFailed as failure:
            self._record_spend(failure.spent_usd)
            raise
        self._record_spend(outcome.spent_usd)
        return outcome


class BreakerAwareProductSearch:
    """Refuse a product search while the breaker has paused searching."""

    def __init__(self, adapter: ProductSearchAdapter, breaker: CircuitBreaker) -> None:
        """Store the wrapped adapter and the breaker."""
        self._adapter = adapter
        self._breaker = breaker

    def search(self, query: str) -> Channel3SearchResponse:
        """Reserve a search slot, or refuse when searching is paused."""
        if not self._breaker.allow_search():
            LOGGER.warning(
                "Pausing product searches for now; toys will be listed without buy links."
            )
            raise ProductSearchUnavailable(ProductSearchFailureReason.BREAKER_PAUSED)
        self._breaker.record_search()
        return self._adapter.search(query)
