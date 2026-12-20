"""Test the find_products node's mapping, caps, and fallbacks."""

import pytest

from letters_to_santa_ai.clients.product_search import (
    ProductSearchFailureReason,
    ProductSearchSession,
    ProductSearchUnavailable,
)
from letters_to_santa_ai.config import AppConfig, ConfigLoader
from letters_to_santa_ai.schemas import (
    Channel3SearchResponse,
    LetterState,
    ProductMatch,
    ToyExtraction,
)
from letters_to_santa_ai.workflow.find_products import FindProductsNode


def _config() -> AppConfig:
    """Load the repository configuration once per test."""
    return ConfigLoader().load()


def _product(title: str) -> ProductMatch:
    """Build a product match with the given title."""
    return ProductMatch(id=f"id-{title}", title=title)


def _envelope(*titles: str) -> Channel3SearchResponse:
    """Build a search envelope with one product per title."""
    return Channel3SearchResponse(
        products=[_product(title) for title in titles]
    )


class FakeAdapter:
    """Return scripted envelopes or raise scripted unavailability."""

    def __init__(self, script: list[object]) -> None:
        """Store the scripted replies and start with an empty query log."""
        self._script = list(script)
        self.queries: list[str] = []

    def search(self, query: str) -> Channel3SearchResponse:
        """Record the query and return or raise the next scripted item."""
        self.queries.append(query)
        item = self._script.pop(0)
        if isinstance(item, Exception):
            raise item
        assert isinstance(item, Channel3SearchResponse)
        return item


def _node(
    config: AppConfig,
    script: list[object],
    max_searches: int | None = None,
) -> tuple[FindProductsNode, FakeAdapter, ProductSearchSession]:
    """Build a find_products node over a scripted catalogue adapter."""
    adapter = FakeAdapter(script)
    cap = (
        max_searches
        if max_searches is not None
        else config.safety.max_distinct_searches_per_submission
    )
    session = ProductSearchSession(adapter, cap)
    return FindProductsNode(session, config.safety), adapter, session


def test_a_rejected_letter_is_returned_untouched() -> None:
    """Skip a letter already rejected before product search."""
    config = _config()
    node, adapter, _ = _node(config, [])
    state = LetterState(
        raw_input="a letter",
        rejection_message="rejected",
        toys=[ToyExtraction(name="a red fire truck")],
    )
    result = node(state)
    assert result == state
    assert adapter.queries == []


def test_a_letter_without_toys_is_returned_untouched() -> None:
    """Skip product search for a letter that names no toys."""
    config = _config()
    node, adapter, _ = _node(config, [])
    result = node(LetterState(raw_input="a letter"))
    assert result.toys == []
    assert result.product_matches == []
    assert adapter.queries == []


def test_each_leading_toy_maps_to_its_first_product() -> None:
    """Map the first product of each search onto the letter's toys in order."""
    config = _config()
    node, adapter, _ = _node(
        config, [_envelope("Fire Truck", "Other"), _envelope("Teddy Bear")]
    )
    result = node(
        LetterState(
            raw_input="a letter",
            toys=[
                ToyExtraction(name="a red fire truck"),
                ToyExtraction(name="a teddy bear"),
            ],
        )
    )
    assert [match.title for match in result.product_matches] == [
        "Fire Truck",
        "Teddy Bear",
    ]
    assert adapter.queries == ["a red fire truck", "a teddy bear"]


def test_only_the_first_five_toys_are_searched() -> None:
    """Search only the letter's first five toys."""
    config = _config()
    script = [_envelope(f"Product {index}") for index in range(5)]
    node, adapter, _ = _node(config, script)
    toys = [ToyExtraction(name=f"toy {index}") for index in range(6)]
    result = node(LetterState(raw_input="a letter", toys=toys))
    assert len(result.product_matches) == 5
    assert adapter.queries == [f"toy {index}" for index in range(5)]


def test_identical_toys_across_letters_are_searched_once() -> None:
    """Reuse a product found for an identical toy named in a later letter."""
    config = _config()
    node, adapter, _ = _node(config, [_envelope("Fire Truck")])
    first = node(
        LetterState(
            raw_input="first", toys=[ToyExtraction(name="A  Red Fire Truck")]
        )
    )
    second = node(
        LetterState(
            raw_input="second", toys=[ToyExtraction(name="a red fire truck")]
        )
    )
    assert first.product_matches == second.product_matches
    assert adapter.queries == ["A  Red Fire Truck"]


def test_distinct_searches_are_capped_for_the_submission() -> None:
    """Search only up to the submission's distinct search cap."""
    config = _config()
    node, adapter, session = _node(
        config,
        [_envelope("A"), _envelope("B"), _envelope("C")],
        max_searches=2,
    )
    result = node(
        LetterState(
            raw_input="a letter",
            toys=[
                ToyExtraction(name="toy one"),
                ToyExtraction(name="toy two"),
                ToyExtraction(name="toy three"),
            ],
        )
    )
    assert [match.title for match in result.product_matches] == ["A", "B"]
    assert adapter.queries == ["toy one", "toy two"]
    assert session.searches_used == 2


def test_a_catalogue_failure_falls_back_to_no_products() -> None:
    """Leave the letter without products when the catalogue fails."""
    config = _config()
    node, _, session = _node(
        config,
        [ProductSearchUnavailable(ProductSearchFailureReason.TRANSPORT)],
    )
    result = node(
        LetterState(
            raw_input="a letter",
            toys=[ToyExtraction(name="a red fire truck")],
        )
    )
    assert result.product_matches == []
    assert session.available is False


def test_a_later_letter_keeps_the_unavailable_fallback() -> None:
    """Search no further letters once the catalogue is unavailable."""
    config = _config()
    node, adapter, _ = _node(
        config,
        [ProductSearchUnavailable(ProductSearchFailureReason.TRANSPORT)],
    )
    node(LetterState(raw_input="first", toys=[ToyExtraction(name="toy one")]))
    second = node(
        LetterState(raw_input="second", toys=[ToyExtraction(name="toy two")])
    )
    assert second.product_matches == []
    assert adapter.queries == ["toy one"]


def test_a_failure_partway_keeps_the_earlier_products() -> None:
    """Keep the products found before a mid-letter catalogue failure."""
    config = _config()
    node, adapter, _ = _node(
        config,
        [
            _envelope("Fire Truck"),
            ProductSearchUnavailable(ProductSearchFailureReason.TRANSPORT),
        ],
    )
    result = node(
        LetterState(
            raw_input="a letter",
            toys=[
                ToyExtraction(name="a red fire truck"),
                ToyExtraction(name="a teddy bear"),
            ],
        )
    )
    assert [match.title for match in result.product_matches] == ["Fire Truck"]
    assert adapter.queries == ["a red fire truck", "a teddy bear"]


def test_an_empty_search_does_not_stop_later_toys() -> None:
    """Keep searching a letter's toys after one search returns no product."""
    config = _config()
    node, adapter, session = _node(
        config, [_envelope(), _envelope("Teddy Bear")]
    )
    result = node(
        LetterState(
            raw_input="a letter",
            toys=[
                ToyExtraction(name="a red fire truck"),
                ToyExtraction(name="a teddy bear"),
            ],
        )
    )
    assert [match.title for match in result.product_matches] == ["Teddy Bear"]
    assert adapter.queries == ["a red fire truck", "a teddy bear"]
    assert session.available is True
    assert session.searches_used == 2


def test_the_toy_description_is_never_logged(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Log the fallback without leaking the toy description."""
    config = _config()
    node, _, _ = _node(
        config,
        [ProductSearchUnavailable(ProductSearchFailureReason.TRANSPORT)],
    )
    with caplog.at_level("WARNING"):
        node(
            LetterState(
                raw_input="a letter",
                toys=[ToyExtraction(name="a secret teddy bear")],
            )
        )
    assert "a secret teddy bear" not in caplog.text
