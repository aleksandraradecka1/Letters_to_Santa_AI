# Channel3 product search API capabilities

Type: research
Status: resolved
Blocked by: none
Assignee: none

## Question

What exactly does the Channel3 developer API expose for turning a free-text toy description into purchasable product matches? Cover authentication, endpoints and parameters, response fields (title, image, price, currency, merchant, product URL, availability, variants, locale), rate limits, licensing/attribution requirements, demo or sandbox behavior, and failure modes such as no match, ambiguous match, or unsupported region. The findings must let later tickets design the `ProductMatch` schema and a fallback catalog without guessing.

## Answer

### 1. Bottom line

- The Channel3 product search API can turn a free-text toy description into purchasable product matches: `POST /v1/search` on `https://api.trychannel3.com`, JSON body, static API key in the `x-api-key` header (the spec also accepts `Authorization: Bearer`). A live key is required; there is no sandbox or test key.
- Verified live (2026-12-13) with a key from `.env` (`CHANNEL3_TOKEN`): `"a red fire truck"` returns 5 real toy products (PlanToys, Qaba, Djeco, Hape, Hape), each with offers, prices, buy links, and images; `"teddy bear"` returns 3 stuffed-animal products. Polish phrases like `czerwony wóz strażacki dla dziecka` also return sensible results (all USD / US merchants).
- The written docs contain deliberate and accidental inconsistencies; the OpenAPI spec is authoritative, and live testing corrected several of them (see §8.4 and §10.13 of the research notes).
- The full findings live in `.scratch/santa-app/research/01-channel3-product-search-api.md`.

### 2. Facts by area

#### 2.1 Authentication

| Fact | Answer |
| --- | --- |
| Key source | Free account at https://channel3.ai/sign-up/developer; copy the key from the dashboard |
| Key format | `ch3_live_...`; no `ch3_test_` prefix exists |
| Header | `x-api-key: <token>` (the spec also allows `Authorization: Bearer <token>`) |
| Missing/invalid key (live) | `403` with `{"message": "Forbidden"}`, not the documented `401` / `{"detail": ...}` |
| Browser safety | Keys are server-side only; Publisher Terms forbid giving credentials to end users |
| Token location | The key is stored as `CHANNEL3_TOKEN` in `.env` |

#### 2.2 Endpoint and request

| Fact | Answer |
| --- | --- |
| Endpoint | `POST https://api.trychannel3.com/v1/search` |
| Body | `{"query": str\|null, "image_url": str\|null, "base64_image": str\|null, "limit": int\|null, "filters": {...}, "config": {...}, "page_token": str\|null}`; one query per request, no batching |
| `limit` | Default 20, spec max 30, but live clamps silently: 31 -> 30 products, 0 -> 1 product, no error |
| `filters` | `brand_ids`, `gender` (male\|female; unisex coerced), `conditions` (new\|used), `age` (newborn..adult), `price` {min_price,max_price}, `availability` (InStock\|OutOfStock only), `sale`, `website_ids`, `category_ids` (short slug or opaque id like `xH9`; full sitemap path -> 422), exclude variants, `colors` (beta), `attributes`, `numeric_attributes`; defaults: new + InStock |
| `config` | `mode` (keyword\|default\|agentic), `language` (13 values incl. pl), `country` (21 values incl. PL), `currency` (10 values incl. PLN), `length_unit`, `weight_unit`, `collection_id`, `offer_refresh_timeout_ms` (gated) |
| Locale defaults | en / US / USD |
| Response envelope | `{ "products": [...], "next_page_token": str\|null }`; no total, no score, no metadata |

#### 2.3 Response fields (ProductMatch design)

- Product requires only `id` and `title`; everything else is optional: `description`, `brands[]`, `images[]`, `category` {slug,title,path}, `gender`, `age`, `materials[]`, `key_features[]`, `colors[]`, `sticker_url`, `offers[]`, `variants`, `structured_attributes`, `ratings`.
- `ProductImage`: `url` (required), `cleaned_url`, `is_main_image`, `shot_type`, `alt_text`.
- Offers are nested under `product.offers[]`, not on the product: each has `url` (buy link: `https://buy.trychannel3.com/<uuid>`), `domain` (retailer domain; there is no merchant name), `price` `{price, compare_at_price, currency}` (float, major units, ISO-4217 code), `availability` (InStock|OutOfStock), `condition` (new|used|null), `max_commission_rate`, `shipping_policy`, `return_policy`.
- Variants: `options[]` with `values[]` of `{label, exists, available, thumbnail_url, product_id}`.
- No relevance score anywhere; no natural "no results" (a nonsense query returns 200 with lexical noise); ambiguity is not detected (Polish `"pluszowy miś"` returns mouse plushies).
- `product.age` is unreliable (mostly null); use `filters.age` and `structured_attributes["recommended-age-group"]` for display.
- SDK (`channel3-sdk==4.11.0`): `client.products.search(...)` returns a `SyncPager` of `Product`; the SDK image argument is `base64image`; `Price` is `{price, compare_at_price, currency}`.

#### 2.4 Limits, pricing, licensing

| Fact | Answer |
| --- | --- |
| Free tier | 1,000 credits/month, then $0.007/credit |
| Cost | search = 1 credit (including page-2 calls) |
| Rate limits (default plan) | 10/s for search, 10,000/day |
| 429 | documented with `Retry-After: 5`; no rate-limit response headers observed |
| Required disclosure | show "We may earn a commission when you buy through links on this page." near links |
| Language support | `config.language` accepts 13 values (en, de, fr, it, es, nl, sv, fi, pt, cs, el, ro, pl); default en; Polish queries work best-effort and a pl locale must not be forced |
| No logo / as-of price requirement | documented; buy links work without payout verification |
| Query privacy | do not send raw letters as queries (terms: queries may be shown to merchants and may be used for training) |

#### 2.5 Failure modes

| Case | Observed |
| --- | --- |
| Missing/invalid key | `403` `{"message": "Forbidden"}` (live; docs say 401) |
| Validation (no query, unknown category, unsupported enum) | `422` with array-form `detail` |
| Credits exhausted | `402` `{"detail": "You have used all of your free credits. Add a payment method to continue."}` |
| Internal error | `500` `{"detail": "Internal Server Error"}` |
| Image fetch failure/timeout | `400` / `504` with `detail` strings |
| No natural "no results" | nonsense query -> 200 with lexical noise; an empty array is theoretically possible but not observed |
| Ambiguity | not detected; Polish `"pluszowy miś"` returns mouse plushies |
| Demo/sandbox | none; the free tier is the only de-facto environment |

### 3. Where the full findings live

All details (parameter tables, response schemas, live test data, remaining unverified items) are in `.scratch/santa-app/research/01-channel3-product-search-api.md`.
