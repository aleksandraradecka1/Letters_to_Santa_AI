"""Produce each committed demo's artifacts once, from the live services."""

import json
import logging
from collections.abc import Callable
from pathlib import Path

import requests

from letters_to_santa_ai.bootstrap import ApplicationBootstrapper
from letters_to_santa_ai.clients.extraction import (
    ExtractionClient,
    ExtractionFailed,
    ExtractionOutcome,
)
from letters_to_santa_ai.clients.geocoding import (
    GeocoderAdapter,
    GeocodingClient,
    GeocodingUnavailable,
    NominatimGeocoder,
)
from letters_to_santa_ai.clients.product_search import (
    Channel3ProductSearchClient,
    ProductSearchAdapter,
    ProductSearchUnavailable,
)
from letters_to_santa_ai.clients.routing import OsrmRoutingClient, RoutingAdapter
from letters_to_santa_ai.config import AppConfig
from letters_to_santa_ai.schemas import (
    Channel3SearchResponse,
    ExtractionResult,
    GeoCoord,
    LetterDraft,
    LetterImage,
    ProductMatch,
)
from letters_to_santa_ai.secrets import Secrets
from letters_to_santa_ai.services.breaker import CircuitBreaker
from letters_to_santa_ai.services.demo_catalog import DemoCatalog, DemoSummary
from letters_to_santa_ai.services.demo_utils import image_file_stem, product_image_urls
from letters_to_santa_ai.services.pipeline import LetterService
from letters_to_santa_ai.workflow.assemble import SubmissionResult
from letters_to_santa_ai.workflow.extract import ExtractionAdapter

LOGGER = logging.getLogger(__name__)

type ImageFetcher = Callable[[str], tuple[bytes, str]]


class DemoBuildError(RuntimeError):
    """Signal that a demo's artifacts could not be produced from live services."""


class RequestsImageFetcher:
    """Download remote product images with the requests library."""

    def __init__(self, timeout_seconds: float) -> None:
        """Remember the per-request timeout."""
        self._timeout = timeout_seconds

    def __call__(self, url: str) -> tuple[bytes, str]:
        """Download one image and return its bytes and content type."""
        response = requests.get(url, timeout=self._timeout)
        response.raise_for_status()
        return response.content, response.headers.get("Content-Type", "")


class RecordingExtraction:
    """Wrap an extraction client and remember each letter's snapshot."""

    def __init__(self, client: ExtractionAdapter) -> None:
        """Keep the wrapped client and empty recording buffers."""
        self._client = client
        self.records: dict[str, ExtractionResult] = {}
        self.failures: list[str] = []

    def extract(self, letter_text: str, image: LetterImage | None) -> ExtractionOutcome:
        """Extract one letter and remember the snapshot or the failure."""
        try:
            outcome = self._client.extract(letter_text, image)
        except ExtractionFailed as error:
            self.failures.append(str(error))
            raise
        self.records[letter_text] = outcome.result
        return outcome


class RecordingProductSearch:
    """Wrap a product search client and remember each distinct query's best match."""

    def __init__(self, client: ProductSearchAdapter) -> None:
        """Keep the wrapped client and empty recording buffers."""
        self._client = client
        self.records: dict[str, ProductMatch | None] = {}
        self.failures: list[str] = []

    def search(self, query: str) -> Channel3SearchResponse:
        """Search one toy once and remember its best match, or none."""
        try:
            response = self._client.search(query)
        except ProductSearchUnavailable as error:
            self.failures.append(str(error))
            raise
        self.records[query] = response.products[0] if response.products else None
        return response


class RecordingGeocoder:
    """Wrap a geocoder and remember each address's coordinate."""

    def __init__(self, client: GeocoderAdapter) -> None:
        """Keep the wrapped client and empty recording buffers."""
        self._client = client
        self.records: dict[str, GeoCoord | None] = {}
        self.failures: list[str] = []

    def geocode(self, query: str) -> GeoCoord | None:
        """Geocode one address once and remember the coordinate, or none."""
        try:
            coordinate = self._client.geocode(query)
        except GeocodingUnavailable as error:
            self.failures.append(str(error))
            raise
        self.records[query] = coordinate
        return coordinate


class DemoArtifactBuilder:
    """Run each demo against the live services and commit its artifacts."""

    def __init__(
        self,
        config: AppConfig,
        secrets: Secrets,
        image_fetcher: ImageFetcher | None = None,
    ) -> None:
        """Store the config, the secrets, and the image downloader."""
        self._config = config
        self._secrets = secrets
        self._fetch_image = image_fetcher or RequestsImageFetcher(
            config.safety.image_download_timeout_seconds
        )

    def build_all(self) -> tuple[DemoSummary, ...]:
        """Produce the artifacts of every discovered demo and the manifest."""
        catalog = DemoCatalog(self._config.paths.demos_dir, self._config.demos)
        summaries = catalog.discover()
        for summary in summaries:
            self._build_demo(summary.id)
        self._write_manifest(summaries)
        LOGGER.info("Built artifacts for %d demos.", len(summaries))
        return summaries

    def _build_demo(self, demo_id: str) -> None:
        """Run one demo live and write all of its artifacts."""
        directory = self._config.paths.demos_dir / demo_id
        letter_paths = self._letter_paths(directory)
        drafts = [
            LetterDraft(text=path.read_text(encoding="utf-8")) for path in letter_paths
        ]
        extraction = RecordingExtraction(self._extraction_client())
        search = RecordingProductSearch(self._product_search_client())
        geocoder = RecordingGeocoder(self._geocoder())
        service = LetterService(
            self._config,
            extraction,
            search,
            GeocodingClient(
                geocoder, self._config.services.nominatim.requests_per_second
            ),
            self._routing_client(),
            CircuitBreaker(self._config.safety.breaker),
        )
        result = service.process(drafts, self._base(), live=False)
        self._verify(demo_id, result, extraction, search, geocoder)
        self._write_extraction(directory, letter_paths, extraction)
        self._write_products(directory, search)
        self._write_geocodes(directory, result, geocoder)
        self._write_route(directory, result)
        self._write_images(directory, search)
        LOGGER.info("Built the %s demo.", demo_id)

    def _verify(
        self,
        demo_id: str,
        result: SubmissionResult,
        extraction: RecordingExtraction,
        search: RecordingProductSearch,
        geocoder: RecordingGeocoder,
    ) -> None:
        """Abort when any live call failed or a committed route fell back."""
        failures = extraction.failures + search.failures + geocoder.failures
        if failures:
            raise DemoBuildError(
                f"demo {demo_id} could not be built: {len(failures)} failed calls"
            )
        route = result.route
        if route is not None and route.fallback_notice is not None:
            raise DemoBuildError(f"demo {demo_id} fell back to Sleigh Mode")

    def _write_extraction(
        self,
        directory: Path,
        letter_paths: list[Path],
        extraction: RecordingExtraction,
    ) -> None:
        """Write one extraction snapshot per letter."""
        target = directory / self._config.demos.extraction_dir
        target.mkdir(parents=True, exist_ok=True)
        for path, text in self._letter_texts(letter_paths):
            snapshot = extraction.records.get(text)
            if snapshot is None:
                raise DemoBuildError(f"no snapshot for {path.name}")
            self._write_json(
                target / f"{path.stem}{self._config.demos.extraction_suffix}",
                snapshot.model_dump(mode="json"),
            )

    def _write_products(self, directory: Path, search: RecordingProductSearch) -> None:
        """Write the distinct toy searches and their best matches."""
        payload = {
            query: match.model_dump(mode="json") if match is not None else None
            for query, match in search.records.items()
        }
        self._write_json(
            directory / self._config.demos.products_file, {"products": payload}
        )

    def _write_geocodes(
        self,
        directory: Path,
        result: SubmissionResult,
        geocoder: RecordingGeocoder,
    ) -> None:
        """Write the geocodes when at least one letter has an address."""
        if not any(letter.address for letter in result.letters):
            return
        payload = {
            address: coordinate.model_dump(mode="json")
            if coordinate is not None
            else None
            for address, coordinate in geocoder.records.items()
        }
        self._write_json(
            directory / self._config.demos.geocodes_file, {"geocodes": payload}
        )

    def _write_route(self, directory: Path, result: SubmissionResult) -> None:
        """Write the route when at least one address was geocoded."""
        route = result.route
        if route is None:
            return
        stops = [
            letter.geocoded_address
            for letter in result.letters
            if letter.geocoded_address is not None
        ]
        payload = {
            "mode": route.mode.value,
            "order": [stops.index(stop) for stop in route.stops],
            "geometry": route.geometry,
        }
        self._write_json(directory / self._config.demos.route_file, payload)

    def _write_images(self, directory: Path, search: RecordingProductSearch) -> None:
        """Download and cache every product image URL once."""
        products = [match for match in search.records.values() if match is not None]
        urls = [url for product in products for url in product_image_urls(product)]
        if not urls:
            return
        target = directory / self._config.demos.images_dir
        target.mkdir(parents=True, exist_ok=True)
        for url in dict.fromkeys(urls):
            data, content_type = self._fetch_image(url)
            if len(data) > self._config.safety.max_image_bytes:
                raise DemoBuildError(f"image {url} exceeds the size limit")
            stem = image_file_stem(url, self._config.demos.image_name_characters)
            self._write_bytes(
                target / f"{stem}{self._extension(content_type, url)}", data
            )

    def _write_manifest(self, summaries: tuple[DemoSummary, ...]) -> None:
        """Write the demo manifest listing ids and letter counts."""
        payload = {
            "demos": [
                {"id": summary.id, "letter_count": summary.letter_count}
                for summary in summaries
            ]
        }
        self._write_json(
            self._config.paths.demos_dir / self._config.demos.manifest_file, payload
        )

    def _letter_paths(self, directory: Path) -> list[Path]:
        """Return one demo's letter files in name order."""
        letters_dir = directory / self._config.demos.letters_dir
        suffix = self._config.demos.letter_suffix
        return sorted(path for path in letters_dir.glob(f"*{suffix}") if path.is_file())

    def _letter_texts(self, letter_paths: list[Path]) -> list[tuple[Path, str]]:
        """Pair each letter file with its text."""
        return [
            (path, path.read_text(encoding="utf-8")) for path in letter_paths
        ]

    def _extension(self, content_type: str, url: str) -> str:
        """Pick a file extension for a downloaded image."""
        mime = content_type.split(";")[0].strip().lower()
        for name, value in self._config.safety.image_formats.items():
            if value.lower() == mime:
                return f".{name.lower()}"
        suffix = Path(url.split("?")[0]).suffix
        if suffix:
            return suffix.lower()
        raise DemoBuildError(f"unknown image type for {url}")

    def _extraction_client(self) -> ExtractionAdapter:
        """Build the live extraction client from the configured API key."""
        api_key = self._secrets.openrouter_api_key
        if api_key is None:
            raise DemoBuildError("an OpenRouter API key is required to build demos")
        return ExtractionClient.from_config(self._config, api_key)

    def _product_search_client(self) -> ProductSearchAdapter:
        """Build the live product search client from the configured token."""
        return Channel3ProductSearchClient.from_config(
            self._config, self._secrets.channel3_token
        )

    def _geocoder(self) -> GeocoderAdapter:
        """Build the live geocoder from the configured service settings."""
        return NominatimGeocoder.from_config(
            self._config.services.nominatim, self._config.safety
        )

    def _routing_client(self) -> RoutingAdapter:
        """Build the live routing client from the configured service settings."""
        return OsrmRoutingClient.from_config(self._config)

    def _base(self) -> GeoCoord:
        """Return the configured base of operations."""
        default_base = self._config.routing.default_base
        return GeoCoord(
            latitude=default_base.latitude, longitude=default_base.longitude
        )

    def _write_json(self, path: Path, payload: object) -> None:
        """Write one JSON artifact with readable formatting."""
        text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def _write_bytes(self, path: Path, data: bytes) -> None:
        """Write one downloaded image file."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def main() -> None:
    """Build every committed demo artifact from the live services."""
    context = ApplicationBootstrapper().bootstrap()
    DemoArtifactBuilder(context.config, context.secrets).build_all()


if __name__ == "__main__":
    main()
