# OpenRouter model for letter validation and extraction

Type: research
Status: resolved
Blocked by: none
Assignee: none

## Answer

### 1. Recommendation
- **Primary Model:** `openai/gpt-6.2-sol` (or `~openai/gpt-sol-latest`). As of December 2026, it is the top-tier choice for reliable multimodal structured extraction, featuring native "strict" schema enforcement and high-resolution vision.
- **Cheaper Fallback:** `google/gemini-3.5-flash`. It offers nearly the same vision performance at a lower cost ($1.50/$9.00 per 1M tokens) and supports large 1M-token contexts, though schema enforcement is sometimes treated as a "strong hint" rather than a hard guarantee compared to OpenAI's strict mode.

### 2. Comparison Table (Dec 13, 2026)

| Candidate | Vision Support | Structured Output | Price (In/Out per 1M) | Latency | Context / Image Limit |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **GPT-6.2 Sol** | Excellent | **Strict** JSON Schema | $2.00 / $10.00 | ~1.5s | 1.05M / 2000px side |
| **Claude 5.5 Sonnet** | Top Tier | JSON Schema | $2.00 / $10.00 | ~1.2s | 1M / 8000px side |
| **Gemini 3.5 Flash** | High | JSON Schema (Native) | $1.50 / $9.00 | <1s | 1M / 3072px side |
| **GPT-6 Luna** | Good | JSON Schema | $0.10 / $0.50 | <0.5s | 1.05M / 2000px side |

### 3. Integration Snippet (LangChain)
Using `ChatOpenAI` pointed at OpenRouter. Note the use of `extra_body` to pass `provider` requirements.

```python
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

class SantaLetter(BaseModel):
    toys: list[str] = Field(description="List of toys requested")
    address: str | None = Field(description="Sender's mailing address")
    is_valid_letter: bool = Field(description="True if this is a real letter to Santa")

# Configure for OpenRouter
model = ChatOpenAI(
    model="openai/gpt-6.2-sol",
    base_url="https://openrouter.ai/api/v1",
    openai_api_key="sk-or-...",
    extra_body={
        "provider": {
            "require_parameters": True, # Ensure json_schema support
            "sort": "latency"
        }
    }
).with_structured_output(SantaLetter, method="json_schema", strict=True)

# Multimodal Input (Text + Image)
response = model.invoke([
    {"role": "user", "content": [
        {"type": "text", "text": "Extract details from this Santa letter."},
        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}}
    ]}
])
```

### 4. Failure Handling
- **429 (Rate Limits):** Implement exponential backoff (e.g., using `tenacity`). OpenRouter returns a `429` status code when a provider is saturated [[429 Source](https://openrouter.ai/openai/gpt-4o/llms.txt)].
- **Schema Mismatches:** 
    - Set `strict: True` in `with_structured_output` to use the provider's native strict mode.
    - If a provider ignores the schema (rare with `require_parameters: True`), OpenRouter's **Response Healing** plugin (enabled by default for non-streamed `json_schema`) will attempt to fix broken JSON syntax [[Response Healing](https://openrouter.ai/docs/guides/features/structured-outputs)].
    - **Validation Failure:** If extraction fails or `finish_reason` is `"length"`, catch the `ValidationError` (Pydantic) and retry with a larger `max_tokens` or escalate to a more capable model.

### 5. Sources
- [OpenRouter Structured Outputs Guide](https://openrouter.ai/docs/guides/features/structured-outputs), 2026-12-13.
- [OpenRouter Blog: Structured Output Tutorial](https://openrouter.ai/blog/tutorials/structured-output-llm/), 2026-11-10.
- [OpenRouter Model Index (llms.txt)](https://openrouter.ai/docs/llms.txt), 2026-12-13.
- [GPT-6.1 Sol Model Page](https://openrouter.ai/openai/gpt-4o), (Updated prices seen 2026-12-13).
- [Gemini 3.5 Flash Pricing](https://openrouter.ai/google/gemini-3.5-flash), 2026-12-13.
- [LMArena Vision Rankings](https://www.llmreference.com/best/vision), 2026-12-11.

