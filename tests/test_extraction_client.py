"""Test the extraction ladder, retry policy, and budget ledger."""

from dataclasses import replace

import pytest

from letters_to_santa_ai.clients.extraction import (
    ExtractionClient,
    ExtractionFailed,
    ExtractionFailureReason,
    ExtractionRequest,
    ModelResponse,
    ExtractionTransportError,
    TransportErrorKind,
)
from letters_to_santa_ai.config import AppConfig, ConfigLoader

VALID_JSON = (
    '{"is_letter_to_santa": true, "child_name": "Joonas", '
    '"toys": [], "address": null}'
)
INVALID_JSON = '{"is_letter_to_santa": "yes"}'


def _config() -> AppConfig:
    """Load the repository configuration once per test."""
    return ConfigLoader().load()


def _valid_response(
    cost_usd: float | None = 0.001, finish_reason: str = "stop"
) -> ModelResponse:
    """Build a well-formed model reply for the fake caller."""
    return ModelResponse(
        content=VALID_JSON, finish_reason=finish_reason, cost_usd=cost_usd
    )


def _invalid_response(cost_usd: float | None = 0.001) -> ModelResponse:
    """Build a reply whose content cannot be validated."""
    return ModelResponse(
        content=INVALID_JSON, finish_reason="stop", cost_usd=cost_usd
    )


class FakeCaller:
    """Return scripted replies or raise scripted transport errors per call."""

    def __init__(self, script: list[object]) -> None:
        """Store the scripted replies and start with an empty request log."""
        self._script = list(script)
        self.requests: list[ExtractionRequest] = []

    def complete(self, request: ExtractionRequest) -> ModelResponse:
        """Record the request and return or raise the next scripted item."""
        self.requests.append(request)
        item = self._script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class RecordingSleeper:
    """Record the waits requested between retries."""

    def __init__(self) -> None:
        """Start with an empty list of waits."""
        self.delays: list[float] = []

    def __call__(self, seconds: float) -> None:
        """Record one requested wait."""
        self.delays.append(seconds)


class FixedJitter:
    """Return a constant jitter so retry waits are deterministic."""

    def __init__(self, value: float) -> None:
        """Store the constant jitter value."""
        self._value = value

    def sample(self, max_seconds: float) -> float:
        """Return the stored jitter value."""
        return self._value


def _client(
    config: AppConfig,
    caller: FakeCaller,
    sleeper: RecordingSleeper | None = None,
    jitter: FixedJitter | None = None,
) -> ExtractionClient:
    """Build an extraction client with deterministic sleeps and jitter."""
    return ExtractionClient(
        config.model,
        config.safety,
        caller,
        sleeper if sleeper is not None else RecordingSleeper(),
        jitter if jitter is not None else FixedJitter(0.0),
    )


def test_uses_the_first_tier_when_the_reply_is_valid() -> None:
    """Return the first tier's result and its actual cost."""
    config = _config()
    caller = FakeCaller([_valid_response(cost_usd=0.002)])
    outcome = _client(config, caller).extract("a letter", None)
    assert outcome.model == config.model.tiers[0]
    assert outcome.result.child_name == "Joonas"
    assert outcome.spent_usd == 0.002
    assert len(caller.requests) == 1


def test_validation_failure_escalates_without_a_same_tier_retry() -> None:
    """Move to the next tier once a reply fails validation."""
    config = _config()
    caller = FakeCaller([_invalid_response(), _valid_response()])
    outcome = _client(config, caller).extract("a letter", None)
    assert outcome.model == config.model.tiers[1]
    assert [request.model for request in caller.requests] == list(
        config.model.tiers[:2]
    )


def test_unusable_finish_reason_escalates() -> None:
    """Move to the next tier when the model stops before finishing."""
    config = _config()
    caller = FakeCaller([_valid_response(finish_reason="length"), _valid_response()])
    outcome = _client(config, caller).extract("a letter", None)
    assert outcome.model == config.model.tiers[1]
    assert len(caller.requests) == 2


def test_transient_error_retries_the_same_tier_with_backoff() -> None:
    """Retry a timeout on the same tier after the backoff plus jitter."""
    config = _config()
    sleeper = RecordingSleeper()
    caller = FakeCaller(
        [
            ExtractionTransportError(TransportErrorKind.TIMEOUT),
            _valid_response(),
        ]
    )
    outcome = _client(config, caller, sleeper, FixedJitter(0.25)).extract(
        "a letter", None
    )
    assert outcome.model == config.model.tiers[0]
    assert sleeper.delays == [1.25]
    assert len(caller.requests) == 2


def test_retries_are_capped_then_the_next_tier_is_tried() -> None:
    """Give up on a tier after the configured retries and escalate."""
    config = _config()
    sleeper = RecordingSleeper()
    caller = FakeCaller(
        [
            ExtractionTransportError(TransportErrorKind.CONNECTION),
            ExtractionTransportError(TransportErrorKind.CONNECTION),
            ExtractionTransportError(TransportErrorKind.CONNECTION),
            _valid_response(),
        ]
    )
    outcome = _client(config, caller, sleeper, FixedJitter(0.5)).extract(
        "a letter", None
    )
    assert outcome.model == config.model.tiers[1]
    assert sleeper.delays == [1.5, 2.5]
    assert len(caller.requests) == 4


def test_retry_after_is_honoured() -> None:
    """Wait for the provider's requested Retry-After delay."""
    config = _config()
    sleeper = RecordingSleeper()
    caller = FakeCaller(
        [
            ExtractionTransportError(
                TransportErrorKind.HTTP_STATUS, status_code=429, retry_after_seconds=5.0
            ),
            _valid_response(),
        ]
    )
    _client(config, caller, sleeper, FixedJitter(99.0)).extract("a letter", None)
    assert sleeper.delays == [5.0]


def test_retry_after_beyond_the_limit_is_capped() -> None:
    """Cap a long Retry-After wait at the configured maximum."""
    config = _config()
    sleeper = RecordingSleeper()
    caller = FakeCaller(
        [
            ExtractionTransportError(
                TransportErrorKind.HTTP_STATUS,
                status_code=429,
                retry_after_seconds=45.0,
            ),
            _valid_response(),
        ]
    )
    outcome = _client(config, caller, sleeper).extract("a letter", None)
    assert outcome.model == config.model.tiers[0]
    assert sleeper.delays == [config.safety.max_retry_wait_seconds]
    assert len(caller.requests) == 2


def test_payment_required_is_never_retried() -> None:
    """Stop the ladder at once on a payment-required response."""
    config = _config()
    caller = FakeCaller(
        [ExtractionTransportError(TransportErrorKind.HTTP_STATUS, status_code=402)]
    )
    with pytest.raises(ExtractionFailed) as failure:
        _client(config, caller).extract("a letter", None)
    assert failure.value.reason is ExtractionFailureReason.REQUEST_REJECTED
    assert len(caller.requests) == 1


def test_server_error_within_range_is_retried() -> None:
    """Retry a 5xx status that falls within the retryable range."""
    config = _config()
    caller = FakeCaller(
        [
            ExtractionTransportError(TransportErrorKind.HTTP_STATUS, status_code=503),
            _valid_response(),
        ]
    )
    outcome = _client(config, caller).extract("a letter", None)
    assert outcome.model == config.model.tiers[0]
    assert len(caller.requests) == 2


def test_budget_precheck_skips_an_unaffordable_tier() -> None:
    """Fail the budget stop before any call when the tier cannot fit."""
    config = _config()
    config = replace(config, model=replace(config.model, cap_per_letter_usd=0.0001))
    caller = FakeCaller([_valid_response()])
    with pytest.raises(ExtractionFailed) as failure:
        _client(config, caller).extract("a letter", None)
    assert failure.value.reason is ExtractionFailureReason.BUDGET_EXHAUSTED
    assert caller.requests == []


def test_actual_cost_is_recorded_in_the_ledger() -> None:
    """Record the provider's actual usage cost after each call."""
    config = _config()
    caller = FakeCaller([_valid_response(cost_usd=0.05)])
    outcome = _client(config, caller).extract("a letter", None)
    assert outcome.spent_usd == 0.05


def test_missing_cost_charges_the_tier_worst_case() -> None:
    """Charge the tier's worst case when the provider omits usage cost."""
    config = _config()
    caller = FakeCaller([_valid_response(cost_usd=None)])
    outcome = _client(config, caller).extract("a letter", None)
    assert outcome.spent_usd == config.safety.tier_worst_case_usd[0]


def test_spending_blocks_a_later_escalation() -> None:
    """Stop escalating when the spent total cannot fit the next tier."""
    config = _config()
    caller = FakeCaller([_invalid_response(cost_usd=0.09)])
    with pytest.raises(ExtractionFailed) as failure:
        _client(config, caller).extract("a letter", None)
    assert failure.value.reason is ExtractionFailureReason.VALIDATION_FAILURE
    assert len(caller.requests) == 1


def test_a_valid_result_never_escalates() -> None:
    """Stop the ladder after a valid first-tier result."""
    config = _config()
    caller = FakeCaller([_valid_response(), _valid_response()])
    outcome = _client(config, caller).extract("a letter", None)
    assert outcome.model == config.model.tiers[0]
    assert len(caller.requests) == 1


def test_every_tier_failing_logs_the_reason_without_the_letter(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Log the final failure reason without any letter text."""
    config = _config()
    caller = FakeCaller([_invalid_response() for _ in config.model.tiers])
    with caplog.at_level("WARNING"):
        with pytest.raises(ExtractionFailed):
            _client(config, caller).extract("a secret letter", None)
    assert ExtractionFailureReason.VALIDATION_FAILURE.value in caplog.text
    assert "a secret letter" not in caplog.text


def test_exhausting_every_tier_reports_the_last_reason() -> None:
    """Report the final failure reason after all tiers fail validation."""
    config = _config()
    caller = FakeCaller([_invalid_response() for _ in config.model.tiers])
    with pytest.raises(ExtractionFailed) as failure:
        _client(config, caller).extract("a letter", None)
    assert failure.value.reason is ExtractionFailureReason.VALIDATION_FAILURE
    assert [request.model for request in caller.requests] == list(config.model.tiers)


def test_a_failed_ladder_reports_the_spend_it_burned() -> None:
    """Report the accumulated spend when every tier fails validation."""
    config = _config()
    caller = FakeCaller([_invalid_response(cost_usd=0.001) for _ in config.model.tiers])
    with pytest.raises(ExtractionFailed) as failure:
        _client(config, caller).extract("a letter", None)
    assert failure.value.spent_usd == pytest.approx(0.003)


def test_a_budget_stop_reports_the_spend_it_burned() -> None:
    """Report the spend recorded so far when the next tier is unaffordable."""
    config = _config()
    config = replace(config, model=replace(config.model, cap_per_letter_usd=0.0065))
    caller = FakeCaller([_invalid_response(cost_usd=None)])
    with pytest.raises(ExtractionFailed) as failure:
        _client(config, caller).extract("a letter", None)
    assert failure.value.reason is ExtractionFailureReason.VALIDATION_FAILURE
    assert failure.value.spent_usd == pytest.approx(
        config.safety.tier_worst_case_usd[0]
    )
    assert len(caller.requests) == 1
