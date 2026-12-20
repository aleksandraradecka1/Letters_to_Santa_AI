"""Contract-test the OpenRouter adapter against the recorded fixture."""

import base64
import json
from collections.abc import Callable
from pathlib import Path

import httpx

from letters_to_santa_ai.clients.extraction import (
    ExtractionRequest,
    ExtractionTransportError,
    OpenRouterModelCaller,
    TransportErrorKind,
)
from letters_to_santa_ai.config import AppConfig, ConfigLoader
from letters_to_santa_ai.schemas import ExtractionResult, LetterImage

FIXTURE_PATH = (
    Path(__file__).resolve().parent / "fixtures" / "openrouter_extraction.json"
)


def _fixture_text() -> str:
    """Read the recorded extraction fixture as raw JSON text."""
    return FIXTURE_PATH.read_text(encoding="utf-8")


def _config() -> AppConfig:
    """Load the repository configuration once per test."""
    return ConfigLoader().load()


def _chat_completion(content: str, cost: float | None = 0.0005) -> dict[str, object]:
    """Build a minimal OpenRouter chat completion body."""
    usage: dict[str, object] = {
        "prompt_tokens": 10,
        "completion_tokens": 20,
        "total_tokens": 30,
    }
    if cost is not None:
        usage["cost"] = cost
    return {
        "id": "chatcmpl-1",
        "object": "chat.completion",
        "created": 1,
        "model": "openai/gpt-6-luna",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
            }
        ],
        "usage": usage,
    }


def _caller(
    config: AppConfig, handler: Callable[[httpx.Request], httpx.Response]
) -> OpenRouterModelCaller:
    """Build an OpenRouter caller whose HTTP transport is mocked."""
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return OpenRouterModelCaller(
        config.model,
        config.safety,
        config.services.openrouter,
        "sk-test",
        http_client=client,
    )


def _request(config: AppConfig, image: LetterImage | None = None) -> ExtractionRequest:
    """Build one extraction request for the first ladder tier."""
    return ExtractionRequest(
        model=config.model.tiers[0],
        system_prompt=config.model.system_prompt,
        letter_text="Dear Santa, I would like a storybook.",
        image=image,
    )


def test_recorded_fixture_is_a_valid_extraction() -> None:
    """Validate the recorded fixture against the extraction schema."""
    result = ExtractionResult.model_validate_json(_fixture_text())
    assert result.is_letter_to_santa is True
    assert result.child_name == "Joonas"
    assert result.address == "Kluuvisi, Rovaniemi, Finland"
    assert result.geocoding_address == "Kluuvisi, Rovaniemi, Finland"
    assert [toy.name for toy in result.toys] == ["a storybook to read before bed"]


def test_openrouter_caller_round_trips_the_fixture() -> None:
    """Send a strict structured request and read the recorded reply."""
    config = _config()
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        """Capture the request body and replay the fixture reply."""
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json=_chat_completion(_fixture_text()))

    response = _caller(config, handler).complete(_request(config))
    assert response.finish_reason == "stop"
    assert response.cost_usd == 0.0005
    parsed = ExtractionResult.model_validate_json(response.content or "")
    assert parsed == ExtractionResult.model_validate_json(_fixture_text())
    body = captured["body"]
    assert isinstance(body, dict)
    assert body["model"] == config.model.tiers[0]
    assert body["max_completion_tokens"] == config.model.max_completion_tokens
    assert body["response_format"]["type"] == "json_schema"
    assert body["response_format"]["json_schema"]["strict"] is True
    assert (
        body["response_format"]["json_schema"]["schema"]["additionalProperties"]
        is False
    )
    assert body["reasoning"] == {"effort": config.model.reasoning_effort}
    assert body["provider"] == {
        "require_parameters": config.model.provider.require_parameters,
        "sort": config.model.provider.sort,
        "max_price": {
            "prompt": config.model.provider.max_price[0].prompt,
            "completion": config.model.provider.max_price[0].completion,
            "request": config.model.provider.max_price[0].request,
        },
    }


def test_openrouter_caller_sends_a_multimodal_message() -> None:
    """Attach the processed letter image as a data URL content block."""
    config = _config()
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        """Capture the request body and replay a valid reply."""
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json=_chat_completion(_fixture_text()))

    image = LetterImage(
        data=b"\x89PNG\r\n\x1a\n",
        media_type="image/png",
        format="PNG",
        width=4,
        height=4,
    )
    _caller(config, handler).complete(_request(config, image))
    body = captured["body"]
    assert isinstance(body, dict)
    content = body["messages"][1]["content"]
    assert isinstance(content, list)
    assert content[0]["type"] == "text"
    assert content[1]["type"] == "image_url"
    prefix = "data:image/png;base64,"
    assert content[1]["image_url"]["url"].startswith(prefix)
    encoded = content[1]["image_url"]["url"][len(prefix) :]
    assert base64.b64decode(encoded) == image.data


def test_openrouter_caller_translates_status_and_retry_after() -> None:
    """Turn an HTTP error into a typed transport failure with Retry-After."""
    config = _config()

    def handler(request: httpx.Request) -> httpx.Response:
        """Replay a rate-limited response with a Retry-After header."""
        return httpx.Response(
            429,
            headers={"Retry-After": "7"},
            json={"error": {"message": "slow down"}},
        )

    try:
        _caller(config, handler).complete(_request(config))
    except ExtractionTransportError as error:
        assert error.kind is TransportErrorKind.HTTP_STATUS
        assert error.status_code == 429
        assert error.retry_after_seconds == 7.0
    else:
        raise AssertionError("expected a transport error")
