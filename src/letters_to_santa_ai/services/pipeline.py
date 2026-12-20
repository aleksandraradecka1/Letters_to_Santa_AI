"""Run the letter pipeline in-process for one submission."""

import logging
from collections.abc import Callable, Sequence

from letters_to_santa_ai.clients.geocoding import GeocodingClient
from letters_to_santa_ai.clients.product_search import (
    ProductSearchAdapter,
    ProductSearchSession,
)
from letters_to_santa_ai.clients.routing import RoutingAdapter
from letters_to_santa_ai.config import AppConfig, NoticesConfig
from letters_to_santa_ai.schemas import GeoCoord, LetterDraft, LetterState
from letters_to_santa_ai.services.adapters import (
    BreakerAwareProductSearch,
    SpendRecordingExtraction,
)
from letters_to_santa_ai.services.breaker import CircuitBreaker
from letters_to_santa_ai.workflow.assemble import AssembleNode, SubmissionResult
from letters_to_santa_ai.workflow.extract import ExtractionAdapter, ExtractNode
from letters_to_santa_ai.workflow.find_products import FindProductsNode
from letters_to_santa_ai.workflow.geocode_addresses import GeocodeAddressesNode
from letters_to_santa_ai.workflow.preflight import InputPreflight
from letters_to_santa_ai.workflow.route import RouteNode
from letters_to_santa_ai.workflow.santa_check import SantaCheckNode

LOGGER = logging.getLogger(__name__)

type LetterStage = Callable[[LetterState], LetterState]


class LetterService:
    """Run one submission's letters through the pipeline with guardrails applied."""

    def __init__(
        self,
        config: AppConfig,
        extraction: ExtractionAdapter,
        product_search: ProductSearchAdapter,
        geocoder: GeocodingClient,
        router: RoutingAdapter,
        breaker: CircuitBreaker,
    ) -> None:
        """Store the config, the injected adapters, and the breaker."""
        self._config = config
        self._extraction = extraction
        self._product_search = product_search
        self._geocoder = geocoder
        self._router = router
        self._breaker = breaker

    def process(
        self, drafts: Sequence[LetterDraft], base: GeoCoord, *, live: bool = True
    ) -> SubmissionResult:
        """Run the batched letters, the route, and the assembly for one submission."""
        safety = self._config.safety
        notices = self._config.notices
        submitted = tuple(drafts)
        accepted = submitted[: safety.max_letters_per_submission]
        result_notices: list[str] = []
        if len(submitted) > len(accepted):
            result_notices.append(notices.too_many_letters)

        extraction, product_search = self._live_adapters(live)
        session = ProductSearchSession(
            product_search, safety.max_distinct_searches_per_submission
        )
        preflight = InputPreflight(safety, notices)
        stages = self._stages(extraction, notices, session)

        letters: list[LetterState] = []
        for draft in accepted:
            if live and not self._breaker.allow_letter():
                result_notices.append(notices.resting)
                LOGGER.warning(
                    "Paused new letters after %d of %d; the elves are resting.",
                    len(letters),
                    len(accepted),
                )
                break
            if live:
                self._breaker.record_letter()
            state = self._prepare(preflight, draft)
            if state is None:
                continue
            for stage, fallback in stages:
                state = self._guard(stage, state, fallback)
            letters.append(state)

        result = self._assemble(letters, base, result_notices)
        LOGGER.info(
            "Finished a %s submission of %d letters.",
            "live" if live else "demo",
            len(result.letters),
        )
        return result

    def _live_adapters(
        self, live: bool
    ) -> tuple[ExtractionAdapter, ProductSearchAdapter]:
        """Wrap the adapters with live accounting, or pass them through for a demo."""
        if not live:
            return self._extraction, self._product_search
        extraction = SpendRecordingExtraction(
            self._extraction, self._breaker.record_spend
        )
        search = BreakerAwareProductSearch(self._product_search, self._breaker)
        return extraction, search

    def _stages(
        self,
        extraction: ExtractionAdapter,
        notices: NoticesConfig,
        session: ProductSearchSession,
    ) -> tuple[tuple[LetterStage, str | None], ...]:
        """Build the per-letter stages with the notice to show when each fails."""
        return (
            (ExtractNode(extraction, notices), notices.extraction_failed),
            (SantaCheckNode(notices), None),
            (FindProductsNode(session, self._config.safety), None),
            (GeocodeAddressesNode(self._geocoder), None),
        )

    def _prepare(
        self, preflight: InputPreflight, draft: LetterDraft
    ) -> LetterState | None:
        """Run the preflight, skipping a letter that fails unexpectedly."""
        try:
            return preflight.prepare(draft)
        except Exception:
            LOGGER.exception("A letter could not be prepared; skipping it.")
            return None

    def _guard(
        self,
        stage: LetterStage,
        state: LetterState,
        fallback_message: str | None = None,
    ) -> LetterState:
        """Run one stage, keeping earlier results when it fails unexpectedly."""
        try:
            return stage(state)
        except Exception:
            LOGGER.exception(
                "A letter-processing step failed unexpectedly; keeping earlier results."
            )
            if fallback_message is not None and state.rejection_message is None:
                return state.model_copy(update={"rejection_message": fallback_message})
            return state

    def _assemble(
        self, letters: Sequence[LetterState], base: GeoCoord, notices: list[str]
    ) -> SubmissionResult:
        """Route the geocoded stops and assemble the submission result."""
        route_node = RouteNode(
            self._router, self._config.safety, self._config.routing, self._config.notices
        )
        assemble = AssembleNode(route_node, self._config.notices)
        return assemble(letters, base, notices)
