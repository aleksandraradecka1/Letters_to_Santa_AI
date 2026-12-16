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

---

# Revision 2026-12-16

Access date for every live source below: **2026-12-16**. This section supersedes the 2026-12-13 notes above wherever they conflict. The old text is kept for history; corrected claims are marked in the table at the start of this revision.

Snapshot used:
- `GET https://openrouter.ai/api/v1/models` returned HTTP 200 with 473 models (prices below are strings in USD per token; multiplied by `1,000,000` to show USD per 1M tokens).
- Per-model endpoint data (`/api/v1/models/<author>/<slug>/endpoints`) was fetched for the candidate models listed here.
- Docs and OpenAPI (`https://openrouter.ai/openapi.json`, OpenAPI 3.1.0, 145 paths) were fetched on the same date.

## 0. Corrections to the 2026-12-13 notes

| Old claim (2026-12-13) | Status on 2026-12-16 | Evidence |
| :--- | :--- | :--- |
| Primary `openai/gpt-6.2-sol` at $2.00 / $10.00 | **Price/model ID verified**, but it is no longer the best default for cost. A much cheaper model (`openai/gpt-6-luna`) also handles image input and strict-schema-style requests. | Live models JSON, `.../openai/gpt-6.2-sol/endpoints` |
| Fallback `google/gemini-3.5-flash` at $1.50 / $9.00 | **Verified** (plus `image` and `internal_reasoning` pricing entries; context 1,048,576; max output 65,536) | Live models JSON, `.../google/gemini-3.5-flash/endpoints` |
| Efficiency `openai/gpt-6-luna` is for "basic **text-only** validation" at $0.10 / $0.50 | **Corrected**: the live model record is `text+image+file->text`, supports `structured_outputs`, `response_format`, `tools`, `reasoning`, 1,050,000 context and 128,000 max completion tokens. It is a viable full extraction model, not a text-only helper. | Live models JSON, `.../openai/gpt-6-luna/endpoints`, model page JSON |
| "Native **Strict JSON Mode** ... eliminating the need for post-hoc parsing" | **Partially correct / overstated**: `structured_outputs` and `response_format` are listed for the OpenAI, Azure and Google Vertex endpoints of `gpt-6.2-sol`, and `require_parameters: true` restricts routing to endpoints that support all request parameters. However, OpenRouter's structured-outputs guide explicitly says strict enforcement varies by provider: "some guarantee schema-conforming output, while others translate your schema into their own structured-output format or treat it as a strong hint, so exact compliance is not guaranteed on every endpoint." Keep app-side parsing and validation. | https://openrouter.ai/docs/guides/features/structured-outputs.md |
| `sort: "latency"` in provider config | **Corrected for cost control**: latency sorting is a performance preference, not a price guard. Use `sort: "price"` and/or `max_price` for cost-bounded routing. | https://openrouter.ai/docs/guides/routing/provider-selection.md |
| "Images ... high-resolution processing (up to 2000px side)" | **Unverified**: not found in OpenRouter's image-understanding guide, model pages, or endpoint records checked. The image-input guide only documents base64 data URLs / URLs and notes the number of images per request varies per provider and model. Endpoint records sampled show `max_tokens_per_image: null`. Treat "2000px" as provider documentation to verify per model, not an OpenRouter guarantee. | https://openrouter.ai/docs/guides/overview/multimodal/image-understanding.md, model pages |
| "**Response Healing**: OpenRouter's built-in healing (enabled by default) fixes minor JSON syntax errors for non-streaming requests" | **Corrected**: Response Healing is an opt-in plugin (`"plugins": [{"id": "response-healing"}]`), non-streaming only, and activates when `response_format` / `text.format` is `json_schema` or `json_object`. It does **not** repair all malformed JSON and cannot repair output truncated by `max_output_tokens`. | https://openrouter.ai/docs/guides/features/plugins/response-healing.md |
| "**Length Truncation**: ... retry with an increased `max_tokens`" | **Valid but incomplete**: on reasoning models the whole `max_tokens` / `max_completion_tokens` budget can be consumed by reasoning, returning HTTP 200 with `finish_reason: "length"` and empty content; retrying at the same limit does not help. Cap reasoning (`reasoning.effort` or `reasoning.max_tokens`) and remember that raising `max_completion_tokens` raises worst-case cost. | https://openrouter.ai/docs/guides/best-practices/reasoning-tokens.md, https://openrouter.ai/docs/api_reference/errors-and-debugging.md |
| Old `ChatOpenAI` snippet has no completion-token cap and no `max_price` | **Revised snippet** in §3.3 adds `max_tokens`/`max_completion_tokens`, `reasoning` effort cap, and `provider.max_price` / `require_parameters` / `sort: "price"`. | Live OpenAPI `ChatRequest` schema |
| Prior 429 citation `https://openrouter.ai/openai/gpt-4o/llms.txt` | **Still resolves (HTTP 200, 4,838 bytes)** and contains the generic line `- 429 — rate limited; retry with backoff`. It is a per-model guide, not the authoritative rate-limit/retry policy. Cite the Limits and Errors docs instead (see §4). | Direct fetch 2026-12-16 |
| `usage: {include: true}` to obtain cost/usage | **Deprecated and has no effect**; usage (including `cost`) is returned automatically on both Chat Completions and Responses APIs. | https://openrouter.ai/docs/cookbook/administration/usage-accounting.md |

## 1. Live model facts (2026-12-16)

All prices below are from `GET https://openrouter.ai/api/v1/models` (USD per 1M tokens, standard/default tier, model-level). Per-provider endpoints can differ (see notes after the table).

| Model ID | Prompt / Completion ($/1M) | Cache read / write ($/1M) | Context / max output | Input → output | Structured outputs / response_format / tools | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `openai/gpt-6-luna` | $0.10 / $0.50 | $0.01 / $0.125 | 1,050,000 / 128,000 | text + image + file → text | yes / yes / yes | Reasoning-capable. Override at ≥272,000 prompt tokens: $0.20 / $0.75 (cache read $0.02 / write $0.25). Cheapest closed-model vision candidate here. |
| `openai/gpt-6.2-sol` | $2.00 / $10.00 | $0.10 / $2.50 | 1,050,000 / 128,000 | text + image + file → text | yes / yes / yes | Reasoning-capable. Override at ≥272,000 prompt tokens: $4.00 / $15.00 (cache read $0.20 / write $5.00). Premium escalation model. |
| `google/gemini-3.5-flash` | $1.50 / $9.00 | $0.15 / $0.0833 | 1,048,576 / 65,536 | text + image + video + file + audio → text | yes / yes / yes | Pricing also lists `image: $1.50/M`, `audio: $3.00/M`, `internal_reasoning: $9.00/M`, `web_search: $0.014`. Premium fallback / escalation. |
| `google/gemini-3.5-flash-lite` | $0.30 / $2.50 | $0.03 / $0.0833 | 1,048,576 / 65,536 | text + image + video + file + audio → text | yes / yes / yes | Mid-tier escalation candidate; pricing also lists image $0.30/M, audio/video tiers. |
| `google/gemini-3.1-flash-lite` | $0.25 / $1.50 | $0.025 / $0.0833 | 1,048,576 / 65,536 | text + image + video + file + audio → text | yes / yes / yes | Reasoning-capable; also has `image: $0.25/M`. |
| `google/gemini-2.5-flash-lite` | $0.10 / $0.40 | $0.01 / $0.0833 | 1,048,576 / 65,535 | text + image + video + file + audio → text | yes / yes / yes | Older generation; `image: $0.10/M`. |
| `openai/gpt-4o-mini` | $0.15 / $0.60 | $0.075 / n/a | 128,000 / 16,384 | text + image + file → text | yes / yes / yes | Small context/output vs modern models; no reasoning parameter. |
| `qwen/qwen4-35b-a3b` | $0.024 / $0.144 | $0.0012 / n/a | 1,048,576 / 65,536 | text + image + video → text | yes / yes / yes | Cheapest vision+structured-output candidate observed; open-weight, endpoint-specific `structured_outputs` support (checked endpoints include `darkbloom/int4` $0.024/$0.144, `chutes/fp4` $0.029/$0.175, `primeintellect/flex` $0.030/$0.180). |
| `z-ai/glm-5.3-flash` | $0.074 / $0.240 | $0.020 / n/a | 1,048,576 / 131,072 | text + image + video → text | yes / yes / yes | Provider endpoints vary (e.g., `fireworks/spot/flex` $0.0375/$0.125). |
| `tencent/hy4-flash` | $0.070 / $0.281 | $0.030 / n/a | 1,048,576 / 65,536 | text + image → text | yes / yes / yes | Shown for price comparison. |
| `thinkingmachines/inkling-2-mini` | $0.075 / $0.300 | $0.015 / n/a | 1,048,576 / 943,718 (top_provider) | text + image → text | yes / yes / yes | Endpoint-level max output varied (e.g., 65,536); check endpoint before using. |

Explicit exclusions found in the same snapshot:
- `z-ai/glm-4.6v` ($0.30/$0.90) and `qwen/qwen3.7-flash` ($0.030/$0.130) both list `structured_outputs: false` and `response_format: false` in model-level `supported_parameters`; avoid them for strict-schema extraction.
- Free vision variants exist (e.g., `google/gemma-4-26b-a4b-it:free`, `google/gemma-4-31b-it:free`, `openrouter/free`), but their endpoints lack `structured_outputs` and they are subject to free-model request caps (§4). They are not viable for production extraction.

### 1.1 Endpoint-level differences for the three original candidates

| Model | Endpoint tag(s) and price ($/1M prompt / completion) | Max output | Structured outputs + response_format on endpoint |
| :--- | :--- | :--- | :--- |
| `openai/gpt-6-luna` | `openai/flex` $0.05 / $0.25 (flex tier); `google-vertex/global`, `amazon-bedrock/global`, `azure`, `openai` $0.10 / $0.50; `openai/fast` $0.20 / $1.00 (priority tier) | 128,000 | yes on all checked endpoints |
| `openai/gpt-6.2-sol` | `google-vertex/global`, `openai`, `azure` — all $2.00 / $10.00 | 128,000 | yes on all checked endpoints |
| `google/gemini-3.5-flash` | `google-vertex/global/flex`, `google-ai-studio/flex` $0.75 / $4.50; `google-vertex/global`, `google-ai-studio` $1.50 / $9.00 | 65,536 | yes on all checked endpoints |

Notes:
- Provider-level `pricing` objects also carry cache read/write, and for Gemini an `image` price entry. The model-level `/models` price may not match every endpoint; `provider.max_price` filters endpoints (see §3).
- `overrides` in `/models` is a list of price changes above a prompt-token threshold (`min_prompt_tokens`). Some providers also use time-based overrides (`utc_start`/`utc_end`), e.g. `minimax/minimax-m3.1-flash`; do not assume a static price for those.
- Reasoning tokens are billed as output tokens; on most providers they count against `max_output_tokens` (Responses) or the shared `max_tokens` / `max_completion_tokens` budget (Chat Completions). On Chat Completions a reasoning-heavy response can end with `finish_reason: "length"` and empty content while reasoning tokens are still billed.

## 2. Recommended starting model and escalation chain

Recommendation as of 2026-12-16 (cost/quality ordering is a design choice to validate on real letters; it is not a benchmark claim):

1. **Start: `openai/gpt-6-luna`** (~$0.10 / $0.50 per 1M, standard endpoints). It is multimodal (image/file input), supports structured outputs, response_format and tools on every endpoint checked, and costs 20x less than `gpt-6.2-sol`. This replaces the 2026-12-13 "efficiency/text-only" framing.
2. **Escalate on app-side validation failure or low confidence: `google/gemini-3.5-flash`** ($1.50 / $9.00) or an intermediate `google/gemini-3.5-flash-lite` ($0.30 / $2.50) if quality is sufficient on your letters. Old primary `openai/gpt-6.2-sol` ($2.00 / $10.00) remains the premium escalation when schema/field accuracy still fails.
3. **Experimental ultra-low-cost first tier (optional): `qwen/qwen4-35b-a3b`** ($0.024 / $0.144) — test on your own letters and pin endpoints with `provider.order` / `only` + `require_parameters: true` because open-weight endpoints differ in structured-output support.

Important: OpenRouter `models` fallback arrays trigger on API/transport errors (rate limits, downtime, moderation, context-length errors), not on your application's Pydantic/semantic validation failure. Also, fallback requests are billed at the price of the model actually used, so an automatic `models` chain that includes a premium model raises the worst-case per-letter cost unless you account for that model's price. Prefer an app-orchestrated ladder: call tier 1 with a per-call cap; only if it fails validation and the per-letter budget remains, call tier 2 with its own cap.

## 3. Hard per-letter price cap mechanics

### 3.1 What OpenRouter does and does not provide

| Mechanism | What it does | What it does not do |
| :--- | :--- | :--- |
| `provider.max_price` | Filters eligible endpoints by unit price: object with `prompt` (max USD per 1M prompt tokens), `completion` (max USD per 1M completion tokens), `request` (max USD per request), `image` (max USD per image), `audio`. OpenRouter "prevents your request from running when no endpoint is within your price limits." | Does not cap token counts or total request dollars directly; it caps rates/fees. Must be combined with a bounded `max_tokens`/`max_completion_tokens` and bounded input. |
| `provider.require_parameters: true` | Restricts routing to providers that support all parameters in the request (e.g., `response_format` / structured outputs). | Does not guarantee every endpoint enforces JSON schema natively; the structured-outputs guide warns enforcement varies. |
| `provider.sort: "price"`, `order`, `only`, `ignore`, `allow_fallbacks` | Controls provider selection within the model; `allow_fallbacks: false` uses only the top-ranked provider and returns upstream error if unavailable. | Not a price cap by itself; latency/throughput sorting can pick pricier endpoints. |
| `max_tokens` / `max_completion_tokens` (Chat Completions) or `max_output_tokens` (Responses) | Hard upper bound on completion tokens for the request, shared with reasoning tokens on most providers. OpenAPI marks `max_tokens` deprecated in favor of `max_completion_tokens`; some providers enforce a minimum of 16. Also used to size OpenRouter's in-flight spending-budget estimate. | Does not bound prompt tokens or image tokens. |
| `reasoning: {effort, max_tokens, enabled}` | Caps reasoning spend/strength; reasoning is billed as output tokens. | Provider support/semantics vary; `reasoning.exclude` only hides reasoning text (still billed) and is Chat Completions-only. |
| `models: [...]` fallback array | OpenRouter-side failover on API errors; response `model` field shows the model used; billed at actual model's price. | Does not validate your JSON schema result; mixing tiers raises worst-case cost. |
| `usage.cost` in response and `GET /api/v1/generation?id=...` | Per-request actual cost in USD. `usage.cost` is returned automatically (the old `usage.include` flag is deprecated/no effect). The Generation endpoint returns `data.total_cost`, `usage`, token counts, provider, `upstream_inference_cost` (BYOK only) and fallback attempt data. | Post-hoc accounting; cannot prevent an individual request from spending above a limit. |
| API key `limit` / `limit_reset` (`PATCH /api/v1/keys/{hash}`, `GET /api/v1/key`) | Per-key aggregate USD spend limit (e.g., daily/weekly/monthly or unset) and `limit_remaining`; `GET /api/v1/key` also returns `usage_daily/weekly/monthly`. | Aggregate over the key, not a per-request cap. |
| Workspace budgets and guardrail budget policies | Aggregate USD caps for a workspace or per-member/per-key guardrail; requests are blocked when a budget is reached. | Aggregate spend controls, not per-request caps. |
| In-flight spending budget | For chat/completion requests on eligible prepaid/new accounts, OpenRouter holds an estimate covering input tokens plus completion tokens allowed by `max_tokens` up to a fixed per-request cap (that cap is used when `max_tokens` is unset). Exceeding it returns `402` with `metadata.reason: "in_flight_budget_exhausted"` and `Retry-After`; a single request larger than the whole budget returns `402` with `reason: "weight_exceeds_budget"`. | Account-level protection with unpublished dynamic thresholds; not a per-letter dollar cap you choose. |
| Zero Completion Insurance | For responses with zero completion tokens and blank/null finish reason, or error finish reason, OpenRouter does not charge model prompt/completion/reasoning tokens. | Does not cover auxiliary fees (e.g., web search) or partial/usable outputs. |

**Answer on native per-request dollar cap:** No documented OpenRouter request parameter sets a maximum total dollar cost per request and rejects the call if exceeded. The OpenAPI `ChatRequest` schema exposes `max_tokens`/`max_completion_tokens` and `provider.max_price` (rates per 1M tokens, per request, per image), but no `max_cost` / total-budget request field. The only dollar-denominated guards are aggregate (key limit, workspace/guardrail budgets) or the account in-flight budget. A hard per-letter cap therefore must be composed by the application.

### 3.2 Worst-case cost formula

For a single call routed to an endpoint within `provider.max_price`:

```
worst_case_usd =
    prompt_tokens_max * max(prompt_rate, cache_write_rate) / 1_000_000
  + max_completion_tokens_allowed * max(completion_rate, override_completion_rate) / 1_000_000
  + num_images * image_fee_usd_per_image
  + request_fee_usd
```

Where:
- `prompt_tokens_max` is your app-enforced upper bound on prompt tokens (system prompt + letter text + image tokens), not the model's 1M context window.
- Rates come from the live `/models` and `/models/.../endpoints` records: `rate_per_M = float(pricing["prompt"]) * 1_000_000`. Use the worst applicable override tier if `prompt_tokens_max` can reach its `min_prompt_tokens`.
- Include `cache_write_rate` in the prompt bound because it can exceed the base prompt rate (e.g., `gpt-6-luna` cache write $0.125/M vs prompt $0.10/M; `gpt-6.2-sol` $2.50/M vs $2.00/M).
- `max_completion_tokens_allowed` is the `max_tokens` / `max_completion_tokens` value you send (reasoning + visible output share it); the model's max-output field is only the provider ceiling.
- `image_fee_usd_per_image` and `request_fee_usd` are zero for the three original candidates' endpoints (their endpoint records show no per-image or per-request fee); check endpoint pricing for other models (e.g., Gemini lists an `image` price field).

Image token counting caveat: OpenRouter's image-input guide documents sending images as URLs or base64 data URLs and `detail: "auto"`, but does not publish a token-counting or pixel-limit formula; sampled model-page endpoint records show `max_tokens_per_image: null`. So `prompt_tokens_max` for images is provider-specific and must be calibrated empirically per model/provider (measure `usage.prompt_tokens` in staging with your exact resize pipeline and add headroom) or bounded conservatively. Text tokens can be bounded by an app-side tokenizer/character cap.

Model-level absolute ceiling (if you only bound by the model limits): for `gpt-6-luna`, context 1,050,000 tokens with the ≥272k override rates gives roughly `1,050,000 * $0.20/M + 128,000 * $0.75/M = $0.21 + $0.096 ≈ $0.306` per call (ignoring cache/tools). That provider ceiling is too high for a tight per-letter cap; enforce a much smaller app-side input cap.

Concrete ladder example (illustrative caps: `prompt_tokens_max = 20,000`, `max_completion_tokens = 1,500`; no image/request fees):

| Tier model | Worst-case input | Worst-case output | Worst-case per letter |
| :--- | :--- | :--- | :--- |
| `openai/gpt-6-luna` ($0.10 / $0.50) | $0.00200 | $0.00075 | **$0.00275** (with cache-write rate: $0.00250 + $0.00075 = $0.00325) |
| `qwen/qwen4-35b-a3b` ($0.024 / $0.144) | $0.00048 | $0.000216 | **$0.000696** |
| `google/gemini-3.5-flash-lite` ($0.30 / $2.50) | $0.00600 | $0.00375 | **$0.00975** |
| `google/gemini-3.5-flash` ($1.50 / $9.00) | $0.03000 | $0.01350 | **$0.04350** |
| `openai/gpt-6.2-sol` ($2.00 / $10.00) | $0.04000 | $0.01500 | **$0.05500** |

Worst-case per letter if every letter escalates through luna → gemini-3.5-flash → gpt-6.2-sol: `$0.00275 + $0.0435 + $0.055 = $0.10125` (about $101.25 per 1,000 letters at the absolute worst, versus about $2.75 per 1,000 letters if luna succeeds every time).

### 3.3 Recommended per-letter cap design

1. **Price guard config (per model tier).** Snapshot rates from `/api/v1/models` + endpoints during CI/deploy; compute `max_price` from the accepted rates and send:
   - `provider.require_parameters: true`
   - `provider.sort: "price"`
   - `provider.max_price`: `prompt` and `completion` set to the tier's rates (e.g., `{"prompt": 0.10, "completion": 0.50, "request": 0}` for `gpt-6-luna`), plus `image`/`audio` if any endpoint in scope charges them. Setting `request: 0` excludes endpoints with per-request fees; check the model's endpoint records before pinning zero on fields that are actually priced. (OpenAPI types `max_price` values as strings; the provider-routing guide shows numeric values like `{"prompt": 1, "completion": 2}`.)
   - Optionally `provider.order` / `provider.only` and `provider.allow_fallbacks` to pin the provider set; if `allow_fallbacks: true`, every eligible provider must still fall under `max_price` for the bound to hold.
   - Prefer not to put a pricier tier in OpenRouter `models` fallback for the same call; do escalation as a separate request with its own `max_price` and `max_tokens`.
2. **Per-call token caps.** Send `max_completion_tokens` (or `max_tokens`) explicitly: e.g. 1,500 tokens for a letter extraction; this bounds completion + reasoning spend and also bounds OpenRouter's in-flight estimate. Cap reasoning cost with `reasoning: {"effort": "low"}` (or `reasoning.max_tokens`) to avoid reasoning consuming the whole completion budget and returning empty content. Use `finish_reason` + `usage.completion_tokens_details.reasoning_tokens` to detect truncation/budget exhaustion.
3. **Bounded input.** Cap letter text length; resize/re-encode uploaded letter images client-side to a fixed maximum dimension/byte budget before base64-encoding; reject letters above the configured input bound. Measure `usage.prompt_tokens` in staging for the exact image pipeline and set `prompt_tokens_max` with headroom. Note: because image token counting is provider-specific, this bound is only as hard as your calibration and the provider's stable tokenizer; keep a safety margin and re-calibrate when changing models/providers.
4. **Schema request.** Use Chat Completions `response_format: {"type": "json_schema", "json_schema": {"name": "SantaLetter", "strict": true, "schema": {...}}}` (or Responses `text.format` equivalent), `require_parameters: true` so unsupported providers are excluded, and still parse/validate with Pydantic. Optionally add `"plugins": [{"id": "response-healing"}]` for non-streaming repair of minor JSON syntax issues; it cannot fix truncated output.
5. **Per-letter budget ledger and escalation.**
   - Before each call, check that the tier's worst-case cost fits the remaining per-letter budget `cap_per_letter_usd` (e.g., set the cap in app config; a cap around $0.06–$0.11 allows all ladder tiers under the example caps, while a cap around $0.004 allows luna primary only).
   - After each call, read `usage.cost` from the response (always returned; `usage.include` is deprecated/no effect) or reconcile via `GET https://openrouter.ai/api/v1/generation?id=<generation_id>` (`data.total_cost`, token counts, provider); add to the per-letter and aggregate ledgers.
   - On validation failure, only escalate if `spent_so_far + next_tier_worst_case <= cap_per_letter_usd`; otherwise return the best valid result or a failure state.
   - Retries/reasoning-length retries also consume budget; count each attempt, and avoid raising `max_completion_tokens` beyond the cap without recomputing worst-case cost.
6. **Aggregate safety net (not per-letter).**
   - Give the app its own API key with `limit` + `limit_reset` via `PATCH /api/v1/keys/{hash}` (e.g., `{"limit": 25, "limit_reset": "monthly"}`); verify with `GET /api/v1/key` (`limit`, `limit_remaining`, `limit_reset`, `usage_daily/weekly/monthly`) and account balance via `GET /api/v1/credits`.
   - For team/org caps, use workspace budgets and guardrail budget policies (aggregate checks; request is blocked when a budget is hit).
   - Handle `402` from the in-flight budget: if `metadata.reason == "in_flight_budget_exhausted"` (`limit_source: "openrouter_in_flight_budget"`), wait for `Retry-After` and retry; if `reason == "weight_exceeds_budget"` (`limit_source: "openrouter_credits"`), do not retry—lower `max_tokens`/prompt size or add credits.

Example Chat Completions request body (Chat Completions endpoint, tier 1 `gpt-6-luna`):

```json
{
  "model": "openai/gpt-6-luna",
  "messages": [
    {
      "role": "user",
      "content": [
        { "type": "text", "text": "<instruction + SantaLetter JSON schema guidance>" },
        { "type": "image_url", "image_url": { "url": "data:image/jpeg;base64,<resized-letter-b64>", "detail": "auto" } }
      ]
    }
  ],
  "max_completion_tokens": 1500,
  "reasoning": { "effort": "low" },
  "response_format": {
    "type": "json_schema",
    "json_schema": {
      "name": "SantaLetter",
      "strict": true,
      "schema": {
        "type": "object",
        "properties": {
          "toys": { "type": "array", "items": { "type": "string" } },
          "address": { "type": ["string", "null"] },
          "is_valid_letter": { "type": "boolean" }
        },
        "required": ["toys", "address", "is_valid_letter"],
        "additionalProperties": false
      }
    }
  },
  "provider": {
    "require_parameters": true,
    "sort": "price",
    "max_price": { "prompt": 0.10, "completion": 0.50, "request": 0 }
  },
  "plugins": [{ "id": "response-healing" }]
}
```

(For Responses API use `text.format` with the same schema shape; for other tiers update `model`, `max_price`, and recalculate the worst-case cost from §3.2. If you do not want the opt-in healing plugin, omit `plugins`.)

Revised LangChain snippet (corresponding to the corrected claims above):

```python
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field


class SantaLetter(BaseModel):
    toys: list[str] = Field(description="List of toys requested")
    address: str | None = Field(description="Sender's mailing address")
    is_valid_letter: bool = Field(description="True if this is a real letter to Santa")


model = ChatOpenAI(
    model="openai/gpt-6-luna",
    base_url="https://openrouter.ai/api/v1",
    api_key="sk-or-...",
    max_tokens=1500,  # completion + reasoning budget; also use max_completion_tokens where the client exposes it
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

Practical note: `with_structured_output` requests JSON schema `response_format`, but per OpenRouter's guide, strict native enforcement still varies by endpoint; validate the parsed object (and handle `None`/validation errors by escalating within the per-letter budget). Also verify the `provider` fields actually reach OpenRouter as `extra_body` in your installed LangChain version (inspect the outgoing request in a test).

### 3.4 Hard guarantee vs best effort

| Level | What it gives | Conditions / limits |
| :--- | :--- | :--- |
| **Contracted by request parameters** | Completion tokens (including reasoning) are capped by `max_completion_tokens`/`max_tokens`; only endpoints at or under `max_price` can serve the request, and if none qualify the request does not run; `require_parameters: true` excludes endpoints missing request parameters; aggregate key/workspace/guardrail budgets stop spend at configured limits. | Relies on OpenRouter honoring these fields and on prices matching the snapshot used to set `max_price`; price changes or unmodeled per-image/audio/request fees can break the dollar number. `max_price` is checked per endpoint rate, not on total request cost. |
| **Best effort / app-side** | A specific per-letter dollar bound requires app-side `prompt_tokens_max` (including image tokens), `max_completion_tokens`, and the §3.2 formula; image token counting is provider-specific and not documented by OpenRouter, so the input bound depends on your resize pipeline + staging calibration and margin. | Provider tokenizers/endpoints can change; retries and escalated calls must be counted; output schema validation remains required because strict enforcement varies by provider; `models` fallback to a pricier model changes the worst case; Response Healing cannot fix truncation. |
| **Not a per-letter cap** | API key `limit`/`limit_reset`, workspace budgets, guardrail budgets, in-flight spending budget, zero-completion insurance. | Aggregate or account-level protections; in-flight thresholds are dynamic/unpublished; zero-completion insurance only protects zero-token/error responses (not auxiliary fees such as web search). |

## 4. Rate limits, 429 handling, and retries (2026-12-16)

Authoritative sources:
- https://openrouter.ai/docs/api_reference/limits.md
- https://openrouter.ai/docs/api_reference/errors-and-debugging.md
- https://openrouter.ai/docs/guides/features/zero-completion-insurance.md (for 402/refund behavior; not rate limits)

### 4.1 Rate-limit facts

- **Paid pay-as-you-go inference on paid models:** the Limits doc documents **no platform-level requests-per-minute cap**; it tells users on free variants to "switch to the paid variant of the model, which has no platform-level request cap." A `429` on a paid model typically comes from the upstream provider's rate limit (`error.metadata.provider_code` when available); OpenRouter's default routing can retry another provider for the same model, and adding fallback models / relaxing provider routing preferences gives more eligible providers.
- **Free models (`:free`):** `20 requests/min` always; `50 requests/day` if less than 10 credits have been purchased; `1,000 requests/day` if 10+ credits were purchased. Free-model and key-management 429 errors carry `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset` headers; successful paid responses do not include `X-RateLimit-*` headers.
- **Key-management endpoints:** `10,000 requests/day`; reads of keys/usage/credits do not count toward this limit; 429 includes `X-RateLimit-Reset` (milliseconds since Unix epoch).
- **Per-IP burst limits:** apply to key writes (`POST /api/v1/keys`, `PATCH /api/v1/keys/{hash}`, `DELETE /api/v1/keys/{hash}`), key reads (`GET /api/v1/keys`, `GET /api/v1/keys/{hash}`), and current key/credits (`GET /api/v1/key`, `GET /api/v1/credits`); each endpoint counts separately (PATCH and DELETE share a counter per the doc).
- **New accounts:** a per-model RPM limit applies to accounts that have not added credits yet and to older accounts adding credits for the first time; it lifts automatically. Enterprise/Pro/invoiced accounts do not have it. Exceeded requests return `429` with a message starting `Rate limit reached: new accounts are limited to...`; retry with exponential backoff.
- **Cloudflare DDoS protection** may block requests that dramatically exceed reasonable usage.
- **402 vs 429:** insufficient credits / budget limit → `402`; rate limit → `429`. `429` can originate from OpenRouter (free-model/key-management/per-IP/new-account/DDoS) or the upstream provider. Mid-stream rate limits arrive as an SSE event with `finish_reason: "error"` (HTTP 200 already sent); for non-streaming, errors are JSON `{ "error": { "code": 429, "message": "Rate limit exceeded", "metadata": { "error_type": "rate_limit_exceeded", "provider_code": "..." } } }`.

### 4.2 Retry guidance

- Honor the HTTP `Retry-After` header (seconds) on `429`, `503`, and on `402` when `error.metadata.limit_source == "openrouter_in_flight_budget"`. Do not retry a `402` that lacks the header (e.g., `weight_exceeds_budget` — lower `max_tokens`/prompt or add credits).
- Use exponential backoff with jitter (e.g., `tenacity`), respecting `Retry-After` when present; cap attempts and total delay. The OpenAI/Anthropic/Vercel/OpenRouter SDKs already respect `Retry-After` on the statuses they retry automatically (not on `402`; handle in-flight budget 402 explicitly).
- Check for errors even on HTTP 200 when streaming (top-level `error` field / `finish_reason: "error"`); non-500 errors surface upstream `error.metadata.provider_code`; 500 messages are masked.
- Distinguish retryable (429, 5xx, timeouts, in-flight-budget 402 after `Retry-After`) from non-retryable (400 validation, 401 auth, 403, `weight_exceeds_budget` 402). For persistent 429 on a paid model, add provider fallback/relax routing or use a different model rather than only extending backoff.
- Prior citation validity: `https://openrouter.ai/openai/gpt-4o/llms.txt` returned HTTP 200 on 2026-12-16 and includes `- 429 — rate limited; retry with backoff`; it is a per-model guide and not a substitute for the Limits and Errors docs above.

## 5. Sources (all accessed 2026-12-16)

Live API / model pages:
- https://openrouter.ai/api/v1/models (HTTP 200, 473 models; snapshot used for all prices/modalities/capabilities)
- https://openrouter.ai/api/v1/models/openai/gpt-6-luna/endpoints
- https://openrouter.ai/api/v1/models/openai/gpt-6.2-sol/endpoints
- https://openrouter.ai/api/v1/models/google/gemini-3.5-flash/endpoints
- https://openrouter.ai/openai/gpt-6-luna (model page; `max_prompt_tokens`, `max_tokens_per_image: null`, `supported_parameters`)
- https://openrouter.ai/openai/gpt-6.2-sol
- https://openrouter.ai/google/gemini-3.5-flash
- https://openrouter.ai/openapi.json (OpenAPI 3.1.0 spec: `ChatRequest`/`provider.max_price`/`max_tokens` schema)

OpenRouter docs:
- https://openrouter.ai/docs/guides/routing/provider-selection.md (`provider` fields, `max_price`, `require_parameters`, `sort`, `only`/`ignore`, `allow_fallbacks`)
- https://openrouter.ai/docs/guides/routing/model-fallbacks.md (`models` fallback semantics, billing at actual model price)
- https://openrouter.ai/docs/guides/features/structured-outputs.md (strict mode caveat, `require_parameters` guidance)
- https://openrouter.ai/docs/guides/overview/multimodal/image-understanding.md (base64 data URLs, `detail: "auto"`, no token formula)
- https://openrouter.ai/docs/guides/best-practices/reasoning-tokens.md (reasoning tokens billed as output, shared `max_tokens`/`max_output_tokens` budget)
- https://openrouter.ai/docs/guides/features/plugins/response-healing.md (opt-in plugin, non-streaming, limitations)
- https://openrouter.ai/docs/guides/features/zero-completion-insurance.md
- https://openrouter.ai/docs/guides/best-practices/spend-controls.md
- https://openrouter.ai/docs/guides/features/workspaces/workspace-budgets.md
- https://openrouter.ai/docs/guides/features/service-tiers.md
- https://openrouter.ai/docs/api_reference/limits.md (credit/key/in-flight/workspace/guardrail budgets, rate limits, 429 handling)
- https://openrouter.ai/docs/api_reference/errors-and-debugging.md (error shapes, `Retry-After`, mid-stream errors, typed error codes, reasoning truncation)
- https://openrouter.ai/docs/cookbook/administration/usage-accounting.md (`usage.include` deprecated/no effect; `usage.cost` always returned)
- https://openrouter.ai/docs/api/api-reference/chat/create-a-chat-completion.md (Chat Completions request/response schema)
- https://openrouter.ai/docs/api/api-reference/generations/get-request-&-usage-metadata-for-a-generation.md (`GET /api/v1/generation?id=...` response fields including `total_cost`)
- https://openrouter.ai/docs/api/api-reference/api-keys/get-current-api-key.md (`GET /api/v1/key` fields)
- https://openrouter.ai/docs/api/api-reference/api-keys/update-an-api-key.md (`PATCH /api/v1/keys/{hash}` `limit`/`limit_reset`)
- https://openrouter.ai/docs/api/api-reference/api-keys/create-a-new-api-key.md
- https://openrouter.ai/docs/api/api-reference/credits/get-remaining-credits.md

Prior citation checked:
- https://openrouter.ai/openai/gpt-4o/llms.txt (HTTP 200 on 2026-12-16, 4,838 bytes; generic 429 line present, not authoritative policy)