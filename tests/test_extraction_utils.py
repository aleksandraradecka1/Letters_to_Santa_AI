"""Test provider response parsing and strict schema construction."""

from letters_to_santa_ai.clients.extraction_utils import (
    build_response_format,
    extract_content_text,
    extract_finish_reason,
    extract_usage_cost,
    parse_retry_after,
)
from letters_to_santa_ai.schemas import ExtractionResult


def test_build_response_format_marks_every_field_required() -> None:
    """Require every object field so the schema satisfies strict mode."""
    response_format = build_response_format(ExtractionResult)
    schema = response_format["json_schema"]["schema"]
    assert schema["required"] == [
        "is_letter_to_santa",
        "child_name",
        "toys",
        "address",
        "geocoding_address",
    ]
    assert schema["$defs"]["ToyExtraction"]["required"] == ["name", "quantity"]


def test_build_response_format_forbids_extra_fields() -> None:
    """Reject additional properties on every object node."""
    response_format = build_response_format(ExtractionResult)
    schema = response_format["json_schema"]["schema"]
    assert schema["additionalProperties"] is False
    assert schema["$defs"]["ToyExtraction"]["additionalProperties"] is False


def test_build_response_format_drops_defaults() -> None:
    """Drop property defaults that strict mode forbids."""
    response_format = build_response_format(ExtractionResult)
    schema = response_format["json_schema"]["schema"]
    quantity = schema["$defs"]["ToyExtraction"]["properties"]["quantity"]
    assert "default" not in quantity


def test_build_response_format_names_the_model() -> None:
    """Name the response format after the extraction schema."""
    response_format = build_response_format(ExtractionResult)
    assert response_format["type"] == "json_schema"
    assert response_format["json_schema"]["name"] == "ExtractionResult"
    assert response_format["json_schema"]["strict"] is True


def test_parse_retry_after_reads_seconds() -> None:
    """Read a numeric Retry-After value as seconds."""
    assert parse_retry_after(" 12 ") == 12.0


def test_parse_retry_after_reads_http_date() -> None:
    """Read an HTTP-date Retry-After value as a positive wait."""
    wait = parse_retry_after("Wed, 21 Oct 2099 07:28:00 GMT")
    assert wait is not None
    assert wait > 0


def test_parse_retry_after_rejects_missing_or_invalid() -> None:
    """Return no wait for absent, blank, or junk values."""
    assert parse_retry_after(None) is None
    assert parse_retry_after("   ") is None
    assert parse_retry_after("soon") is None


def test_parse_retry_after_clamps_negative_seconds() -> None:
    """Clamp a negative wait to zero."""
    assert parse_retry_after("-5") == 0.0


def test_extract_content_text_reads_a_string() -> None:
    """Return plain assistant text unchanged."""
    assert extract_content_text("hello") == "hello"


def test_extract_content_text_joins_content_blocks() -> None:
    """Join the text of list-style content blocks."""
    content = [{"type": "text", "text": "a"}, {"type": "text", "text": "b"}]
    assert extract_content_text(content) == "ab"


def test_extract_content_text_returns_none_for_other_values() -> None:
    """Return no text for unusable content shapes."""
    assert extract_content_text(None) is None
    assert extract_content_text(42) is None


def test_extract_usage_cost_reads_token_usage() -> None:
    """Read the cost from the token usage mapping."""
    assert extract_usage_cost({"token_usage": {"cost": 0.0005}}) == 0.0005


def test_extract_usage_cost_reads_usage_fallback() -> None:
    """Read the cost from a usage mapping when token usage is absent."""
    assert extract_usage_cost({"usage": {"cost": 0.25}}) == 0.25


def test_extract_usage_cost_rejects_non_numeric() -> None:
    """Return no cost for missing or non-numeric values."""
    assert extract_usage_cost({}) is None
    assert extract_usage_cost({"token_usage": {"cost": "free"}}) is None
    assert extract_usage_cost({"token_usage": {"cost": True}}) is None


def test_extract_finish_reason_reads_value() -> None:
    """Read the finish reason string from metadata."""
    assert extract_finish_reason({"finish_reason": "stop"}) == "stop"
    assert extract_finish_reason({}) is None
