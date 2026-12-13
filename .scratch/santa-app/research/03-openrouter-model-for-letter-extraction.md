# OpenRouter Model Selection & Extraction

Date: 2026-12-13
Status: Final
Research Ticket: [03](../issues/03-openrouter-model-for-letter-extraction.md)

## Summary

The core of the "Letters to Santa AI" application relies on high-fidelity multimodal extraction of toy lists and addresses from images of handwritten letters. We use OpenRouter as the unified API gateway to access state-of-the-art vision models with strict schema enforcement.

## 1. Recommended Models (Dec 2026)

| Tier | Model ID | Strengths | Cost (In/Out 1M) |
| :--- | :--- | :--- | :--- |
| **Primary** | `openai/gpt-6.2-sol` | Native **Strict JSON Mode**, top-tier vision, high reliability. | $2.00 / $10.00 |
| **Fallback** | `google/gemini-3.5-flash` | High speed, large 1M context, cost-effective vision. | $1.50 / $9.00 |
| **Efficiency** | `openai/gpt-6-luna` | Extremely low latency for basic text-only validation. | $0.10 / $0.50 |

## 2. Integration Strategy (LangChain)

To ensure reliable extraction, we utilize LangChain's `with_structured_output` with OpenRouter-specific provider hints.

```python
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

# 1. Define the schema
class SantaLetter(BaseModel):
    toys: list[str] = Field(description="List of toys requested")
    address: str | None = Field(description="Sender's mailing address")
    is_valid_letter: bool = Field(description="True if this is a real letter to Santa")

# 2. Configure for OpenRouter with Strict Mode
model = ChatOpenAI(
    model="openai/gpt-6.2-sol",
    base_url="https://openrouter.ai/api/v1",
    openai_api_key="sk-or-...",
    extra_body={
        "provider": {
            "require_parameters": True, # Forces use of providers supporting JSON schema
            "sort": "latency"
        }
    }
).with_structured_output(SantaLetter, method="json_schema", strict=True)
```

## 3. Operational Guardrails

- **Strict Schema Enforcement**: By setting `strict=True`, we leverage the provider's native ability to constrain output to our Pydantic schema, eliminating the need for post-hoc parsing.
- **Multimodal Context**: Images should be passed as Base64 strings. Models like GPT-6.2 Sol support high-resolution processing (up to 2000px side), which is critical for deciphering handwriting.
- **Error Resilience**:
    - **429 Handling**: Use `tenacity` for exponential backoff on rate limits.
    - **Response Healing**: OpenRouter's built-in healing (enabled by default) fixes minor JSON syntax errors for non-streaming requests.
    - **Length Truncation**: Monitor `finish_reason`. If it is `"length"`, retry with an increased `max_tokens` limit.

## 4. Sources

- [OpenRouter Structured Outputs Guide](https://openrouter.ai/docs/guides/features/structured-outputs)
- [OpenRouter Model Index](https://openrouter.ai/docs/llms.txt)
- [Gemini 3.5 Flash Model Data](https://openrouter.ai/google/gemini-3.5-flash)
