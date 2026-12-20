"""Read the committed demo letters and their prepared artifacts from disk."""

import json
import logging
from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError

from letters_to_santa_ai.clients.geocoding_utils import normalize_address
from letters_to_santa_ai.clients.product_search_utils import normalize_query
from letters_to_santa_ai.config import DemosConfig, NoticesConfig
from letters_to_santa_ai.schemas import ExtractionResult, GeoCoord, ProductMatch
from letters_to_santa_ai.services.demo_utils import (
    image_file_stem,
    letter_files,
    product_image_urls,
)
from letters_to_santa_ai.workflow.route import RouteMode

LOGGER = logging.getLogger(__name__)


class DemoUnavailable(Exception):
    """Signal that a demo or one of its committed artifacts is missing or corrupt."""

    def __init__(self, detail: str, notice: str) -> None:
        """Store the internal reason and the message shown for the demo letter."""
        self.detail = detail
        self.notice = notice
        super().__init__(detail)


@dataclass(frozen=True)
class DemoSummary:
    """Name one committed demo and its letter count."""

    id: str
    letter_count: int


@dataclass(frozen=True)
class DemoLetterArtifacts:
    """Hold one demo letter's text and its extraction snapshot."""

    raw_input: str
    extraction: ExtractionResult


@dataclass(frozen=True)
class DemoRouteRecord:
    """Hold a demo's committed travel mode, stop order and geometry."""

    mode: RouteMode
    order: tuple[int, ...]
    geometry: dict[str, object]


@dataclass(frozen=True)
class DemoArtifacts:
    """Hold everything a demo needs to run without any live call."""

    demo_id: str
    directory: Path
    letters: tuple[DemoLetterArtifacts, ...]
    products: dict[str, ProductMatch | None]
    geocodes: dict[str, GeoCoord | None]
    route: DemoRouteRecord | None
    images: dict[str, Path]


class DemoCatalog:
    """List committed demos and load their artifacts without touching the network."""

    def __init__(
        self, demos_dir: Path, demos: DemosConfig, notices: NoticesConfig
    ) -> None:
        """Keep the demos folder, the artifact layout, and the notice templates."""
        self._demos_dir = Path(demos_dir)
        self._demos = demos
        self._notices = notices

    def list_demos(self) -> tuple[DemoSummary, ...]:
        """Read the committed manifest and return its demo summaries."""
        payload = self._read_json(self._demos_dir / self._demos.manifest_file)
        root = self._require_mapping(payload, self._demos.manifest_file)
        entries = self._require_list(root.get("demos"), "manifest demos")
        return tuple(
            self._parse_summary(entry, index) for index, entry in enumerate(entries)
        )

    def discover(self) -> tuple[DemoSummary, ...]:
        """Scan the demos folder and count each demo's committed letters."""
        if not self._demos_dir.is_dir():
            return ()
        summaries: list[DemoSummary] = []
        for directory in sorted(self._demos_dir.iterdir()):
            letters_dir = directory / self._demos.letters_dir
            if directory.is_dir() and letters_dir.is_dir():
                summaries.append(
                    DemoSummary(
                        id=directory.name,
                        letter_count=len(
                            letter_files(letters_dir, self._demos.letter_suffix)
                        ),
                    )
                )
        return tuple(summaries)

    def load(self, demo_id: str) -> DemoArtifacts:
        """Load and validate one demo's committed artifacts."""
        directory = self._demos_dir / demo_id
        letters_dir = directory / self._demos.letters_dir
        if not letters_dir.is_dir():
            raise self._fail(f"demo {demo_id} has no letters folder")
        paths = letter_files(letters_dir, self._demos.letter_suffix)
        letters = tuple(self._load_letter(directory, path) for path in paths)
        if not letters:
            raise self._fail(f"demo {demo_id} has no letters")
        products = self._load_products(directory)
        geocodes = self._load_geocodes(directory)
        route = self._load_route(directory)
        self._verify_route(demo_id, letters, geocodes, route)
        images = self._load_images(directory, products)
        LOGGER.info("Loaded the %s demo with %d letters.", demo_id, len(letters))
        return DemoArtifacts(
            demo_id=demo_id,
            directory=directory,
            letters=letters,
            products=products,
            geocodes=geocodes,
            route=route,
            images=images,
        )

    def _verify_route(
        self,
        demo_id: str,
        letters: tuple[DemoLetterArtifacts, ...],
        geocodes: dict[str, GeoCoord | None],
        route: DemoRouteRecord | None,
    ) -> None:
        """Check that the committed route matches the letters' geocoded stops."""
        expected = list(range(self._stop_count(letters, geocodes)))
        if route is None:
            if expected:
                raise self._fail(f"demo {demo_id} is missing its route")
            return
        if not expected or sorted(route.order) != expected:
            raise self._fail(f"demo {demo_id} route does not match its stops")

    def _stop_count(
        self,
        letters: tuple[DemoLetterArtifacts, ...],
        geocodes: dict[str, GeoCoord | None],
    ) -> int:
        """Count the letters whose address was geocoded."""
        count = 0
        for letter in letters:
            address = (
                letter.extraction.geocoding_address or letter.extraction.address
            )
            if address is not None:
                count += 1 if geocodes.get(normalize_address(address)) else 0
        return count

    def _load_letter(self, directory: Path, letter_path: Path) -> DemoLetterArtifacts:
        """Read one letter and its extraction snapshot."""
        raw_input = letter_path.read_text(encoding="utf-8")
        snapshot = (
            directory
            / self._demos.extraction_dir
            / (letter_path.stem + self._demos.extraction_suffix)
        )
        payload = self._read_json(snapshot)
        try:
            extraction = ExtractionResult.model_validate(payload)
        except ValidationError as error:
            raise self._fail(f"letter snapshot {snapshot.name} is not valid") from error
        return DemoLetterArtifacts(raw_input=raw_input, extraction=extraction)

    def _load_products(self, directory: Path) -> dict[str, ProductMatch | None]:
        """Read the demo's product snapshot keyed by normalized toy name."""
        name = self._demos.products_file
        root = self._require_mapping(self._read_json(directory / name), name)
        section = self._require_mapping(root.get("products"), f"{name} products")
        products: dict[str, ProductMatch | None] = {}
        for key, value in section.items():
            products[normalize_query(key)] = self._parse_product(value, key)
        return products

    def _load_geocodes(self, directory: Path) -> dict[str, GeoCoord | None]:
        """Read the demo's geocode snapshot keyed by normalized address."""
        name = self._demos.geocodes_file
        path = directory / name
        if not path.is_file():
            return {}
        root = self._require_mapping(self._read_json(path), name)
        section = self._require_mapping(root.get("geocodes"), f"{name} geocodes")
        geocodes: dict[str, GeoCoord | None] = {}
        for key, value in section.items():
            geocodes[normalize_address(key)] = self._parse_coord(value, key)
        return geocodes

    def _load_route(self, directory: Path) -> DemoRouteRecord | None:
        """Read the demo's route snapshot when it has one."""
        name = self._demos.route_file
        path = directory / name
        if not path.is_file():
            return None
        root = self._require_mapping(self._read_json(path), name)
        mode = self._parse_mode(root.get("mode"), f"{name} mode")
        order = tuple(self._parse_order(root.get("order"), f"{name} order"))
        geometry = self._require_geometry(root.get("geometry"), f"{name} geometry")
        return DemoRouteRecord(mode=mode, order=order, geometry=geometry)

    def _load_images(
        self, directory: Path, products: dict[str, ProductMatch | None]
    ) -> dict[str, Path]:
        """Map every cached product image URL to its local file."""
        images_dir = directory / self._demos.images_dir
        characters = self._demos.image_name_characters
        images: dict[str, Path] = {}
        for product in products.values():
            if product is None:
                continue
            for url in product_image_urls(product):
                found = sorted(images_dir.glob(f"{image_file_stem(url, characters)}.*"))
                if not found:
                    raise self._fail(f"the cached image for {url} is missing")
                images[url] = found[0]
        return images

    def _parse_summary(self, entry: object, index: int) -> DemoSummary:
        """Validate one manifest entry into a demo summary."""
        context = f"manifest demos[{index}]"
        record = self._require_mapping(entry, context)
        return DemoSummary(
            id=self._require_str(record.get("id"), f"{context} id"),
            letter_count=self._require_int(
                record.get("letter_count"), f"{context} letter_count"
            ),
        )

    def _parse_product(self, value: object, context: str) -> ProductMatch | None:
        """Validate one product snapshot entry, or None when the toy had no match."""
        if value is None:
            return None
        try:
            return ProductMatch.model_validate(value)
        except ValidationError as error:
            raise self._fail(f"product {context} is not valid") from error

    def _parse_coord(self, value: object, context: str) -> GeoCoord | None:
        """Validate one geocode snapshot entry, or None when the address was unmatched."""
        if value is None:
            return None
        try:
            return GeoCoord.model_validate(value)
        except ValidationError as error:
            raise self._fail(f"geocode {context} is not valid") from error

    def _parse_mode(self, value: object, context: str) -> RouteMode:
        """Validate one route travel mode."""
        text = self._require_str(value, context)
        try:
            return RouteMode(text)
        except ValueError as error:
            raise self._fail(f"{context} is not a known travel mode") from error

    def _parse_order(self, value: object, context: str) -> list[int]:
        """Validate a route's stop order as a list of integers."""
        items = self._require_list(value, context)
        return [
            self._require_int(item, f"{context}[{index}]")
            for index, item in enumerate(items)
        ]

    def _read_json(self, path: Path) -> object:
        """Read and parse one JSON artifact, reporting failures as demo errors."""
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as error:
            raise self._fail(f"could not read {path.name}") from error
        try:
            return json.loads(text)
        except json.JSONDecodeError as error:
            raise self._fail(f"{path.name} is not valid JSON") from error

    def _require_geometry(self, value: object, context: str) -> dict[str, object]:
        """Require a GeoJSON geometry with a type and coordinates."""
        geometry = self._require_mapping(value, context)
        self._require_str(geometry.get("type"), f"{context} type")
        self._require_list(geometry.get("coordinates"), f"{context} coordinates")
        return geometry

    def _require_mapping(self, value: object, context: str) -> dict[str, object]:
        """Require a string-keyed JSON object."""
        if not isinstance(value, dict):
            raise self._fail(f"{context} must be an object")
        result: dict[str, object] = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise self._fail(f"{context} keys must be strings")
            result[key] = item
        return result

    def _require_list(self, value: object, context: str) -> list[object]:
        """Require a JSON array."""
        if not isinstance(value, list):
            raise self._fail(f"{context} must be a list")
        return value

    def _require_str(self, value: object, context: str) -> str:
        """Require a non-empty string."""
        if not isinstance(value, str) or not value:
            raise self._fail(f"{context} must be a non-empty string")
        return value

    def _require_int(self, value: object, context: str) -> int:
        """Require an integer."""
        if isinstance(value, bool) or not isinstance(value, int):
            raise self._fail(f"{context} must be an integer")
        return value

    def _fail(self, detail: str) -> DemoUnavailable:
        """Build the demo-unavailable error with the exact message for the letter."""
        return DemoUnavailable(detail, self._notices.demo_unavailable)
