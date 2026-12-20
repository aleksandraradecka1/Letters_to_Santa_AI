"""Test the per-submission product search session's reuse, cap, and fallback."""

from letters_to_santa_ai.clients.product_search import (
    ProductSearchFailureReason,
    ProductSearchSession,
    ProductSearchUnavailable,
)
from letters_to_santa_ai.schemas import Channel3SearchResponse, ProductMatch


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


def test_identical_toys_are_searched_once() -> None:
    """Search one distinct toy once and reuse the result for identical names."""
    adapter = FakeAdapter([_envelope("Fire Truck")])
    session = ProductSearchSession(adapter, 20)
    first = session.search("  a red fire truck ")
    second = session.search("A Red Fire Truck")
    assert first == second
    assert adapter.queries == ["a red fire truck"]
    assert session.searches_used == 1


def test_the_first_product_of_a_search_is_chosen() -> None:
    """Keep only the first product returned for a toy's search."""
    adapter = FakeAdapter([_envelope("Fire Truck", "Other Truck")])
    session = ProductSearchSession(adapter, 20)
    assert session.search("a red fire truck") == _product("Fire Truck")


def test_a_search_without_products_maps_to_nothing() -> None:
    """Map an empty search result to no product."""
    adapter = FakeAdapter([_envelope()])
    session = ProductSearchSession(adapter, 20)
    assert session.search("a red fire truck") is None
    assert session.searches_used == 1


def test_distinct_searches_are_capped() -> None:
    """Stop searching once the submission reaches its distinct search cap."""
    adapter = FakeAdapter([_envelope("A"), _envelope("B")])
    session = ProductSearchSession(adapter, 2)
    assert session.search("toy one") == _product("A")
    assert session.search("toy two") == _product("B")
    assert session.search("toy three") is None
    assert adapter.queries == ["toy one", "toy two"]
    assert session.searches_used == 2


def test_a_catalogue_failure_makes_the_session_unavailable() -> None:
    """Stop searching after a catalogue failure and report unavailability."""
    adapter = FakeAdapter(
        [ProductSearchUnavailable(ProductSearchFailureReason.TRANSPORT)]
    )
    session = ProductSearchSession(adapter, 20)
    assert session.search("toy one") is None
    assert session.available is False
    assert session.search("toy two") is None
    assert adapter.queries == ["toy one"]


def test_a_blank_description_is_not_searched() -> None:
    """Skip a toy whose description is blank."""
    adapter = FakeAdapter([])
    session = ProductSearchSession(adapter, 20)
    assert session.search("   ") is None
    assert adapter.queries == []
    assert session.searches_used == 0
