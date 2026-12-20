"""Test the Channel 3 client's retry policy and error mapping."""

import httpx
import pytest

from letters_to_santa_ai.clients.product_search import (
    Channel3ProductSearchClient,
    ProductSearchFailureReason,
    ProductSearchUnavailable,
)
from letters_to_santa_ai.config import AppConfig, ConfigLoader

EMPTY_PAYLOAD: dict[str, object] = {"products": [], "next_page_token": None}


def _config() -> AppConfig:
    """Load the repository configuration once per test."""
    return ConfigLoader().load()


class RecordingSleeper:
    """Record the waits requested between retries."""

    def __init__(self) -> None:
        """Start with an empty list of waits."""
        self.delays: list[float] = []

    def __call__(self, seconds: float) -> None:
        """Record one requested wait."""
        self.delays.append(seconds)


class ScriptedTransport:
    """Replay a script of responses or failures across calls."""

    def __init__(self, script: list[object]) -> None:
        """Store the scripted items and start with an empty request log."""
        self._script = list(script)
        self.requests: list[httpx.Request] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        """Record the request and replay or raise the next scripted item."""
        self.requests.append(request)
        item = self._script.pop(0)
        if isinstance(item, Exception):
            raise item
        assert isinstance(item, httpx.Response)
        return item


def _client(
    config: AppConfig,
    transport: ScriptedTransport,
    sleeper: RecordingSleeper | None = None,
    token: str | None = "c3-test",
) -> Channel3ProductSearchClient:
    """Build a client over a scripted transport and a recording sleeper."""
    http_client = httpx.Client(transport=httpx.MockTransport(transport.handler))
    return Channel3ProductSearchClient(
        config.services.channel3,
        config.safety,
        token,
        http_client=http_client,
        sleeper=sleeper if sleeper is not None else RecordingSleeper(),
    )


def test_rate_limited_search_retries_once_with_backoff() -> None:
    """Retry a rate-limited search once after the configured backoff."""
    config = _config()
    sleeper = RecordingSleeper()
    transport = ScriptedTransport(
        [
            httpx.Response(429, json={"detail": "slow down"}),
            httpx.Response(200, json=EMPTY_PAYLOAD),
        ]
    )
    result = _client(config, transport, sleeper).search("a red fire truck")
    assert result.products == []
    assert sleeper.delays == [config.safety.retry_backoff_seconds[0]]
    assert len(transport.requests) == 2


def test_a_second_rate_limit_is_given_up_after_one_retry() -> None:
    """Give up after the single retry and report exhausted retries."""
    config = _config()
    sleeper = RecordingSleeper()
    transport = ScriptedTransport(
        [httpx.Response(429, json={}), httpx.Response(429, json={})]
    )
    with pytest.raises(ProductSearchUnavailable) as failure:
        _client(config, transport, sleeper).search("a red fire truck")
    assert failure.value.reason is ProductSearchFailureReason.RETRIES_EXHAUSTED
    assert failure.value.status_code == 429
    assert len(transport.requests) == 2
    assert len(sleeper.delays) == 1


def test_server_error_is_retried_once() -> None:
    """Retry a 5xx status once within the retryable range."""
    config = _config()
    transport = ScriptedTransport(
        [httpx.Response(503, text="boom"), httpx.Response(200, json=EMPTY_PAYLOAD)]
    )
    result = _client(config, transport).search("a red fire truck")
    assert result.products == []
    assert len(transport.requests) == 2


def test_unexpected_client_error_is_never_retried() -> None:
    """Stop at once on a non-retryable client error."""
    config = _config()
    transport = ScriptedTransport([httpx.Response(422, json={"detail": "bad"})])
    with pytest.raises(ProductSearchUnavailable) as failure:
        _client(config, transport).search("a red fire truck")
    assert failure.value.reason is ProductSearchFailureReason.REQUEST_REFUSED
    assert failure.value.status_code == 422
    assert len(transport.requests) == 1


def test_a_timeout_is_not_retried_and_reported_as_transport() -> None:
    """Give up on a transport failure without retrying."""
    config = _config()
    transport = ScriptedTransport([httpx.ConnectTimeout("timed out")])
    with pytest.raises(ProductSearchUnavailable) as failure:
        _client(config, transport).search("a red fire truck")
    assert failure.value.reason is ProductSearchFailureReason.TRANSPORT
    assert failure.value.status_code is None
    assert len(transport.requests) == 1


def test_an_unreadable_body_is_reported_as_invalid_response() -> None:
    """Report a body that is not JSON as an invalid response."""
    config = _config()
    transport = ScriptedTransport([httpx.Response(200, text="not json")])
    with pytest.raises(ProductSearchUnavailable) as failure:
        _client(config, transport).search("a red fire truck")
    assert failure.value.reason is ProductSearchFailureReason.INVALID_RESPONSE
    assert len(transport.requests) == 1


def test_a_missing_envelope_is_reported_as_invalid_response() -> None:
    """Report a JSON body without the expected envelope as invalid."""
    config = _config()
    transport = ScriptedTransport([httpx.Response(200, json={"nope": 1})])
    with pytest.raises(ProductSearchUnavailable) as failure:
        _client(config, transport).search("a red fire truck")
    assert failure.value.reason is ProductSearchFailureReason.INVALID_RESPONSE


def test_missing_token_is_reported_as_not_configured() -> None:
    """Skip the call entirely when no catalogue token is configured."""
    config = _config()
    transport = ScriptedTransport([])
    with pytest.raises(ProductSearchUnavailable) as failure:
        _client(config, transport, token=None).search("a red fire truck")
    assert failure.value.reason is ProductSearchFailureReason.NOT_CONFIGURED
    assert transport.requests == []


def test_the_query_is_never_logged(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Log a failure without leaking the toy query."""
    config = _config()
    transport = ScriptedTransport(
        [httpx.Response(429, json={}), httpx.Response(429, json={})]
    )
    with caplog.at_level("WARNING"):
        with pytest.raises(ProductSearchUnavailable):
            _client(config, transport).search("a secret teddy bear")
    assert "a secret teddy bear" not in caplog.text
    assert ProductSearchFailureReason.RETRIES_EXHAUSTED.value in caplog.text
