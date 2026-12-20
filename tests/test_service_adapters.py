"""Test the breaker-aware wrappers around the external adapters."""

import pytest

from letters_to_santa_ai.clients.extraction import (
    ExtractionFailed,
    ExtractionFailureReason,
    ExtractionOutcome,
)
from letters_to_santa_ai.clients.product_search import (
    Channel3SearchResponse,
    ProductSearchFailureReason,
    ProductSearchUnavailable,
)
from letters_to_santa_ai.config import BreakerConfig, ConfigLoader
from letters_to_santa_ai.schemas import ExtractionResult, LetterImage, ProductMatch
from letters_to_santa_ai.services.adapters import (
    BreakerAwareProductSearch,
    SpendRecordingExtraction,
)
from letters_to_santa_ai.services.breaker import CircuitBreaker


class FakeClock:
    """Report a controllable monotonic time."""

    def __init__(self) -> None:
        """Start the clock at zero."""
        self._now = 0.0

    def __call__(self) -> float:
        """Return the current time."""
        return self._now

    def advance(self, seconds: float) -> None:
        """Move the clock forward."""
        self._now += seconds


def _breaker_config() -> BreakerConfig:
    """Load the repository breaker thresholds."""
    return ConfigLoader().load().safety.breaker


def _breaker(config: BreakerConfig) -> CircuitBreaker:
    """Build a breaker with a controllable clock."""
    return CircuitBreaker(config, FakeClock())


class RecordingExtraction:
    """Record extraction calls and return a scripted outcome or failure."""

    def __init__(
        self,
        outcome: ExtractionOutcome | None = None,
        failure: ExtractionFailed | None = None,
    ) -> None:
        """Store the script and start with no recorded calls."""
        self.calls: list[tuple[str, LetterImage | None]] = []
        self._outcome = outcome
        self._failure = failure

    def extract(
        self, letter_text: str, image: LetterImage | None
    ) -> ExtractionOutcome:
        """Record the call and return the scripted result."""
        self.calls.append((letter_text, image))
        if self._failure is not None:
            raise self._failure
        assert self._outcome is not None
        return self._outcome


class RecordingProductSearch:
    """Record product searches and return a scripted response or failure."""

    def __init__(
        self,
        response: Channel3SearchResponse | None = None,
        failure: ProductSearchUnavailable | None = None,
    ) -> None:
        """Store the script and start with no recorded queries."""
        self.queries: list[str] = []
        self._response = response
        self._failure = failure

    def search(self, query: str) -> Channel3SearchResponse:
        """Record the query and return the scripted response."""
        self.queries.append(query)
        if self._failure is not None:
            raise self._failure
        assert self._response is not None
        return self._response


def _outcome(cost: float) -> ExtractionOutcome:
    """Build an extraction outcome carrying the given spend."""
    return ExtractionOutcome(
        result=ExtractionResult(
            is_letter_to_santa=True, child_name="Joonas", toys=[], address=None
        ),
        model="openai/gpt-6-luna",
        spent_usd=cost,
    )


def test_records_spend_from_a_successful_extraction() -> None:
    """Record the spend an extraction reports."""
    recorded: list[float] = []
    adapter = RecordingExtraction(outcome=_outcome(0.02))
    wrapper = SpendRecordingExtraction(adapter, recorded.append)
    result = wrapper.extract("a letter", None)
    assert result.spent_usd == 0.02
    assert recorded == [0.02]
    assert adapter.calls == [("a letter", None)]


def test_records_spend_from_a_failed_extraction() -> None:
    """Record the spend a failed ladder burned before re-raising."""
    recorded: list[float] = []
    failure = ExtractionFailed(
        ExtractionFailureReason.RETRIES_EXHAUSTED, model="m", spent_usd=0.05
    )
    adapter = RecordingExtraction(failure=failure)
    wrapper = SpendRecordingExtraction(adapter, recorded.append)
    with pytest.raises(ExtractionFailed) as raised:
        wrapper.extract("a letter", None)
    assert raised.value is failure
    assert recorded == [0.05]


def test_refuses_a_search_when_the_breaker_pauses_searching() -> None:
    """Refuse a search and skip the provider once the daily search cap is reached."""
    config = _breaker_config()
    breaker = _breaker(config)
    for _ in range(config.distinct_searches_per_day):
        breaker.record_search()
    adapter = RecordingProductSearch(response=Channel3SearchResponse(products=[]))
    wrapper = BreakerAwareProductSearch(adapter, breaker)
    with pytest.raises(ProductSearchUnavailable) as raised:
        wrapper.search("teddy bear")
    assert raised.value.reason is ProductSearchFailureReason.BREAKER_PAUSED
    assert adapter.queries == []


def test_counts_a_search_when_under_the_limit() -> None:
    """Count a permitted search so it counts toward the daily cap."""
    config = _breaker_config()
    breaker = _breaker(config)
    for _ in range(config.distinct_searches_per_day - 1):
        breaker.record_search()
    response = Channel3SearchResponse(products=[])
    adapter = RecordingProductSearch(response=response)
    wrapper = BreakerAwareProductSearch(adapter, breaker)
    assert wrapper.search("teddy bear") is response
    assert adapter.queries == ["teddy bear"]
    assert breaker.allow_search() is False


def test_returns_the_wrapped_response() -> None:
    """Pass the catalogue response straight through."""
    response = Channel3SearchResponse(
        products=[ProductMatch(id="p1", title="Teddy Bear")]
    )
    adapter = RecordingProductSearch(response=response)
    wrapper = BreakerAwareProductSearch(adapter, _breaker(_breaker_config()))
    assert wrapper.search("teddy bear") is response
