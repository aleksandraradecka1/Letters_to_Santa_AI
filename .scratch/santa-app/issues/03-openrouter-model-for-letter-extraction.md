# OpenRouter model for letter validation and extraction

Type: research
Status: resolved
Blocked by: none
Assignee: none

## Answer

### 1. Recommendation
- **Start with `openai/gpt-6-luna`.** Live OpenRouter data (2026-12-16) confirms it is multimodal (`text + image + file → text`), supports `structured_outputs`, `response_format` and `tools`, has a 1,050,000-token context / 128,000 max output, and costs $0.10 / $0.50 per 1M tokens ($0.01 / $0.125 cache read/write; $0.20 / $0.75 above 272k prompt tokens). The earlier "text-only validator" framing was wrong; Luna is a viable full extraction model and ~20x cheaper than Sol.
- **Escalate in the app, not via OpenRouter's `models` fallback.** Validate the Pydantic result, then retry with the next tier only if validation fails (or the result is clearly unusable) and the per-letter budget allows:
  1. `openai/gpt-6-luna` — $0.10 / $0.50
  2. `google/gemini-3.5-flash` — $1.50 / $9.00
  3. `openai/gpt-6.2-sol` — $2.00 / $10.00 (premium escalation only)
- OpenRouter's automatic `models` array fires on API/transport errors (rate limits, downtime, context length), **not** on schema/semantic validation failures, and bills the model actually used — so a fallback chain containing premium models raises the worst-case cost of every call. Keep escalation app-orchestrated with a separate `max_price` and token cap per tier.
- Vision quality on handwritten letters is not benchmarked here; the starting model is a cost choice to validate against the demo letters. If Luna's handwriting extraction is too weak, drop tier 1 from config rather than changing code.

### 2. Verified candidate comparison (live OpenRouter models, 2026-12-16)

| Model ID | Price In/Out ($/1M) | Input modalities | Structured outputs / response_format / tools | Context / max output |
| :--- | :--- | :--- | :--- | :--- |
| `openai/gpt-6-luna` | $0.10 / $0.50 | text, image, file | yes / yes / yes | 1.05M / 128k |
| `google/gemini-3.5-flash` | $1.50 / $9.00 | text, image, video, file, audio | yes / yes / yes | 1.05M / 65,536 |
| `openai/gpt-6.2-sol` | $2.00 / $10.00 | text, image, file | yes / yes / yes | 1.05M / 128k |

Corrections to the earlier ticket:
- Removed unverified claims: "2000px side" image limit (not documented by OpenRouter; model pages show `max_tokens_per_image: null`), Claude 5.5 Sonnet row, latency figures, and the wrong Sol source link (pointed at `openai/gpt-4o`).
- Checked alternatives excluded because they lack structured outputs: `z-ai/glm-4.6v`, `qwen/qwen3.7-flash`, and `:free` endpoints.
- Reasoning tokens are billed as output and consume the completion budget. `usage.include` is deprecated and has no effect; `usage.cost` is returned automatically.

### 3. Integration (LangChain)
`ChatOpenAI` against OpenRouter, with completion cap, reasoning cap and price-filtered routing. Verify in a test that `extra_body` fields reach the OpenRouter request payload.

```python
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

class SantaLetter(BaseModel):
    toys: list[str] = Field(description="List of toys requested")
    address: str | None = Field(description="Sender's mailing address")
    child_name: str | None = Field(description="Child's name as extracted by the LLM; defaults to 'Santa's Fun' when the letter provides none")
    is_valid_letter: bool = Field(description="True if the entire letter is a letter to Santa, decided by the LLM from the whole letter")

model = ChatOpenAI(
    model="openai/gpt-6-luna",
    base_url="https://openrouter.ai/api/v1",
    api_key="sk-or-...",
    max_tokens=1500,
    extra_body={
        "reasoning": {"effort": "low"},
        "provider": {
            "require_parameters": True,
            "sort": "price",
            "max_price": {"prompt": 0.10, "completion": 0.50, "request": 0},
        },
    },
).with_structured_output(SantaLetter, method="json_schema", strict=True)
```

Strict mode is not uniform across providers; the OpenRouter structured-outputs guide warns exact schema compliance is not guaranteed on every endpoint, so keep Pydantic validation and escalate on failure. Response Healing is an opt-in plugin (`plugins: [{"id": "response-healing"}]`), non-streaming only, and cannot repair truncated JSON.

### 4. Per-letter price cap
OpenRouter has **no native per-request total-dollar cap** and no `max_cost` request field. The cap is composed from OpenRouter-enforced request limits plus an app-side per-letter ledger:

- **OpenRouter-enforced request bounds:** send `max_completion_tokens` (e.g. 1,500 — bounds completion + reasoning tokens), cap reasoning (`reasoning.effort: "low"`), `provider.max_price` `{prompt, completion, request: 0}` per tier (filters out endpoints above those per-token rates or with per-request fees; request refuses to run if none qualify), `provider.require_parameters: true`, `provider.sort: "price"`. Check endpoint records for per-image/audio fees before pinning zero; no per-image or per-request fee exists on the four endpoints listed above.
- **App-enforced bounds:** cap letter text length and resize/re-encode uploaded images to a fixed maximum dimension/byte budget before base64 encoding. Image token counting is provider-specific and undocumented, so calibrate `prompt_tokens_max` from staging `usage.prompt_tokens` with your exact resize pipeline and add headroom. Worst-case per call:

```
worst_case_usd =
    prompt_tokens_max * max(prompt_rate, cache_write_rate) / 1_000_000
  + max_completion_tokens_allowed * max(completion_rate, override_completion_rate) / 1_000_000
  + num_images * image_fee_usd_per_image
  + request_fee_usd
```

- **Per-letter ledger and escalation:** before each call check `spent + tier_worst_case <= cap_per_letter_usd`; after each call read `usage.cost` (always returned) or `GET /api/v1/generation?id=<id>` (`data.total_cost`) and add it. Escalate only if the next tier still fits; count retries against the budget. Example at `prompt_tokens_max = 20,000` and `max_completion_tokens = 1,500` (no image/request fees):

| Tier | Worst-case per call |
| :--- | :--- |
| `openai/gpt-6-luna` | $0.00275 (with cache-write rate: $0.00325) |
| `google/gemini-3.5-flash` | $0.04350 |
| `openai/gpt-6.2-sol` | $0.05500 |

Full ladder worst case $0.10125 per letter; Luna-only success $0.00275 per letter. The concrete `cap_per_letter_usd` value (e.g. Luna-only ~$0.004 vs. full ladder ~$0.11) is a policy decision owned by ticket 09; this ticket supplies the mechanism.
- **Aggregate safety net (not per-letter):** dedicated API key with `limit` / `limit_reset` set via `PATCH /api/v1/keys/{hash}` (verify via `GET /api/v1/key`), account credits, workspace/guardrail budgets. The account in-flight budget can return `402` (`in_flight_budget_exhausted`, honor `Retry-After`; `weight_exceeds_budget`, do not retry).
- **Hard guarantee limits:** `max_completion_tokens` and `max_price` are enforced by OpenRouter per request; the dollar bound is best-effort because it depends on the price snapshot, the calibrated image token bound and the resize pipeline. Recalibrate when the model, provider or resize settings change.

### 5. Failure handling
- **429 (documented, not personally observed — the previous research made no live API calls):** the citation was OpenRouter's per-model `llms.txt`, not a test result. Authoritative OpenRouter docs state there is no platform-level RPM cap for paid pay-as-you-go models; a 429 on a paid model usually comes from the upstream provider (and default routing can retry another provider). Free models have 20 RPM / 50–1,000 requests per day; new accounts have a temporary per-model RPM limit; key-management endpoints have their own limits.
- Retry with exponential backoff and jitter (e.g. `tenacity`), honoring `Retry-After` on 429/503 and on 402 `in_flight_budget_exhausted`. Do not retry 400/401/403 or 402 `weight_exceeds_budget`. For persistent 429 on a paid model, relax provider routing or escalate to another model rather than extending backoff indefinitely.
- **Schema/truncation failures:** validate parsed output; on validation failure or `finish_reason == "length"` (reasoning can consume the whole budget), escalate to the next tier if the per-letter budget allows. Do not simply raise `max_tokens` without recomputing worst-case cost.

### 6. Sources (accessed 2026-12-16)
- Live API: `GET https://openrouter.ai/api/v1/models`; per-model `/api/v1/models/<author>/<slug>/endpoints`; `https://openrouter.ai/openapi.json`; model pages `https://openrouter.ai/openai/gpt-6-luna`, `.../openai/gpt-6.2-sol`, `.../google/gemini-3.5-flash`.
- Docs: OpenRouter provider-selection, model-fallbacks, structured-outputs, image-understanding, reasoning-tokens, response-healing, spend-controls, limits, errors-and-debugging, usage-accounting, and API reference for Chat Completions, generations, keys and credits.
- Full notes and links: [research/03-openrouter-model-for-letter-extraction.md](../research/03-openrouter-model-for-letter-extraction.md).
