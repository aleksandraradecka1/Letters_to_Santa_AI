"""Parse provider responses and retry headers for extraction calls."""

import logging
import math
from collections.abc import Mapping
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from pydantic import BaseModel

LOGGER = logging.getLogger(__name__)


def build_response_format(model_type: type[BaseModel]) -> dict[str, object]:
    """Build a strict JSON schema response format for a pydantic model."""
    schema = model_type.model_json_schema()
    _enforce_strict_schema(schema)
    return {
        "type": "json_schema",
        "json_schema": {
            "name": model_type.__name__,
            "strict": True,
            "schema": schema,
        },
    }


def _enforce_strict_schema(node: object) -> None:
    """Recursively require every object field to satisfy strict structured output."""
    if isinstance(node, dict):
        properties = node.get("properties")
        if isinstance(properties, dict):
            node["additionalProperties"] = False
            node["required"] = list(properties.keys())
            for property_schema in properties.values():
                if isinstance(property_schema, dict):
                    property_schema.pop("default", None)
        for value in node.values():
            _enforce_strict_schema(value)
    elif isinstance(node, list):
        for item in node:
            _enforce_strict_schema(item)


def parse_retry_after(value: str | None) -> float | None:
    """Parse a Retry-After header value into a non-negative wait in seconds."""
    if value is None:
        return None
    stripped = value.strip()
    if not stripped:
        return None
    try:
        seconds = float(stripped)
    except ValueError:
        try:
            target = parsedate_to_datetime(stripped)
        except (TypeError, ValueError, OverflowError):
            return None
        if target.tzinfo is None:
            target = target.replace(tzinfo=timezone.utc)
        seconds = (target - datetime.now(timezone.utc)).total_seconds()
    if not math.isfinite(seconds):
        return None
    return float(max(seconds, 0))


def extract_usage_cost(metadata: Mapping[str, object]) -> float | None:
    """Read the actual dollar cost from OpenRouter response metadata."""
    token_usage = metadata.get("token_usage")
    if isinstance(token_usage, Mapping):
        cost = _read_cost(token_usage)
        if cost is not None:
            return cost
    usage = metadata.get("usage")
    if isinstance(usage, Mapping):
        return _read_cost(usage)
    return None


def extract_content_text(content: object) -> str | None:
    """Read plain assistant text from a string or a list of content blocks."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, Mapping):
                text = block.get("text")
                if isinstance(text, str):
                    parts.append(text)
        if parts:
            return "".join(parts)
    return None


def extract_finish_reason(metadata: Mapping[str, object]) -> str | None:
    """Read the provider finish reason from response metadata."""
    finish_reason = metadata.get("finish_reason")
    if isinstance(finish_reason, str):
        return finish_reason
    return None


def _read_cost(usage: Mapping[str, object]) -> float | None:
    """Read a finite numeric cost from a usage mapping."""
    cost = usage.get("cost")
    if (
        isinstance(cost, bool)
        or not isinstance(cost, (int, float))
        or not math.isfinite(cost)
    ):
        return None
    return float(cost)
