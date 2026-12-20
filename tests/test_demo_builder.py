"""Test the one-off demo artifact builder through its fakes."""

import json
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

import pytest

from letters_to_santa_ai.clients.extraction import ExtractionOutcome
from letters_to_santa_ai.clients.product_search_utils import normalize_query
from letters_to_santa_ai.clients.routing import RoadRoute
from letters_to_santa_ai.config import AppConfig, ConfigLoader
from letters_to_santa_ai.schemas import (
    Channel3SearchResponse,
    ExtractionResult,
    GeoCoord,
    LetterImage,
    ProductImage,
    ProductMatch,
    ToyExtraction,
)
from letters_to_santa_ai.secrets import Secrets
from letters_to_santa_ai.services.demo_builder import DemoArtifactBuilder
from letters_to_santa_ai.services.demo_utils import image_file_stem

LETTER = (
    "Dear Santa, I am Aino. I would like a teddy bear. "
    "I live at Rovakatu 1, Rovaniemi, Finland."
)
TOY = "a teddy bear"
ADDRESS = "Rovakatu 1, Rovaniemi, Finland"
IMAGE_URL = "https://cdn.example/bear.png"


class FakeExtraction:
    """Return one fixed extraction result."""

    def extract(self, letter_text: str, image: LetterImage | None) -> ExtractionOutcome:
        """Return the letter's wish and address."""
        result = ExtractionResult(
            is_letter_to_santa=True,
            child_name="Aino",
            toys=[ToyExtraction(name=TOY)],
            address=ADDRESS,
        )
        return ExtractionOutcome(result=result, model="fake", spent_usd=0.0)


class FakeProductSearch:
    """Return one fixed product for every search."""

    def search(self, query: str) -> Channel3SearchResponse:
        """Return the teddy bear product."""
        product = ProductMatch(
            id="p1", title="Teddy Bear", images=[ProductImage(url=IMAGE_URL)]
        )
        return Channel3SearchResponse(products=[product], next_page_token=None)


class GeocodingOnlyExtraction(FakeExtraction):
    """Return one extraction that carries only a map-search address."""

    def extract(self, letter_text: str, image: LetterImage | None) -> ExtractionOutcome:
        """Return the letter's wish with a geocoding address but no address."""
        result = ExtractionResult(
            is_letter_to_santa=True,
            child_name="Aino",
            toys=[ToyExtraction(name=TOY)],
            address=None,
            geocoding_address=ADDRESS,
        )
        return ExtractionOutcome(result=result, model="fake", spent_usd=0.0)


class FakeGeocoder:
    """Return one fixed coordinate for every address."""

    def geocode(self, query: str) -> GeoCoord | None:
        """Return the letter's coordinate."""
        return GeoCoord(latitude=66.5010, longitude=25.7300)


class FakeRouter:
    """Return a straight two-point route for every trip."""

    def route(self, base: GeoCoord, stops: Sequence[GeoCoord]) -> RoadRoute:
        """Return a polyline visiting every stop in order."""
        coordinates = [
            [base.longitude, base.latitude],
            *[[stop.longitude, stop.latitude] for stop in stops],
        ]
        return RoadRoute(
            geometry={"type": "LineString", "coordinates": coordinates},
            order=tuple(range(len(stops))),
        )


class FakeImageFetcher:
    """Return fixed PNG bytes for every image URL."""

    def __call__(self, url: str) -> tuple[bytes, str]:
        """Return one tiny PNG payload."""
        return b"png-bytes", "image/png"


def _config(tmp_path: Path) -> AppConfig:
    """Point the configuration at a temporary demos folder."""
    config = ConfigLoader().load()
    return replace(config, paths=replace(config.paths, demos_dir=tmp_path / "demos"))


def _build(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    extraction: type[FakeExtraction] = FakeExtraction,
) -> AppConfig:
    """Write one letter, run the builder over it, and return the config."""
    config = _config(tmp_path)
    letters = config.paths.demos_dir / "mini" / config.demos.letters_dir
    letters.mkdir(parents=True)
    (letters / f"01{config.demos.letter_suffix}").write_text(LETTER, encoding="utf-8")
    builder = DemoArtifactBuilder(
        config,
        Secrets(openrouter_api_key=None, channel3_token=None),
        FakeImageFetcher(),
    )
    monkeypatch.setattr(builder, "_extraction_client", extraction)
    monkeypatch.setattr(builder, "_product_search_client", FakeProductSearch)
    monkeypatch.setattr(builder, "_geocoder", FakeGeocoder)
    monkeypatch.setattr(builder, "_routing_client", FakeRouter)
    builder.build_all()
    return config


def test_writes_the_extraction_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Write one extraction snapshot per letter."""
    config = _build(tmp_path, monkeypatch)
    snapshot = (
        config.paths.demos_dir
        / "mini"
        / config.demos.extraction_dir
        / f"01{config.demos.extraction_suffix}"
    )
    extraction = ExtractionResult.model_validate(
        json.loads(snapshot.read_text(encoding="utf-8"))
    )
    assert extraction.child_name == "Aino"
    assert extraction.address == ADDRESS


def test_writes_the_product_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Write each distinct toy search and its best match."""
    config = _build(tmp_path, monkeypatch)
    payload = json.loads(
        (config.paths.demos_dir / "mini" / config.demos.products_file).read_text(
            encoding="utf-8"
        )
    )
    assert list(payload["products"]) == [normalize_query(TOY)]
    assert payload["products"][normalize_query(TOY)]["title"] == "Teddy Bear"


def test_writes_the_geocodes_and_route(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Write the geocoded address and its car route."""
    config = _build(tmp_path, monkeypatch)
    directory = config.paths.demos_dir / "mini"
    geocodes = json.loads(
        (directory / config.demos.geocodes_file).read_text(encoding="utf-8")
    )
    assert list(geocodes["geocodes"]) == [ADDRESS]
    route = json.loads(
        (directory / config.demos.route_file).read_text(encoding="utf-8")
    )
    assert route["mode"] == "car"
    assert route["order"] == [0]
    assert route["geometry"]["type"] == "LineString"


def test_writes_geocodes_for_a_geocoding_only_address(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Write the geocodes when a letter carries only a map-search address."""
    config = _build(tmp_path, monkeypatch, GeocodingOnlyExtraction)
    geocodes = json.loads(
        (
            config.paths.demos_dir / "mini" / config.demos.geocodes_file
        ).read_text(encoding="utf-8")
    )
    assert list(geocodes["geocodes"]) == [ADDRESS]


def test_caches_the_product_image(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Download and cache each product image under its hashed name."""
    config = _build(tmp_path, monkeypatch)
    images = config.paths.demos_dir / "mini" / config.demos.images_dir
    stem = image_file_stem(IMAGE_URL, config.demos.image_name_characters)
    assert (images / f"{stem}.png").read_bytes() == b"png-bytes"


def test_writes_the_manifest(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Write the manifest listing the discovered demo and its letter count."""
    config = _build(tmp_path, monkeypatch)
    payload = json.loads(
        (config.paths.demos_dir / config.demos.manifest_file).read_text(
            encoding="utf-8"
        )
    )
    assert payload == {"demos": [{"id": "mini", "letter_count": 1}]}
