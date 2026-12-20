"""Test the committed demo artifacts against their schemas and snapshots."""

import json
from pathlib import Path

import pytest

from letters_to_santa_ai.clients.geocoding_utils import normalize_address
from letters_to_santa_ai.clients.product_search_utils import normalize_query
from letters_to_santa_ai.clients.routing_utils import (
    build_sleigh_geometry,
    optimize_sleigh_order,
)
from letters_to_santa_ai.config import AppConfig, ConfigLoader
from letters_to_santa_ai.schemas import ExtractionResult, GeoCoord
from letters_to_santa_ai.services.demo_catalog import DemoArtifacts, DemoCatalog
from letters_to_santa_ai.services.demo_utils import product_image_urls
from letters_to_santa_ai.workflow.route import RouteMode

EXPECTED_COUNTS = {
    "sleigh-batch": 5,
    "car-batch": 3,
    "car-single": 1,
    "no-address": 1,
    "heart": 1,
}


def _config() -> AppConfig:
    """Load the repository configuration."""
    return ConfigLoader().load()


def _catalog() -> DemoCatalog:
    """Build a catalog over the repository demos."""
    config = _config()
    return DemoCatalog(config.paths.demos_dir, config.demos, config.notices)


def _base() -> GeoCoord:
    """Return the configured base of operations."""
    default_base = _config().routing.default_base
    return GeoCoord(latitude=default_base.latitude, longitude=default_base.longitude)


def _stops(artifacts: DemoArtifacts) -> list[GeoCoord]:
    """Collect the demo's geocoded stops in letter order."""
    stops: list[GeoCoord] = []
    for letter in artifacts.letters:
        address = letter.extraction.geocodable_address
        if address is None:
            continue
        coordinate = artifacts.geocodes.get(normalize_address(address))
        if coordinate is not None:
            stops.append(coordinate)
    return stops


@pytest.mark.parametrize("demo_id", sorted(EXPECTED_COUNTS))
def test_manifest_matches_the_demo_folders(demo_id: str) -> None:
    """List each demo in the manifest with its committed letter count."""
    summaries = {summary.id: summary.letter_count for summary in _catalog().list_demos()}
    assert summaries == EXPECTED_COUNTS
    assert _catalog().discover() == _catalog().list_demos()


@pytest.mark.parametrize("demo_id", sorted(EXPECTED_COUNTS))
def test_every_letter_has_a_valid_snapshot(demo_id: str) -> None:
    """Parse one extraction snapshot for every committed letter."""
    artifacts = _catalog().load(demo_id)
    assert len(artifacts.letters) == EXPECTED_COUNTS[demo_id]
    for letter in artifacts.letters:
        assert letter.raw_input
        assert isinstance(letter.extraction, ExtractionResult)


@pytest.mark.parametrize("demo_id", sorted(EXPECTED_COUNTS))
def test_products_cover_every_letter_toy(demo_id: str) -> None:
    """Index every searched toy of the demo's letters."""
    artifacts = _catalog().load(demo_id)
    for letter in artifacts.letters:
        for toy in letter.extraction.toys:
            assert normalize_query(toy.name) in artifacts.products


@pytest.mark.parametrize("demo_id", ["car-batch", "car-single", "sleigh-batch"])
def test_demos_with_addresses_have_geocodes_and_route(demo_id: str) -> None:
    """Commit geocodes and a route when a demo has an address."""
    config = _config()
    directory = config.paths.demos_dir / demo_id
    assert (directory / config.demos.geocodes_file).is_file()
    assert (directory / config.demos.route_file).is_file()
    artifacts = _catalog().load(demo_id)
    assert artifacts.geocodes
    assert artifacts.route is not None


@pytest.mark.parametrize("demo_id", ["no-address", "heart"])
def test_demos_without_addresses_have_no_geocodes_or_route(demo_id: str) -> None:
    """Omit geocodes and route when a demo has no address."""
    config = _config()
    directory = config.paths.demos_dir / demo_id
    assert not (directory / config.demos.geocodes_file).exists()
    assert not (directory / config.demos.route_file).exists()
    artifacts = _catalog().load(demo_id)
    assert artifacts.geocodes == {}
    assert artifacts.route is None


def test_car_route_is_a_line_string() -> None:
    """Serve a car demo's route as one polyline."""
    artifacts = _catalog().load("car-single")
    assert artifacts.route is not None
    assert artifacts.route.mode is RouteMode.XMAS_CAR
    assert artifacts.route.geometry["type"] == "LineString"


def test_sleigh_route_matches_the_rebuilt_geometry() -> None:
    """Rebuild the sleigh demo's arc geometry and travel order deterministically."""
    config = _config()
    artifacts = _catalog().load("sleigh-batch")
    assert artifacts.route is not None
    assert artifacts.route.mode is RouteMode.SLEIGH_MODE
    stops = _stops(artifacts)
    order = optimize_sleigh_order(_base(), stops, config.routing.earth_radius_km)
    assert artifacts.route.order == order
    ordered = [stops[index] for index in order]
    geometry = build_sleigh_geometry(
        _base(), ordered, config.routing.sleigh_arc_vertices
    )
    assert artifacts.route.geometry == geometry
    assert artifacts.route.geometry["type"] == "MultiLineString"


@pytest.mark.parametrize("demo_id", sorted(EXPECTED_COUNTS))
def test_geocodes_cover_every_letter_address(demo_id: str) -> None:
    """Index every letter's geocodable address of a demo that has geocodes."""
    artifacts = _catalog().load(demo_id)
    for letter in artifacts.letters:
        address = letter.extraction.geocodable_address
        if address is not None:
            assert normalize_address(address) in artifacts.geocodes


@pytest.mark.parametrize("demo_id", sorted(EXPECTED_COUNTS))
def test_demo_snapshots_carry_the_map_search_address(demo_id: str) -> None:
    """Keep the committed snapshots faithful to the model's map-search field."""
    artifacts = _catalog().load(demo_id)
    for letter in artifacts.letters:
        assert letter.extraction.geocoding_address == letter.extraction.address


@pytest.mark.parametrize("demo_id", sorted(EXPECTED_COUNTS))
def test_every_product_image_is_cached(demo_id: str) -> None:
    """Resolve each product image URL to a committed file with bytes."""
    artifacts = _catalog().load(demo_id)
    expected = {
        url
        for product in artifacts.products.values()
        if product is not None
        for url in product_image_urls(product)
    }
    assert set(artifacts.images) == expected
    assert all(path.is_file() for path in artifacts.images.values())


def test_route_order_indexes_letter_order_stops() -> None:
    """Keep a route's committed order within the letter-order stop count."""
    for demo_id in ("car-batch", "sleigh-batch"):
        artifacts = _catalog().load(demo_id)
        assert artifacts.route is not None
        stops = _stops(artifacts)
        assert sorted(artifacts.route.order) == list(range(len(stops)))


def test_artifacts_are_plain_json() -> None:
    """Keep every committed artifact readable JSON."""
    config = _config()
    for demo_id in EXPECTED_COUNTS:
        directory = config.paths.demos_dir / demo_id
        for path in directory.rglob("*.json"):
            json.loads(Path(path).read_text(encoding="utf-8"))
