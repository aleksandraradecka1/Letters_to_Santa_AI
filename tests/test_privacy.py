"""Verify that raw letters, images, queries and secrets never reach the logs."""

import logging
from collections.abc import Iterator, Sequence
from io import BytesIO

import httpx
import pytest
from PIL import Image

import letters_to_santa_ai.secrets as secrets_module
from letters_to_santa_ai.clients.extraction import (
    ExtractionClient,
    ExtractionFailed,
    ExtractionOutcome,
    ExtractionRequest,
    ExtractionTransportError,
    ModelResponse,
    TransportErrorKind,
)
from letters_to_santa_ai.clients.geocoding import GeocodingClient
from letters_to_santa_ai.clients.product_search import (
    Channel3ProductSearchClient,
    ProductSearchUnavailable,
)
from letters_to_santa_ai.clients.routing import RoadRoute
from letters_to_santa_ai.config import AppConfig, ConfigLoader
from letters_to_santa_ai.logging_setup import LoggingConfigurator
from letters_to_santa_ai.schemas import (
    Channel3SearchResponse,
    ExtractionResult,
    GeoCoord,
    LetterDraft,
    LetterImage,
    ProductMatch,
    ToyExtraction,
)
from letters_to_santa_ai.secrets import SecretsLoader
from letters_to_santa_ai.services.breaker import CircuitBreaker
from letters_to_santa_ai.services.pipeline import LetterService

LETTER_TEXT = "Dear Santa, I am SENTINEL-CHILD and I live at SENTINEL-STREET."
IMAGE_CAPTION = "SENTINEL-IMAGE-CAPTION"
TOY_NAME = "SENTINEL-TOY"
ADDRESS = "SENTINEL-ADDRESS"
OPENROUTER_KEY = "SENTINEL-OPENROUTER-KEY"
CHANNEL3_TOKEN = "SENTINEL-CHANNEL3-TOKEN"
FORBIDDEN = (
    LETTER_TEXT,
    IMAGE_CAPTION,
    TOY_NAME,
    ADDRESS,
    OPENROUTER_KEY,
    CHANNEL3_TOKEN,
)
ROAD_GEOMETRY: dict[str, object] = {
    "type": "LineString",
    "coordinates": [[25.7, 66.5], [25.8, 66.6]],
}


class FakeClock:
    """Report a fixed monotonic time."""

    def __call__(self) -> float:
        """Return the current time."""
        return 0.0


class NoSleeper:
    """Return immediately instead of waiting."""

    def __call__(self, seconds: float) -> None:
        """Do not wait at all."""
        return None


class NoJitter:
    """Return no retry jitter."""

    def sample(self, max_seconds: float) -> float:
        """Return a zero delay."""
        return 0.0


class SentinelExtraction:
    """Return one extraction carrying sentinel content."""

    def extract(self, letter_text: str, image: LetterImage | None) -> ExtractionOutcome:
        """Return a sentinel-bearing extraction without logging the letter."""
        return ExtractionOutcome(
            result=ExtractionResult(
                is_letter_to_santa=True,
                child_name="SENTINEL-CHILD",
                toys=[ToyExtraction(name=TOY_NAME)],
                address=ADDRESS,
            ),
            model="openai/gpt-6-luna",
            spent_usd=0.0,
        )


class SentinelProductSearch:
    """Return one product for any searched toy."""

    def search(self, query: str) -> Channel3SearchResponse:
        """Return a single product for the query."""
        return Channel3SearchResponse(
            products=[ProductMatch(id="p-1", title="SENTINEL-PRODUCT")]
        )


class SentinelGeocoder:
    """Return one coordinate for any address."""

    def geocode(self, query: str) -> GeoCoord | None:
        """Return a coordinate for the address."""
        return GeoCoord(latitude=66.5, longitude=25.7)


class SentinelRouter:
    """Return a fixed road route."""

    def route(self, base: GeoCoord, stops: Sequence[GeoCoord]) -> RoadRoute:
        """Return a road route over the stops."""
        return RoadRoute(
            geometry=ROAD_GEOMETRY, order=tuple(range(len(stops)))
        )


class FailingCaller:
    """Fail every model call with a retryable timeout."""

    def complete(self, request: ExtractionRequest) -> ModelResponse:
        """Raise a retryable transport error."""
        raise ExtractionTransportError(TransportErrorKind.TIMEOUT)


def _config() -> AppConfig:
    """Load the repository configuration."""
    return ConfigLoader().load()


@pytest.fixture(autouse=True)
def _configured_logging() -> Iterator[None]:
    """Configure logging the way the app does and restore it afterwards."""
    config = _config()
    root = logging.getLogger()
    original_level = root.level
    original_handlers = list(root.handlers)
    original_quiet = {
        name: logging.getLogger(name).level
        for name in config.logging.quiet_loggers
    }
    LoggingConfigurator().configure(config.logging)
    yield
    root.handlers = original_handlers
    root.setLevel(original_level)
    for name, level in original_quiet.items():
        logging.getLogger(name).setLevel(level)


def _base(config: AppConfig) -> GeoCoord:
    """Return the configured base of operations."""
    default = config.routing.default_base
    return GeoCoord(latitude=default.latitude, longitude=default.longitude)


def _image_with_caption() -> bytes:
    """Encode a JPEG carrying the sentinel caption in its EXIF metadata."""
    image = Image.new("RGB", (40, 20), (10, 20, 30))
    exif = Image.Exif()
    exif[0x010E] = IMAGE_CAPTION
    buffer = BytesIO()
    image.save(buffer, format="JPEG", exif=exif)
    return buffer.getvalue()


def _service_over_sentinels(config: AppConfig) -> LetterService:
    """Build a letter service wired to sentinel-bearing fakes."""
    geocoding = GeocodingClient(
        SentinelGeocoder(),
        config.services.nominatim.requests_per_second,
        config.safety.nominatim_max_retries,
        sleeper=NoSleeper(),
        clock=FakeClock(),
    )
    return LetterService(
        config,
        SentinelExtraction(),
        SentinelProductSearch(),
        geocoding,
        SentinelRouter(),
        CircuitBreaker(config.safety.breaker, FakeClock()),
    )


def test_a_full_submission_keeps_private_content_out_of_the_logs(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Run a sentinel letter end to end and keep every sentinel out of the logs."""
    config = _config()
    draft = LetterDraft(text=LETTER_TEXT, images=(_image_with_caption(),))
    with caplog.at_level(logging.DEBUG):
        result = _service_over_sentinels(config).process([draft], _base(config))
    assert result.letters
    for sentinel in FORBIDDEN:
        assert sentinel not in caplog.text


def test_extraction_failure_keeps_the_letter_out_of_the_logs(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Fail the model ladder without logging the raw letter text."""
    config = _config()
    client = ExtractionClient(
        config.model,
        config.safety,
        FailingCaller(),
        sleeper=NoSleeper(),
        jitter=NoJitter(),
    )
    with caplog.at_level(logging.DEBUG), pytest.raises(ExtractionFailed):
        client.extract(LETTER_TEXT, None)
    assert LETTER_TEXT not in caplog.text


def test_product_search_keeps_the_query_out_of_the_logs(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Fail a catalogue search without logging the toy query."""
    config = _config()
    http_client = httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(500))
    )
    client = Channel3ProductSearchClient.from_config(
        config, CHANNEL3_TOKEN, http_client=http_client, sleeper=NoSleeper()
    )
    with caplog.at_level(logging.DEBUG), pytest.raises(ProductSearchUnavailable):
        client.search(TOY_NAME)
    assert TOY_NAME not in caplog.text


def test_secret_values_are_never_logged(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Load configured secrets without writing their values to the logs."""
    config = _config()
    names = config.services.secrets
    monkeypatch.setattr(secrets_module, "load_dotenv", lambda: False)
    monkeypatch.setenv(names.openrouter_api_key, OPENROUTER_KEY)
    monkeypatch.setenv(names.channel3_token, CHANNEL3_TOKEN)
    with caplog.at_level(logging.DEBUG):
        secrets = SecretsLoader().load(names)
    assert secrets.openrouter_api_key == OPENROUTER_KEY
    assert secrets.channel3_token == CHANNEL3_TOKEN
    assert OPENROUTER_KEY not in caplog.text
    assert CHANNEL3_TOKEN not in caplog.text


def test_allowed_simple_info_is_not_filtered(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Allow the app to log simple extracted info like the child's name."""
    probe = logging.getLogger("letters_to_santa_ai.privacy_probe")
    with caplog.at_level(logging.INFO, logger="letters_to_santa_ai"):
        probe.info("Read a letter from %s who wished for %s.", "Aino", "a teddy bear")
    assert "Aino" in caplog.text
    assert "a teddy bear" in caplog.text
