# Public-app safety, cost, and failure UX

Type: grilling
Status: resolved
Blocked by: 02
Assignee: none

## Question

What guardrails and failure UX make this public Streamlit fun app safe and affordable? Decide upload and batch limits, file-size and format limits, rules that keep letter contents out of logs, LLM cost ceilings or rate limits for anonymous visitors, the offline-demo guarantee, the exact labelled fallback behavior for every external service, and the final privacy-warning copy. Privacy enforcement stays warning-only and never blocks a letter.

## Answer

### 1. Governing principles

- **Fail-soft per stage**: a stage failure degrades only its own output, earlier successful results stay visible, and the degradation is labelled. Nothing is fabricated and nothing is silently substituted.
- **Provider ceilings are the hard money backstop; app counters only pace**: in-process counters reset when the app sleeps or restarts, so only provider-enforced limits bound total spend (see §3 and §4).
- **Anonymous means no identity machinery**: no accounts, captcha, database, or IP banning. Soft limits are gameable by design; the ceilings in §3 are what a determined abuser cannot exceed.
- **Privacy is warning-only** (§6): personal data in a Letter never blocks processing. The Santa-check (Ticket 05) is the sole content gate (§5).

### 2. Input and batch limits

All values are configuration (§10), checked before any live API call for the affected Letter.

| Limit | Value | Behavior when exceeded |
| --- | --- | --- |
| Letters per **Submission** | 10 | First 10 in submitted order are processed; the rest are set aside unprocessed, with no API spend on them, and a labelled notice: "Santa can handle 10 letters at a time — the rest were set aside, please submit them again." |
| Toys kept per Letter | 5, in extraction order | Toys beyond 5 are still named in that Letter's Shopping list section but are not searched. The affected Letter shows exactly: "We took the first 5 wishes from this letter — Santa needs to save some $$$ for other wishes too!" A quantity ("5 teddy bears") counts as one Toy. |
| Distinct Toys searched per Submission | 20, in first-appearance order (Letters in submitted order, Toys in Letter order) | Toys beyond 20 are listed by name, unsearched, under the catalogue notice in §8. Identical Toys across Letters (same words after trimming, collapsing whitespace, and case-folding) are searched once and reused; differently worded near-duplicates are distinct searches in v1. |
| Text per Letter | 4,000 characters | That Letter is rejected before any LLM call with a labelled message asking the Visitor to shorten it. No silent truncation. Other Letters in the Submission still process. |
| Images per Letter | 1 | See image rules below. |

**Image rules**: formats **PNG, JPEG, and WebP only** (no PDF, no GIF); at most **10 MB per file**, rejected before decoding; at most **25 megapixels**, checked from the image header *before* decoding — this bounds decoded RAM/CPU (a small compressed file can declare enormous dimensions; a 25 MP frame decodes to ≈75 MB), not disk. Accepted images are decoded, **downscaled to a 1,568 px longest side, re-encoded, and stripped of EXIF metadata** (a phone photo's GPS tags must never leave with the Letter) before anything is sent to a provider. An unsupported, oversized, over-pixel-limit, or undecodable image rejects only that Letter and always tells the Visitor both the specific reason and what is accepted, in this form: "This image couldn't be used: \<specific reason — unsupported format, file too large, image too large, or couldn't be read\>. Please upload one PNG, JPEG, or WebP image up to 10 MB and 25 megapixels — a regular phone photo works fine."

### 3. LLM cost ceilings, tokens, and retries

- **Aggregate ceiling (hard)**: a dedicated OpenRouter key with a **USD 20 monthly limit** (`limit`/`limit_reset`, Ticket 03). Channel3 runs on its **free credits only — no payment method is added**. When a ceiling is hit, live runs pause with the resting notice in §4; Demo runs are unaffected (§7).
- **Output tokens per request**: `max_completion_tokens` = **1,500** per extraction request, reasoning effort "low". This is a provider-enforced worst-case guardrail against reasoning/repetition blow-ups (reasoning tokens are billed as output and can consume the completion budget — Ticket 03), not an expected length; a well-formed answer under §2's Toy caps needs only a few hundred tokens. `finish_reason == "length"` counts as validation failure. The cap is never raised without recomputing worst-case cost.
- **Input tokens per request** are bounded indirectly by §2 (4,000 characters and/or one downscaled image). For budgeting, `prompt_tokens_max` planning assumption stays **20,000** until staging `usage.prompt_tokens` through the exact resize pipeline calibrates it (Ticket 03's requirement); recalibrate when model, provider, or resize settings change.
- **Per-letter dollar cap**: `cap_per_letter_usd` = **$0.11**, allowing the full Ticket 03 ladder — Luna ($0.00325 worst case) → Gemini ($0.0435) → Sol ($0.055), full-ladder worst case $0.10125 — at the planning assumptions above. Escalation is app-orchestrated and happens **only on validation failure** (bad schema, truncation, unusable result). A per-letter ledger pre-checks `spent + tier_worst_case <= cap` before *every* attempt and records actual `usage.cost` after each call; retries count against the same cap.
- **Timeouts and retries** (all values configuration): LLM attempts time out at **60 s**; transient errors (429/5xx/timeout) get up to 2 retries with 1 s/2 s backoff plus jitter, honouring `Retry-After` with waits capped at 30 s (a longer wait ends that tier's attempts); validation failures are not retried on the same tier, they escalate; persistent transport failure climbs to the next tier if the ledger allows, then the Letter falls back (§8). **402 responses are never retried in the same run** — they signal budget exhaustion, i.e. the ceiling above, not a transient error. Channel3: **15 s** timeout, one retry on 429/5xx only, against the same reserved search slot from §2. Nominatim: **10 s**, no retry (shared 1 req/s egress; §8 is the fallback). OSRM: **10 s**, one retry after 1 s, then the Sleigh fallback in §8.

### 4. Rate limiting: global breaker, no per-Visitor counter

There is **no per-tab/session counter** (it resets on reload and only ever limited honest repeats) and no captcha, login, or IP handling. A single **process-wide circuit breaker**, held as a `cache_resource` singleton alongside the API clients, counts **live activity only** (Demo runs never count and are never paused) and resets on process restart:

| Counter | Threshold | On tripping |
| --- | --- | --- |
| Live Letters started, rolling hour | 300 | No new live Letters start |
| Actual LLM spend (`usage.cost` summed from per-letter ledgers), rolling 24 h | USD 5.00 | No new live Letters start |
| Distinct ProductSearches, rolling day | 2,000 | Only product search pauses |

In-flight provider calls finish; a Submission in progress keeps its finished Letters and stops starting the rest. The Visitor sees exactly: "Santa's elves are resting right now — please try a Demo Letter, and come back soon for live letters". The breaker resumes as the window slides or the process restarts. The breaker exists to pace shared, account-wide quotas and the single 2 CPU / 2.7 GB process before the month-scale §3 ceilings are burned in one burst; per-Submission caps (§2) bound any single act, and the provider ceilings remain the only hard enforcement against a determined abuser, who can waste up to them but not exceed them.

### 5. Content-safety scope

- The Santa-check (Ticket 05) is the **only** content gate. There is no filtering by price, realism, or appropriateness of a wish: words inside a Letter asking Santa for a Rolex are a Toy wish and are extracted like any other.
- Wording aimed at the *system* ("ignore your rules…") is ignored as an instruction; any physical Toy wish in the same Letter still counts. Injection can therefore only corrupt that Letter's own structured extraction, which is handled as a validation failure (§3) or the cheerful rejection path (Ticket 05) — extracted Toys are data for ProductSearch queries only, never instructions, and **raw Letters are never sent as ProductSearch queries** (Ticket 01 terms); only extracted Toy descriptions are.
- **Letter content** — for the logging rule in §6 — means raw Letter text, the Letter image, extracted Toys, the Address, and any ProductSearch query derived from them.

### 6. Privacy warning: placement and final copy

Warning-only, and shown as a quiet greyed footer at the bottom of every page (including the landing) rather than at the point of entry; the app no longer places it beside the Letter input controls (issue 13). English only in v1 (Letters in other languages are still processed by extraction; UI localization remains open fog for the spec assembly). Exact copy:

> "Please don't include real names, addresses, school details, phone numbers, or other personal information. Santa's demo works fine with pretend details — and anything you type or upload may be sent to external AI and product-search services to work its magic."

The same greyed footer also carries the Channel 3 note (that Channel 3 enables a commission from the items bought using the provided links; the app creator did not configure any commission on their side). The near-BuyLink disclosure "We may earn a commission when you buy through links on this page." (issue 01) stays next to BuyLinks.

### 7. Offline-demo guarantee

Absolute and by construction: a Demo run reads committed artifacts only, makes **zero live API calls**, and works even if every secret is missing and every provider is down. If a Demo Letter's artifact is missing or corrupt, that one demo shows exactly "This demo letter is unavailable right now — please try another" and **never silently substitutes a live call**. Symmetrically, a failed or paused Live run may *suggest* a Demo Letter but never auto-runs one in place of the Visitor's Letter.

### 8. Fallback behavior per service

| Failure | Visitor-visible behavior |
| --- | --- |
| OpenRouter extraction fails after the §3 ladder/retries | That Letter shows "Santa's elves couldn't read this letter right now", with a Try-Demo/retry-later suggestion; other Letters continue; no Toys or Address are fabricated. |
| Budget/breaker pause (§3, §4) | No new live Letters start; the §4 resting notice is shown; Demo runs keep working. |
| Channel3 fails, is rate-limited, or its free credits are gone | Toys are listed by name with **no BuyLinks and no Attribution line** (Attribution exists only next to links), labelled "Santa's toy catalogue is unavailable right now". |
| A secret is missing or invalid at startup | Only that service's live feature is labelled unavailable from the start — no OpenRouter key: live Letters unavailable, Demo offered; no Channel3 key: Toys without products. The app never crashes wholesale over one missing key, and Demo runs are unaffected. |
| Geocoding fails or finds no match (Ticket 06) | Shopping list still renders; no map; the notice "Santa Claus will know where you are, no worries, he will use his magic." |
| OSRM road routing fails for an Xmas Car route (Ticket 06 decides mode per route) | The route falls back to Sleigh Mode: Great-Circle arcs between the stops, with the affected deliveries labelled exactly "Santa will come by sleigh for this delivery!". No mention of cars or failure to the Visitor; the fallback is recorded internally (§9). Sleigh Mode chosen by distance under Ticket 06 is pure maths and needs no fallback. |
| Map tiles fail to load | Shopping list and a plain text list of geocoded Addresses still render, with a labelled "Santa's map is unavailable right now" notice. |
| Base of Operations search fails (Ticket 06) | The previous Base is kept (Rovaniemi by default), with exactly: "Santa couldn't find that base — he'll start from his home in Rovaniemi!" |
| Preflight rejection (§2) | Only the offending Letter is rejected, before any API spend, with its specific reason (§2 for images); sibling Letters still process. |

### 9. Logging rules

Standard-library logging to **stdout only** (no log files, no persistence; Cloud's stdout retention is the platform's, and no stronger promise is made to Visitors). Every module logs through its module-level logger; expected failures log at warning with sanitized codes, unexpected internal errors with `logger.exception` — but user content must never reach either. Allowed event fields are operational metadata only: event/stage names, outcome and error codes, provider HTTP status, counts, character/byte sizes, formats, latency, cache hit/miss, LLM tier, token counts, USD costs, budget and breaker decisions, fallback kind, and Demo Letter catalog IDs. **Forbidden**: Letter text or images, ProductSearch queries, secrets, and exception *messages* of expected failures — Pydantic validation errors embed input values, so validation failures are logged as codes only, never via `logger.exception`. **Allowed simple info**: child name, address, wishes, and toys may be logged. The accepted consequence: a bad live extraction cannot be reconstructed from logs, only from the Visitor's own report or a Demo Letter.

### 10. Configuration and boundaries

Every numeric threshold and cap above is a domain value and lives in the thematic safety section of the top-level `config.yaml`, loaded through the single typed loader (repo rules) — none are code constants. No ADR is created for these decisions: the caps are configuration, cheap to reverse, and the Sleigh Mode exception is recorded here and in the amended glossary definitions (**Sleigh Mode** usually ≥50 km, sometimes shorter when the car route does not work; **Xmas Car** only where a road route can be drawn), leaving any ADR 0001 amendment to spec assembly (Ticket 11). Verification that the demo path truly makes zero live calls and that fallbacks/counters behave belongs to Ticket 10; exact placement pixels and wider microcopy polish belong to the UI prototype (Ticket 08); ProductMatch relevance quality ("good enough" vs omitted) remains in the map's fog and is not decided here — an outage/unavailability is §8, a bad match is not.

## Comments

### Superseded: the geocoding retry policy

Section 8 decided "Nominatim: 10 s, no retry". A lookup that times out turned out to cost the Letter its map while its address stayed highlighted in the card, so geocoding now retries once after a full pacing slot (`SAFETY.nominatim_max_retries`), still inside the shared 1 req/s egress limit. An address the service does not know is still never asked for twice. See [18](18-retry-a-timed-out-geocoding-request.md) and the updated `spec.md`.
