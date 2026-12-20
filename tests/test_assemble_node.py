"""Test the assemble node's no-address fan-out and route delegation."""

from collections.abc import Sequence

from letters_to_santa_ai.clients.routing import RoadRoute
from letters_to_santa_ai.config import AppConfig, ConfigLoader
from letters_to_santa_ai.schemas import GeoCoord, LetterState, ProductMatch, ToyExtraction
from letters_to_santa_ai.workflow.assemble import AssembleNode
from letters_to_santa_ai.workflow.route import RouteMode, RouteNode

BASE = GeoCoord(latitude=66.5039, longitude=25.7294)
NEAR = GeoCoord(latitude=66.51, longitude=25.75)
FAR = GeoCoord(latitude=60.1699, longitude=24.9384)
ROAD_GEOMETRY = {
    "type": "LineString",
    "coordinates": [[25.7294, 66.5039], [25.75, 66.51]],
}


class FakeRouter:
    """Record routing calls and return a fixed road route."""

    def __init__(self) -> None:
        """Start with no recorded calls."""
        self.calls: list[tuple[GeoCoord, tuple[GeoCoord, ...]]] = []

    def route(self, base: GeoCoord, stops: Sequence[GeoCoord]) -> RoadRoute:
        """Record the call and return a road route over the stops."""
        self.calls.append((base, tuple(stops)))
        return RoadRoute(geometry=ROAD_GEOMETRY, order=tuple(range(len(stops))))


def _config() -> AppConfig:
    """Load the repository config."""
    return ConfigLoader().load()


def _assemble(config: AppConfig, router: FakeRouter) -> AssembleNode:
    """Build an assemble node over the given router."""
    route_node = RouteNode(router, config.safety, config.routing, config.notices)
    return AssembleNode(route_node, config.notices)


def test_routes_when_a_letter_has_an_address() -> None:
    """Build a route when at least one letter carries a geocoded address."""
    config = _config()
    router = FakeRouter()
    letters = [LetterState(raw_input="hello", geocoded_address=NEAR)]
    result = _assemble(config, router)(letters, BASE)
    assert result.route is not None
    assert result.route.mode is RouteMode.XMAS_CAR
    assert router.calls == [(BASE, (NEAR,))]
    assert config.notices.no_address not in result.notices


def test_no_address_fans_out_to_no_route() -> None:
    """Skip the route and note the missing address when no address is geocoded."""
    config = _config()
    router = FakeRouter()
    letters = [
        LetterState(
            raw_input="hello",
            toys=[ToyExtraction(name="teddy bear")],
            product_matches=[ProductMatch(id="p1", title="Teddy Bear")],
        )
    ]
    result = _assemble(config, router)(letters, BASE)
    assert result.route is None
    assert router.calls == []
    assert config.notices.no_address in result.notices
    assert len(result.letters[0].product_matches) == 1


def test_empty_submission_has_no_route() -> None:
    """Skip the route when there are no letters at all."""
    config = _config()
    router = FakeRouter()
    result = _assemble(config, router)([], BASE)
    assert result.route is None
    assert router.calls == []
    assert config.notices.no_address not in result.notices


def test_a_wish_only_letter_skips_the_no_address_notice() -> None:
    """Leave the notice out for a letter with only emotional wishes."""
    config = _config()
    router = FakeRouter()
    letters = [
        LetterState(raw_input="hello", rejection_message=config.notices.emotional_wish)
    ]
    result = _assemble(config, router)(letters, BASE)
    assert result.route is None
    assert config.notices.no_address not in result.notices


def test_collects_stops_only_from_letters_with_addresses() -> None:
    """Route through the near addresses found and ignore letters without one."""
    config = _config()
    router = FakeRouter()
    also_near = GeoCoord(latitude=66.49, longitude=25.70)
    letters = [
        LetterState(raw_input="a", geocoded_address=NEAR),
        LetterState(raw_input="b"),
        LetterState(raw_input="c", geocoded_address=also_near),
    ]
    result = _assemble(config, router)(letters, BASE)
    assert router.calls == [(BASE, (NEAR, also_near))]
    assert result.route is not None
    assert result.route.mode is RouteMode.XMAS_CAR
    assert config.notices.no_address not in result.notices


def test_a_far_stop_switches_the_whole_route_to_sleigh() -> None:
    """Send the whole route by sleigh when any stop is far away."""
    config = _config()
    router = FakeRouter()
    letters = [
        LetterState(raw_input="a", geocoded_address=NEAR),
        LetterState(raw_input="b", geocoded_address=FAR),
    ]
    result = _assemble(config, router)(letters, BASE)
    assert router.calls == []
    assert result.route is not None
    assert result.route.mode is RouteMode.SLEIGH_MODE
    assert config.notices.no_address not in result.notices


def test_passes_existing_notices_through() -> None:
    """Keep earlier notices and append the no-address notice after them."""
    config = _config()
    router = FakeRouter()
    letters = [LetterState(raw_input="a", toys=[ToyExtraction(name="teddy bear")])]
    result = _assemble(config, router)(letters, BASE, ["first"])
    assert result.notices == ("first", config.notices.no_address)
