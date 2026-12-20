"""Test the stateless letter service's orchestration and guardrails."""

from collections.abc import Sequence

from letters_to_santa_ai.clients.extraction import (
    ExtractionFailed,
    ExtractionFailureReason,
    ExtractionOutcome,
)
from letters_to_santa_ai.clients.geocoding import (
    GeocodingClient,
    GeocodingFailureReason,
    GeocodingUnavailable,
)
from letters_to_santa_ai.clients.product_search import (
    Channel3SearchResponse,
    ProductSearchFailureReason,
    ProductSearchUnavailable,
)
from letters_to_santa_ai.clients.routing import RoadRoute
from letters_to_santa_ai.config import AppConfig, ConfigLoader
from letters_to_santa_ai.schemas import (
    ExtractionResult,
    GeoCoord,
    LetterDraft,
    LetterImage,
    ProductMatch,
    ToyExtraction,
)
from letters_to_santa_ai.services.breaker import CircuitBreaker
from letters_to_santa_ai.services.pipeline import LetterService
from letters_to_santa_ai.workflow.route import RouteMode

BASE = GeoCoord(latitude=66.5039, longitude=25.7294)
NEAR = GeoCoord(latitude=66.51, longitude=25.75)
FAR = GeoCoord(latitude=60.1699, longitude=24.9384)
ROAD_GEOMETRY = {
    "type": "LineString",
    "coordinates": [[25.7294, 66.5039], [25.75, 66.51]],
}


class FakeClock:
    """Report a controllable monotonic time."""

    def __init__(self) -> None:
        """Start the clock at zero."""
        self._now = 0.0

    def __call__(self) -> float:
        """Return the current time."""
        return self._now

    def advance(self, seconds: float) -> None:
        """Move the clock forward."""
        self._now += seconds


class RecordingSleeper:
    """Record requested sleeps without waiting."""

    def __init__(self) -> None:
        """Start with no recorded delays."""
        self.delays: list[float] = []

    def __call__(self, seconds: float) -> None:
        """Record a requested delay."""
        self.delays.append(seconds)


class FakeExtraction:
    """Serve scripted extractions and record every call."""

    def __init__(
        self,
        results: dict[str, ExtractionResult] | None = None,
        failures: dict[str, ExtractionFailed] | None = None,
        spend_usd: float = 0.0,
    ) -> None:
        """Store the script and start with no recorded calls."""
        self.calls: list[tuple[str, LetterImage | None]] = []
        self._results = results or {}
        self._failures = failures or {}
        self._spend = spend_usd

    def extract(
        self, letter_text: str, image: LetterImage | None
    ) -> ExtractionOutcome:
        """Record the call and return the scripted result."""
        self.calls.append((letter_text, image))
        if letter_text in self._failures:
            raise self._failures[letter_text]
        result = self._results.get(letter_text) or _default_extraction()
        return ExtractionOutcome(
            result=result, model="openai/gpt-6-luna", spent_usd=self._spend
        )


class FakeProductSearch:
    """Serve scripted catalogue responses and record every query."""

    def __init__(
        self,
        titles: dict[str, str] | None = None,
        failures: dict[str, Exception] | None = None,
    ) -> None:
        """Store the script and start with no recorded queries."""
        self.queries: list[str] = []
        self._titles = titles or {}
        self._failures = failures or {}

    def search(self, query: str) -> Channel3SearchResponse:
        """Record the query and return one scripted product."""
        self.queries.append(query)
        if query in self._failures:
            raise self._failures[query]
        title = self._titles.get(query, query.title())
        return Channel3SearchResponse(
            products=[ProductMatch(id=f"id-{query}", title=title)]
        )


class FakeGeocoder:
    """Serve scripted coordinates and record every query."""

    def __init__(
        self,
        coords: dict[str, GeoCoord] | None = None,
        failures: set[str] | None = None,
    ) -> None:
        """Store the script and start with no recorded queries."""
        self.queries: list[str] = []
        self._coords = coords or {}
        self._failures = failures or set()

    def geocode(self, query: str) -> GeoCoord | None:
        """Record the query and return the scripted coordinate."""
        self.queries.append(query)
        if query in self._failures:
            raise GeocodingUnavailable(GeocodingFailureReason.TRANSPORT)
        return self._coords.get(query)


class FakeRouter:
    """Record routing calls and return a fixed road route."""

    def __init__(self) -> None:
        """Start with no recorded calls."""
        self.calls: list[tuple[GeoCoord, tuple[GeoCoord, ...]]] = []

    def route(self, base: GeoCoord, stops: Sequence[GeoCoord]) -> RoadRoute:
        """Record the call and return a road route over the stops."""
        self.calls.append((base, tuple(stops)))
        return RoadRoute(geometry=ROAD_GEOMETRY, order=tuple(range(len(stops))))


def _default_extraction() -> ExtractionResult:
    """Build a plain extraction with one toy and no address."""
    return ExtractionResult(
        is_letter_to_santa=True,
        child_name="Kid",
        toys=[ToyExtraction(name="teddy bear")],
        address=None,
    )


def _config() -> AppConfig:
    """Load the repository config."""
    return ConfigLoader().load()


def _breaker(config: AppConfig) -> CircuitBreaker:
    """Build a breaker with a controllable clock."""
    return CircuitBreaker(config.safety.breaker, FakeClock())


def _extraction_with(
    toys: list[ToyExtraction], address: str | None
) -> ExtractionResult:
    """Build an extraction with the given toys and address."""
    return ExtractionResult(
        is_letter_to_santa=True,
        child_name="Kid",
        toys=toys,
        address=address,
    )


def _service(
    config: AppConfig,
    extraction: FakeExtraction | None = None,
    product_search: FakeProductSearch | None = None,
    geocoder: FakeGeocoder | None = None,
    router: FakeRouter | None = None,
    breaker: CircuitBreaker | None = None,
) -> LetterService:
    """Build a letter service from fakes."""
    geocoding = GeocodingClient(
        geocoder or FakeGeocoder(),
        config.services.nominatim.requests_per_second,
        config.safety.nominatim_max_retries,
        sleeper=RecordingSleeper(),
        clock=FakeClock(),
    )
    return LetterService(
        config,
        extraction or FakeExtraction(),
        product_search or FakeProductSearch(),
        geocoding,
        router or FakeRouter(),
        breaker or _breaker(config),
    )


def test_caps_letters_and_sets_aside_the_rest() -> None:
    """Process only the first ten letters and note the rest were set aside."""
    config = _config()
    extraction = FakeExtraction()
    service = _service(config, extraction=extraction)
    drafts = [LetterDraft(text=f"letter {index}") for index in range(12)]
    result = service.process(drafts, BASE)
    assert len(result.letters) == 10
    assert len(extraction.calls) == 10
    assert config.notices.too_many_letters in result.notices


def test_no_batch_notice_within_the_cap() -> None:
    """Stay silent about the batch cap when every letter fits."""
    config = _config()
    service = _service(config)
    result = service.process([LetterDraft(text="a"), LetterDraft(text="b")], BASE)
    assert len(result.letters) == 2
    assert config.notices.too_many_letters not in result.notices
    assert config.notices.resting not in result.notices


def test_caps_distinct_searches_per_submission() -> None:
    """Search at most the configured number of distinct toys per submission."""
    config = _config()
    product_search = FakeProductSearch()
    results = {}
    drafts = []
    for letter_index in range(5):
        text = f"letter {letter_index}"
        drafts.append(LetterDraft(text=text))
        results[text] = _extraction_with(
            [ToyExtraction(name=f"toy {letter_index}-{wish}") for wish in range(5)],
            address=None,
        )
    extraction = FakeExtraction(results=results)
    service = _service(config, extraction=extraction, product_search=product_search)
    result = service.process(drafts, BASE)
    assert len(product_search.queries) == 20
    assert len(result.letters) == 5
    assert result.letters[4].product_matches == []


def test_each_submission_gets_a_fresh_search_budget() -> None:
    """Start every submission with a fresh distinct-search budget."""
    config = _config()
    product_search = FakeProductSearch()
    results = {}
    first_drafts = []
    for letter_index in range(10):
        text = f"first {letter_index}"
        first_drafts.append(LetterDraft(text=text))
        results[text] = _extraction_with(
            [
                ToyExtraction(name=f"toy {letter_index} a"),
                ToyExtraction(name=f"toy {letter_index} b"),
            ],
            address=None,
        )
    second_text = "second 0"
    results[second_text] = _extraction_with(
        [ToyExtraction(name="toy second")], address=None
    )
    extraction = FakeExtraction(results=results)
    service = _service(config, extraction=extraction, product_search=product_search)
    service.process(first_drafts, BASE)
    assert len(product_search.queries) == 20
    service.process([LetterDraft(text=second_text)], BASE)
    assert len(product_search.queries) == 21


def test_breaker_pauses_new_letters_and_keeps_finished_ones() -> None:
    """Stop starting new letters at the breaker and keep the finished one."""
    config = _config()
    breaker = _breaker(config)
    for _ in range(config.safety.breaker.live_letters_per_hour - 1):
        breaker.record_letter()
    extraction = FakeExtraction()
    service = _service(config, extraction=extraction, breaker=breaker)
    drafts = [LetterDraft(text=f"letter {index}") for index in range(3)]
    result = service.process(drafts, BASE)
    assert len(result.letters) == 1
    assert len(extraction.calls) == 1
    assert config.notices.resting in result.notices


def test_demo_run_never_counts_or_pauses() -> None:
    """Run a demo even when the breaker has paused every live path."""
    config = _config()
    breaker = _breaker(config)
    for _ in range(config.safety.breaker.live_letters_per_hour):
        breaker.record_letter()
    for _ in range(config.safety.breaker.distinct_searches_per_day):
        breaker.record_search()
    assert breaker.allow_letter() is False
    assert breaker.allow_search() is False
    extraction = FakeExtraction()
    product_search = FakeProductSearch()
    service = _service(
        config,
        extraction=extraction,
        product_search=product_search,
        breaker=breaker,
    )
    result = service.process(
        [LetterDraft(text="a"), LetterDraft(text="b")], BASE, live=False
    )
    assert len(result.letters) == 2
    assert len(extraction.calls) == 2
    assert product_search.queries == ["teddy bear"]
    assert config.notices.resting not in result.notices


def test_live_run_records_extraction_spend() -> None:
    """Feed a live letter's spend into the breaker's rolling day."""
    config = _config()
    breaker = _breaker(config)
    extraction = FakeExtraction(spend_usd=config.safety.breaker.spend_usd_per_day)
    service = _service(config, extraction=extraction, breaker=breaker)
    service.process([LetterDraft(text="a")], BASE)
    assert breaker.allow_letter() is False


def test_demo_run_does_not_record_extraction_spend() -> None:
    """Leave the breaker's spend untouched during a demo."""
    config = _config()
    breaker = _breaker(config)
    extraction = FakeExtraction(spend_usd=config.safety.breaker.spend_usd_per_day)
    service = _service(config, extraction=extraction, breaker=breaker)
    service.process([LetterDraft(text="a")], BASE, live=False)
    assert breaker.allow_letter() is True


def test_extraction_failure_keeps_other_letters() -> None:
    """Reject one unreadable letter and still process its siblings."""
    config = _config()
    failure = ExtractionFailed(
        ExtractionFailureReason.VALIDATION_FAILURE, model="openai/gpt-6-luna"
    )
    extraction = FakeExtraction(failures={"bad": failure})
    service = _service(config, extraction=extraction)
    result = service.process([LetterDraft(text="bad"), LetterDraft(text="good")], BASE)
    assert len(result.letters) == 2
    assert result.letters[0].rejection_message == config.notices.extraction_failed
    assert result.letters[1].product_matches


def test_geocoding_failure_degrades_only_the_map() -> None:
    """Keep the shopping list and skip the route when geocoding fails."""
    config = _config()
    results = {"a": _extraction_with([ToyExtraction(name="teddy bear")], "Helsinki")}
    extraction = FakeExtraction(results=results)
    geocoder = FakeGeocoder(failures={"Helsinki"})
    service = _service(config, extraction=extraction, geocoder=geocoder)
    result = service.process([LetterDraft(text="a")], BASE)
    assert result.letters[0].geocoded_address is None
    assert result.letters[0].product_matches
    assert result.route is None
    assert config.notices.no_address in result.notices


def test_unexpected_stage_error_keeps_earlier_results() -> None:
    """Keep a letter's toys when product search fails unexpectedly and carry on."""
    config = _config()
    results = {
        "a": _extraction_with([ToyExtraction(name="boom toy")], None),
        "b": _extraction_with([ToyExtraction(name="teddy bear")], None),
    }
    extraction = FakeExtraction(results=results)
    product_search = FakeProductSearch(failures={"boom toy": RuntimeError("boom")})
    service = _service(
        config, extraction=extraction, product_search=product_search
    )
    result = service.process([LetterDraft(text="a"), LetterDraft(text="b")], BASE)
    assert len(result.letters) == 2
    assert result.letters[0].toys
    assert result.letters[0].product_matches == []
    assert result.letters[0].rejection_message is None
    assert result.letters[1].product_matches


def test_routes_when_an_address_is_geocoded() -> None:
    """Build a route once a letter's address is geocoded."""
    config = _config()
    results = {"a": _extraction_with([ToyExtraction(name="teddy bear")], "Helsinki")}
    extraction = FakeExtraction(results=results)
    geocoder = FakeGeocoder(coords={"Helsinki": FAR})
    service = _service(config, extraction=extraction, geocoder=geocoder)
    result = service.process([LetterDraft(text="a")], BASE)
    assert result.route is not None
    assert result.route.mode is RouteMode.SLEIGH_MODE
    assert config.notices.no_address not in result.notices


def test_catalogue_failure_is_labelled() -> None:
    """Label the toy catalogue as unavailable when every search fails."""
    config = _config()
    results = {"a": _extraction_with([ToyExtraction(name="teddy bear")], None)}
    extraction = FakeExtraction(results=results)
    product_search = FakeProductSearch(
        failures={
            "teddy bear": ProductSearchUnavailable(
                ProductSearchFailureReason.TRANSPORT
            )
        }
    )
    service = _service(config, extraction=extraction, product_search=product_search)
    result = service.process([LetterDraft(text="a")], BASE)
    assert result.letters[0].toys
    assert result.letters[0].product_matches == []
    assert config.notices.catalogue_unavailable in result.notices


def test_a_working_catalogue_is_not_labelled() -> None:
    """Stay silent about the catalogue when the searches succeed."""
    config = _config()
    service = _service(config)
    result = service.process([LetterDraft(text="a")], BASE)
    assert config.notices.catalogue_unavailable not in result.notices
