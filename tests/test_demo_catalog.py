"""Test the committed demo catalog's listing, loading and validation."""

import json
import shutil
from pathlib import Path

import pytest

from letters_to_santa_ai.config import AppConfig, ConfigLoader, DemosConfig
from letters_to_santa_ai.services.demo_catalog import DemoCatalog, DemoUnavailable
from letters_to_santa_ai.services.demo_utils import product_image_urls
from letters_to_santa_ai.workflow.route import RouteMode


def _config() -> AppConfig:
    """Load the repository configuration."""
    return ConfigLoader().load()


def _catalog(root: Path | None = None) -> DemoCatalog:
    """Build a catalog over the repository demos or a temporary root."""
    config = _config()
    directory = config.paths.demos_dir if root is None else root
    return DemoCatalog(directory, config.demos, config.notices)


def _copy_demo(tmp_path: Path, demo_id: str) -> Path:
    """Copy one committed demo into a temporary demos root."""
    config = _config()
    root = tmp_path / "demos"
    target = root / demo_id
    shutil.copytree(config.paths.demos_dir / demo_id, target)
    return root


def _write_minimal_demo(root: Path, demos: DemosConfig) -> Path:
    """Write a minimal valid demo folder under a temporary root."""
    directory = root / "mini"
    letters = directory / demos.letters_dir
    letters.mkdir(parents=True)
    (letters / f"01{demos.letter_suffix}").write_text(
        "Hello Santa,\n", encoding="utf-8"
    )
    extraction = directory / demos.extraction_dir
    extraction.mkdir()
    snapshot = {
        "is_letter_to_santa": True,
        "child_name": "Mini",
        "toys": [],
        "address": None,
    }
    (extraction / f"01{demos.extraction_suffix}").write_text(
        json.dumps(snapshot), encoding="utf-8"
    )
    (directory / demos.products_file).write_text(
        json.dumps({"products": {}}), encoding="utf-8"
    )
    return directory


def test_lists_the_committed_demos() -> None:
    """List the five demos with their letter counts."""
    summaries = _catalog().list_demos()
    assert [(summary.id, summary.letter_count) for summary in summaries] == [
        ("car-batch", 3),
        ("car-single", 1),
        ("heart", 1),
        ("no-address", 1),
        ("sleigh-batch", 5),
    ]


def test_discover_matches_the_manifest() -> None:
    """Discover the same demos that the manifest lists."""
    catalog = _catalog()
    assert catalog.discover() == catalog.list_demos()


def test_loads_a_batch_demo_with_products_route_and_geocodes() -> None:
    """Load a car demo with its letters, products, geocodes and route."""
    artifacts = _catalog().load("car-batch")
    assert artifacts.demo_id == "car-batch"
    assert len(artifacts.letters) == 3
    assert all(letter.raw_input for letter in artifacts.letters)
    assert all(letter.extraction.toys for letter in artifacts.letters)
    assert artifacts.products
    assert len(artifacts.geocodes) == 3
    assert artifacts.route is not None
    assert artifacts.route.mode is RouteMode.XMAS_CAR


def test_loads_a_demo_without_an_address() -> None:
    """Load a demo that has neither geocodes nor a route."""
    artifacts = _catalog().load("no-address")
    assert len(artifacts.letters) == 1
    assert artifacts.geocodes == {}
    assert artifacts.route is None
    assert artifacts.products


def test_resolves_cached_images_for_every_product_url() -> None:
    """Resolve each product image URL to a committed file."""
    artifacts = _catalog().load("car-batch")
    expected = {
        url
        for product in artifacts.products.values()
        if product is not None
        for url in product_image_urls(product)
    }
    assert expected
    assert set(artifacts.images) == expected
    assert all(path.is_file() for path in artifacts.images.values())


def test_unknown_demo_is_unavailable() -> None:
    """Report an unknown demo id as unavailable."""
    with pytest.raises(DemoUnavailable):
        _catalog().load("no-such-demo")


def test_missing_manifest_is_unavailable(tmp_path: Path) -> None:
    """Report a missing manifest as unavailable."""
    with pytest.raises(DemoUnavailable):
        _catalog(tmp_path / "demos").list_demos()


def test_missing_extraction_snapshot_is_unavailable(tmp_path: Path) -> None:
    """Report a demo letter without its snapshot as unavailable."""
    root = _copy_demo(tmp_path, "car-single")
    config = _config()
    snapshot = (
        root
        / "car-single"
        / config.demos.extraction_dir
        / f"01{config.demos.extraction_suffix}"
    )
    snapshot.unlink()
    with pytest.raises(DemoUnavailable):
        _catalog(root).load("car-single")


def test_corrupt_snapshot_is_unavailable(tmp_path: Path) -> None:
    """Report a demo letter whose snapshot is not valid JSON as unavailable."""
    root = _copy_demo(tmp_path, "car-single")
    config = _config()
    snapshot = (
        root
        / "car-single"
        / config.demos.extraction_dir
        / f"01{config.demos.extraction_suffix}"
    )
    snapshot.write_text("{not json", encoding="utf-8")
    with pytest.raises(DemoUnavailable):
        _catalog(root).load("car-single")


def test_invalid_snapshot_shape_is_unavailable(tmp_path: Path) -> None:
    """Report a demo letter whose snapshot has the wrong shape as unavailable."""
    root = _copy_demo(tmp_path, "car-single")
    config = _config()
    snapshot = (
        root
        / "car-single"
        / config.demos.extraction_dir
        / f"01{config.demos.extraction_suffix}"
    )
    snapshot.write_text(json.dumps({"nonsense": True}), encoding="utf-8")
    with pytest.raises(DemoUnavailable):
        _catalog(root).load("car-single")


def test_missing_products_file_is_unavailable(tmp_path: Path) -> None:
    """Report a demo without its product snapshot as unavailable."""
    root = _copy_demo(tmp_path, "car-single")
    (root / "car-single" / _config().demos.products_file).unlink()
    with pytest.raises(DemoUnavailable):
        _catalog(root).load("car-single")


def test_minimal_demo_loads(tmp_path: Path) -> None:
    """Load a minimal demo that needs no geocodes or route."""
    config = _config()
    root = tmp_path / "demos"
    _write_minimal_demo(root, config.demos)
    artifacts = DemoCatalog(root, config.demos, config.notices).load("mini")
    assert len(artifacts.letters) == 1
    assert artifacts.route is None
    assert artifacts.geocodes == {}


def test_demo_unavailable_notice_text() -> None:
    """Carry the exact demo-unavailable message in the configuration."""
    assert (
        _config().notices.demo_unavailable
        == "This demo letter is unavailable right now — please try another"
    )


def test_unavailable_error_carries_the_exact_notice() -> None:
    """Offer the exact demo-unavailable message on the raised error."""
    config = _config()
    with pytest.raises(DemoUnavailable) as error:
        _catalog().load("no-such-demo")
    assert error.value.notice == config.notices.demo_unavailable


def test_stop_count_follows_the_geocoding_address(tmp_path: Path) -> None:
    """Count a demo stop from the map-search address when it differs."""
    root = _copy_demo(tmp_path, "car-single")
    config = _config()
    snapshot = (
        root
        / "car-single"
        / config.demos.extraction_dir
        / f"01{config.demos.extraction_suffix}"
    )
    payload = json.loads(snapshot.read_text(encoding="utf-8"))
    payload["address"] = "A roundabout way of saying the same place"
    payload["geocoding_address"] = "Kairatie 50, Rovaniemi, Finland"
    snapshot.write_text(json.dumps(payload), encoding="utf-8")
    artifacts = _catalog(root).load("car-single")
    assert len(artifacts.geocodes) == 1
    assert artifacts.route is not None


def test_missing_route_is_unavailable(tmp_path: Path) -> None:
    """Report a demo with geocoded addresses but no route as unavailable."""
    root = _copy_demo(tmp_path, "car-single")
    (root / "car-single" / _config().demos.route_file).unlink()
    with pytest.raises(DemoUnavailable):
        _catalog(root).load("car-single")


def test_route_order_mismatch_is_unavailable(tmp_path: Path) -> None:
    """Report a route whose stop order does not match the demo's stops."""
    root = _copy_demo(tmp_path, "car-single")
    config = _config()
    route_path = root / "car-single" / config.demos.route_file
    payload = json.loads(route_path.read_text(encoding="utf-8"))
    payload["order"] = [7]
    route_path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(DemoUnavailable):
        _catalog(root).load("car-single")


def test_invalid_route_geometry_is_unavailable(tmp_path: Path) -> None:
    """Report a route without GeoJSON coordinates as unavailable."""
    root = _copy_demo(tmp_path, "car-single")
    config = _config()
    payload = {"mode": "car", "order": [0], "geometry": {}}
    route_path = root / "car-single" / config.demos.route_file
    route_path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(DemoUnavailable):
        _catalog(root).load("car-single")


def test_missing_cached_image_is_unavailable(tmp_path: Path) -> None:
    """Report a product image that has no cached file as unavailable."""
    root = _copy_demo(tmp_path, "car-single")
    catalog = _catalog(root)
    artifacts = catalog.load("car-single")
    assert artifacts.images
    for path in artifacts.images.values():
        path.unlink()
    with pytest.raises(DemoUnavailable):
        catalog.load("car-single")
