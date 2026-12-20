"""Extract structured letter details through the OpenRouter model ladder."""

import base64
import logging
import random
import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from typing import Protocol

import httpx
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from openai import APIConnectionError, APIStatusError, APITimeoutError
from pydantic import ValidationError

from letters_to_santa_ai.clients.extraction_utils import (
    build_response_format,
    extract_content_text,
    extract_finish_reason,
    extract_usage_cost,
    parse_retry_after,
)
from letters_to_santa_ai.config import (
    AppConfig,
    ModelConfig,
    OpenRouterServiceConfig,
    SafetyConfig,
)
from letters_to_santa_ai.schemas import ExtractionResult, LetterImage

LOGGER = logging.getLogger(__name__)

type Sleeper = Callable[[float], None]


class TransportErrorKind(str, Enum):
    """Name the kind of transport failure from one provider call."""

    TIMEOUT = "timeout"
    CONNECTION = "connection"
    HTTP_STATUS = "http_status"
    INVALID_RESPONSE = "invalid_response"


class ExtractionFailureReason(str, Enum):
    """Name why the extraction ladder could not return a valid result."""

    VALIDATION_FAILURE = "validation_failure"
    UNUSABLE_RESULT = "unusable_result"
    RETRIES_EXHAUSTED = "retries_exhausted"
    BUDGET_EXHAUSTED = "budget_exhausted"
    REQUEST_REJECTED = "request_rejected"


class ExtractionTransportError(Exception):
    """Signal a failed provider call with its retry-relevant details."""

    def __init__(
        self,
        kind: TransportErrorKind,
        status_code: int | None = None,
        retry_after_seconds: float | None = None,
    ) -> None:
        """Store the failure kind, optional HTTP status, and optional retry wait."""
        self.kind = kind
        self.status_code = status_code
        self.retry_after_seconds = retry_after_seconds
        super().__init__(kind.value)


class ExtractionFailed(Exception):
    """Signal that extraction failed after exhausting the model ladder."""

    def __init__(
        self,
        reason: ExtractionFailureReason,
        status_code: int | None = None,
        model: str | None = None,
        spent_usd: float = 0.0,
    ) -> None:
        """Store the failure reason, optional HTTP status, last model, and spend."""
        self.reason = reason
        self.status_code = status_code
        self.model = model
        self.spent_usd = spent_usd
        super().__init__(reason.value)


@dataclass
class ExtractionLedger:
    """Track per-letter extraction spending against a dollar cap."""

    cap_usd: float
    spent_usd: float = 0.0

    def can_afford(self, worst_case_usd: float) -> bool:
        """Check whether one more worst-case attempt fits within the cap."""
        return self.spent_usd + worst_case_usd <= self.cap_usd

    def record(self, actual_cost_usd: float) -> None:
        """Add the actual cost of a completed attempt to the spent total."""
        self.spent_usd += actual_cost_usd


@dataclass(frozen=True)
class ExtractionRequest:
    """Hold one tier's extraction request and letter content."""

    model: str
    system_prompt: str
    letter_text: str
    image: LetterImage | None


@dataclass(frozen=True)
class ModelResponse:
    """Hold the raw text, finish reason, and cost of one model reply."""

    content: str | None
    finish_reason: str | None
    cost_usd: float | None


@dataclass(frozen=True)
class ExtractionOutcome:
    """Hold a validated extraction and the model that produced it."""

    result: ExtractionResult
    model: str
    spent_usd: float


class ExtractionModelCaller(Protocol):
    """Send one extraction request to a model provider."""

    def complete(self, request: ExtractionRequest) -> ModelResponse:
        """Return the raw model reply or raise a transport error."""
        ...


class JitterSource(Protocol):
    """Supply a jitter delay for retry backoff."""

    def sample(self, max_seconds: float) -> float:
        """Return a non-negative jitter delay within the bound."""
        ...


class RandomJitter:
    """Sample retry jitter uniformly within the configured bound."""

    def sample(self, max_seconds: float) -> float:
        """Return a random delay between zero and the bound."""
        return random.uniform(0, max_seconds)


class OpenRouterModelCaller:
    """Call one OpenRouter tier with strict structured outputs."""

    def __init__(
        self,
        model_config: ModelConfig,
        safety: SafetyConfig,
        openrouter_config: OpenRouterServiceConfig,
        api_key: str,
        http_client: httpx.Client | None = None,
    ) -> None:
        """Store the provider settings needed for one extraction call."""
        self._model_config = model_config
        self._safety = safety
        self._openrouter_config = openrouter_config
        self._api_key = api_key
        self._http_client = http_client

    def complete(self, request: ExtractionRequest) -> ModelResponse:
        """Call OpenRouter with structured outputs and return the raw reply."""
        tier_index = self._model_config.tiers.index(request.model)
        chat_model = self._build_chat_model(request.model, tier_index)
        structured_model = chat_model.bind(
            response_format=build_response_format(ExtractionResult),
            max_completion_tokens=self._model_config.max_completion_tokens,
        )
        messages = [
            SystemMessage(content=request.system_prompt),
            self._build_user_message(request),
        ]
        try:
            raw = structured_model.invoke(messages)
        except APIStatusError as error:
            raise self._translate_status_error(error) from error
        except APITimeoutError as error:
            raise ExtractionTransportError(TransportErrorKind.TIMEOUT) from error
        except APIConnectionError as error:
            raise ExtractionTransportError(TransportErrorKind.CONNECTION) from error
        if not isinstance(raw, AIMessage):
            raise ExtractionTransportError(TransportErrorKind.INVALID_RESPONSE)
        return ModelResponse(
            content=extract_content_text(raw.content),
            finish_reason=extract_finish_reason(raw.response_metadata),
            cost_usd=extract_usage_cost(raw.response_metadata),
        )

    def _build_chat_model(self, model_name: str, tier_index: int) -> ChatOpenAI:
        """Create a ChatOpenAI client for one ladder tier."""
        price = self._model_config.provider.max_price[tier_index]
        extra_body: dict[str, object] = {
            "reasoning": {"effort": self._model_config.reasoning_effort},
            "provider": {
                "require_parameters": self._model_config.provider.require_parameters,
                "sort": self._model_config.provider.sort,
                "max_price": {
                    "prompt": price.prompt,
                    "completion": price.completion,
                    "request": price.request,
                },
            },
        }
        return ChatOpenAI(
            model=model_name,
            base_url=self._model_config.base_url,
            api_key=self._api_key,
            timeout=self._safety.llm_timeout_seconds,
            max_retries=0,
            extra_body=extra_body,
            http_client=self._http_client,
        )

    def _build_user_message(self, request: ExtractionRequest) -> HumanMessage:
        """Build the text or multimodal user message for one letter."""
        if request.image is None:
            return HumanMessage(content=request.letter_text)
        encoded = base64.b64encode(request.image.data).decode("ascii")
        content: list[dict[str, object]] = []
        if request.letter_text:
            content.append({"type": "text", "text": request.letter_text})
        content.append(
            {
                "type": "image_url",
                "image_url": {
                    "url": (
                        f"data:{request.image.media_type};base64,{encoded}"
                    )
                },
            }
        )
        return HumanMessage(content=content)

    def _translate_status_error(
        self, error: APIStatusError
    ) -> ExtractionTransportError:
        """Translate an HTTP error into a typed transport failure."""
        headers = error.response.headers if error.response is not None else None
        retry_after = None
        if headers is not None:
            header_value = headers.get(self._openrouter_config.retry_after_header)
            retry_after = parse_retry_after(header_value)
        return ExtractionTransportError(
            TransportErrorKind.HTTP_STATUS,
            status_code=error.status_code,
            retry_after_seconds=retry_after,
        )


class ExtractionClient:
    """Run the extraction model ladder with validation, retries, and budget stops."""

    def __init__(
        self,
        model: ModelConfig,
        safety: SafetyConfig,
        caller: ExtractionModelCaller,
        sleeper: Sleeper | None = None,
        jitter: JitterSource | None = None,
    ) -> None:
        """Store the extraction policy and its injected collaborators."""
        self._model = model
        self._safety = safety
        self._caller = caller
        self._sleeper = sleeper if sleeper is not None else time.sleep
        self._jitter = jitter if jitter is not None else RandomJitter()

    @classmethod
    def from_config(
        cls,
        config: AppConfig,
        api_key: str,
        sleeper: Sleeper | None = None,
        jitter: JitterSource | None = None,
    ) -> "ExtractionClient":
        """Build a client wired to the OpenRouter model adapter."""
        caller = OpenRouterModelCaller(
            config.model,
            config.safety,
            config.services.openrouter,
            api_key,
        )
        return cls(config.model, config.safety, caller, sleeper, jitter)

    def extract(
        self, letter_text: str, image: LetterImage | None
    ) -> ExtractionOutcome:
        """Extract one letter through the ladder within the letter's budget."""
        ledger = ExtractionLedger(cap_usd=self._model.cap_per_letter_usd)
        last_reason: ExtractionFailureReason | None = None
        last_status: int | None = None
        last_model: str | None = None
        tier_count = len(self._model.tiers)
        for tier_index, model_name in enumerate(self._model.tiers):
            last_model = model_name
            worst_case = self._safety.tier_worst_case_usd[tier_index]
            request = ExtractionRequest(
                model=model_name,
                system_prompt=self._model.system_prompt,
                letter_text=letter_text,
                image=image,
            )
            retries_used = 0
            while True:
                if not ledger.can_afford(worst_case):
                    LOGGER.warning(
                        "The letter's extraction budget is used up; stopping."
                    )
                    raise ExtractionFailed(
                        last_reason
                        if last_reason is not None
                        else ExtractionFailureReason.BUDGET_EXHAUSTED,
                        status_code=None,
                        model=model_name,
                        spent_usd=ledger.spent_usd,
                    )
                try:
                    response = self._caller.complete(request)
                except ExtractionTransportError as error:
                    if not self._is_retryable(error):
                        LOGGER.warning(
                            "The extraction provider refused the request (%s); stopping.",
                            self._describe_error(error),
                        )
                        raise ExtractionFailed(
                            ExtractionFailureReason.REQUEST_REJECTED,
                            status_code=error.status_code,
                            model=model_name,
                            spent_usd=ledger.spent_usd,
                        ) from error
                    last_status = error.status_code
                    if retries_used >= self._safety.max_llm_retries:
                        LOGGER.warning(
                            "Model %d of %d did not answer after %d attempts; trying the next model.",
                            tier_index + 1,
                            tier_count,
                            retries_used + 1,
                        )
                        last_reason = ExtractionFailureReason.RETRIES_EXHAUSTED
                        break
                    delay = self._retry_delay(retries_used, error.retry_after_seconds)
                    retries_used += 1
                    LOGGER.warning(
                        "Model %d of %d is temporarily unavailable; retrying in %.1f seconds.",
                        tier_index + 1,
                        tier_count,
                        delay,
                    )
                    self._sleeper(delay)
                    continue
                actual_cost = response.cost_usd
                charged = actual_cost if actual_cost is not None else worst_case
                ledger.record(charged)
                if response.finish_reason in self._model.unusable_finish_reasons:
                    LOGGER.warning(
                        "Model %d of %d stopped early; trying the next model.",
                        tier_index + 1,
                        tier_count,
                    )
                    last_reason = ExtractionFailureReason.UNUSABLE_RESULT
                    last_status = None
                    break
                content = response.content
                try:
                    result = ExtractionResult.model_validate_json(
                        content if content is not None else ""
                    )
                except (ValidationError, ValueError):
                    LOGGER.warning(
                        "Model %d of %d gave an unusable answer; trying the next model.",
                        tier_index + 1,
                        tier_count,
                    )
                    last_reason = ExtractionFailureReason.VALIDATION_FAILURE
                    last_status = None
                    break
                LOGGER.info(
                    "Model %d of %d read the letter (spent $%.4f so far).",
                    tier_index + 1,
                    tier_count,
                    ledger.spent_usd,
                )
                return ExtractionOutcome(
                    result=result,
                    model=model_name,
                    spent_usd=ledger.spent_usd,
                )
        final_reason = (
            last_reason
            if last_reason is not None
            else ExtractionFailureReason.BUDGET_EXHAUSTED
        )
        LOGGER.warning("Could not read the letter (%s).", final_reason.value)
        raise ExtractionFailed(
            final_reason,
            status_code=last_status,
            model=last_model,
            spent_usd=ledger.spent_usd,
        )

    def _is_retryable(self, error: ExtractionTransportError) -> bool:
        """Check whether a transport failure deserves a same-tier retry."""
        if error.kind in (
            TransportErrorKind.TIMEOUT,
            TransportErrorKind.CONNECTION,
            TransportErrorKind.INVALID_RESPONSE,
        ):
            return True
        if error.status_code is None:
            return False
        if error.status_code in self._safety.retryable_status_codes:
            return True
        return (
            self._safety.retryable_status_min
            <= error.status_code
            <= self._safety.retryable_status_max
        )

    def _retry_delay(
        self, retry_index: int, retry_after: float | None
    ) -> float:
        """Choose the wait before the next retry attempt."""
        if retry_after is not None:
            return min(retry_after, self._safety.max_retry_wait_seconds)
        backoff = self._safety.retry_backoff_seconds[retry_index]
        jitter = self._jitter.sample(self._safety.retry_jitter_seconds)
        return backoff + jitter

    def _describe_error(self, error: ExtractionTransportError) -> str:
        """Describe a transport error without exposing provider messages."""
        if error.kind is TransportErrorKind.TIMEOUT:
            return TransportErrorKind.TIMEOUT.value
        if error.kind is TransportErrorKind.CONNECTION:
            return TransportErrorKind.CONNECTION.value
        if error.kind is TransportErrorKind.HTTP_STATUS and error.status_code is not None:
            return f"HTTP {error.status_code}"
        return TransportErrorKind.INVALID_RESPONSE.value
