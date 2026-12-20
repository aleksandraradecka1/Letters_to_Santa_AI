"""Run a committed demo through the letter workflow with zero live calls."""

import logging
from collections.abc import Sequence

from letters_to_santa_ai.clients.extraction import ExtractionOutcome
from letters_to_santa_ai.clients.geocoding import GeocodingClient
from letters_to_santa_ai.clients.geocoding_utils import normalize_address
from letters_to_santa_ai.clients.product_search import ProductSearchSession
from letters_to_santa_ai.clients.product_search_utils import normalize_query
from letters_to_santa_ai.config import AppConfig
from letters_to_santa_ai.schemas import (
    Channel3SearchResponse,
    GeoCoord,
    LetterDraft,
    LetterImage,
    LetterState,
    ProductMatch,
)
from letters_to_santa_ai.services.demo_catalog import (
    DemoArtifacts,
    DemoLetterArtifacts,
    DemoRouteRecord,
    DemoUnavailable,
)
from letters_to_santa_ai.workflow.assemble import AssembleNode, SubmissionResult
from letters_to_santa_ai.workflow.extract import ExtractNode
from letters_to_santa_ai.workflow.find_products import FindProductsNode
from letters_to_santa_ai.workflow.geocode_addresses import GeocodeAddressesNode
from letters_to_santa_ai.workflow.preflight import InputPreflight
from letters_to_santa_ai.workflow.route import RouteResult
from letters_to_santa_ai.workflow.santa_check import SantaCheckNode

LOGGER = logging.getLogger(__name__)


class IdleSleeper:
    """Skip pacing delays during a demo run."""

    def __call__(self, seconds: float) -> None:
        """Ignore the requested delay."""
        return None


class ArtifactExtraction:
    """Serve each demo letter's committed extraction snapshot."""

    def __init__(
        self,
        letters: tuple[DemoLetterArtifacts, ...],
        model: str,
        spent_usd: float,
        notice: str,
    ) -> None:
        """Index the committed snapshots by their letter text."""
        self._model = model
        self._spent_usd = spent_usd
        self._notice = notice
        self._by_text = {letter.raw_input: letter.extraction for letter in letters}

    def extract(self, letter_text: str, image: LetterImage | None) -> ExtractionOutcome:
        """Return the committed snapshot for one letter."""
        result = self._by_text.get(letter_text)
        if result is None:
            raise DemoUnavailable(
                "this demo letter has no extraction snapshot", self._notice
            )
        return ExtractionOutcome(
            result=result, model=self._model, spent_usd=self._spent_usd
        )


class ArtifactProductSearch:
    """Serve toy products from the demo's committed product snapshot."""

    def __init__(self, products: dict[str, ProductMatch | None]) -> None:
        """Keep the normalized product snapshot."""
        self._products = products

    def search(self, query: str) -> Channel3SearchResponse:
        """Return the committed product for one toy, or an empty result."""
        match = self._products.get(normalize_query(query))
        return Channel3SearchResponse(products=[match] if match is not None else [])


class ArtifactGeocoder:
    """Serve coordinates from the demo's committed geocode snapshot."""

    def __init__(self, geocodes: dict[str, GeoCoord | None]) -> None:
        """Keep the normalized geocode snapshot."""
        self._geocodes = geocodes

    def geocode(self, query: str) -> GeoCoord | None:
        """Return the committed coordinate for one address."""
        return self._geocodes.get(normalize_address(query))


class DemoRouteProvider:
    """Serve the demo's committed route geometry and stop order."""

    def __init__(self, record: DemoRouteRecord | None) -> None:
        """Keep the committed route record."""
        self._record = record

    def __call__(
        self, base: GeoCoord, stops: Sequence[GeoCoord]
    ) -> RouteResult | None:
        """Rebuild the committed route result over the collected stops."""
        if self._record is None:
            return None
        ordered = tuple(stops[index] for index in self._record.order)
        return RouteResult(
            mode=self._record.mode,
            stops=ordered,
            geometry=self._record.geometry,
            fallback_notice=None,
        )


class DemoRunner:
    """Run one committed demo through the pure workflow nodes."""

    def __init__(self, config: AppConfig, artifacts: DemoArtifacts) -> None:
        """Store the configuration and the demo artifacts."""
        self._config = config
        self._artifacts = artifacts

    def run(self) -> SubmissionResult:
        """Produce the demo's submission result without any live call."""
        config = self._config
        safety = config.safety
        notices = config.notices
        preflight = InputPreflight(safety, notices)
        extract = ExtractNode(
            ArtifactExtraction(
                self._artifacts.letters,
                config.demos.snapshot_model,
                config.demos.snapshot_spent_usd,
                config.notices.demo_unavailable,
            ),
            notices,
        )
        santa_check = SantaCheckNode(notices)
        session = ProductSearchSession(
            ArtifactProductSearch(self._artifacts.products),
            safety.max_distinct_searches_per_submission,
        )
        find_products = FindProductsNode(session, safety)
        geocoder = GeocodingClient(
            ArtifactGeocoder(self._artifacts.geocodes),
            config.services.nominatim.requests_per_second,
            safety.nominatim_max_retries,
            sleeper=IdleSleeper(),
        )
        geocode = GeocodeAddressesNode(geocoder)
        assemble = AssembleNode(DemoRouteProvider(self._artifacts.route), notices)
        letters: list[LetterState] = []
        for letter in self._artifacts.letters:
            state = preflight.prepare(LetterDraft(text=letter.raw_input))
            state = extract(state)
            state = santa_check(state)
            state = find_products(state)
            state = geocode(state)
            letters.append(state)
        base = GeoCoord(
            latitude=config.routing.default_base.latitude,
            longitude=config.routing.default_base.longitude,
        )
        result = assemble(letters, base)
        LOGGER.info(
            "Ran the %s demo with %d letters.",
            self._artifacts.demo_id,
            len(result.letters),
        )
        return result
