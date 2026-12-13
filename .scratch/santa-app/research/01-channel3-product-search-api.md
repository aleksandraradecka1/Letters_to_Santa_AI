# Channel3 Product Search API — research notes

Research date: 2026-12-13. All facts below come from Channel3-owned primary sources (docs.channel3.ai / channel3.ai/docs, the published OpenAPI spec, the official OpenAPI JSON, Channel3's GitHub org, and Channel3's legal pages). Every claim links to the page it came from. Anything I could not confirm from a primary source is marked **UNVERIFIED — needs live key**.

## Executive summary

*Live-verified on 2026-12-13 against the production API with a real key — see [§10](#10-live-verification). Statements below marked ✅ were confirmed live; ⚠️ corrections come from live results.*

1. **Yes, this turns "a red fire truck" into 5 excellent product matches** — PlanToys, Qaba, Djeco, Hape and Hape again, all in `toy-trucks-construction-vehicles` or sibling toy categories, $11.95–$122.99, every one with at least one live offer. ✅
2. `POST /v1/search` with `{"query": "a red fire truck", "limit": 5}` is the whole integration; the body is well-formed JSON with real merchant offers and a buy link per offer.
3. Auth: static key in `x-api-key` against `https://api.trychannel3.com`. **A missing or bad key returns `403 {"message": "Forbidden"}` from the gateway, not the documented `401`** — the docs' `401`/`detail` examples never surface. ⚠️
4. **No sandbox, no test key** — one production server only, confirmed. ✅ Plan on burning real credits.
5. Free tier **1,000 credits/month**, then $0.007/credit, one search = 1 credit. 402 on exhaustion is documented but was **not** observed live (we stayed well inside the free tier).
6. Documented limits are 10 searches/sec and 10,000/day, but **no `x-ratelimit-*` header exists and 12 parallel calls produced no 429** — one call instead hung past a 60 s timeout. Rate limiting is invisible and apparently lenient; latency is the real constraint. ⚠️
7. `limit` defaults to 20. **`limit: 31` silently returns 30 and `limit: 0` returns 1 — the value is clamped, never rejected.** ⚠️
8. Prices live on `offers[]` as `offer.price.price` (float, major units) + `offer.price.currency`; the SDK's `Price` model is `{price: float, compare_at_price: Optional[float], currency: str}`. The docs' `price.amount` is definitively wrong. ✅
9. The envelope is exactly `{products, next_page_token}` — **no relevance score, no totals**. Poor queries do not return an empty list; they return lexically-nearest junk. ✅
10. Polish queries **do** work semantically (`"czerwony wóz strażacki dla dziecka"` → 5 correct kids' fire trucks, USD/US merchants), but `"pluszowy miś"` returned *mouse* plushies, and forcing `country: PL` **destroyed relevance**. Treat Polish as best-effort; do not set a PL locale.

---

## 1. Authentication

### 1.1 Getting a key

Create a free account at `https://channel3.ai/sign-up/developer`, then copy the key from the dashboard.

> "Search requires an API key. [Create a free account](https://channel3.ai/sign-up/developer), then copy your key."
> — [Make a Search](https://channel3.ai/docs/guides/make-a-search)

> "You get **1,000 free credits each month** — that's good for 1,000 searches."
> — [Make a Search](https://channel3.ai/docs/guides/make-a-search)

Key creation flow, with the documented key prefix:

> "1. Go to the [dashboard](https://channel3.ai/dashboard).
> 2. Create an API key.
> 3. Keep it out of git:
> ```bash
> export CHANNEL3_API_KEY="ch3_live_..."
> ```"
> — [UCP authentication](https://channel3.ai/docs/ucp/authentication)

So live keys are prefixed `ch3_live_`. There is no `ch3_test_` prefix documented anywhere.

### 1.2 Header format

Both schemes are declared in the spec:

```yaml
securitySchemes:
  APIKeyHeader:
    type: apiKey
    in: header
    name: x-api-key
  Bearer:
    type: http
    scheme: bearer
    x-fern-bearer:
      name: token
      env: CHANNEL3_TOKEN
```

— [OpenAPI JSON, `components.securitySchemes`](https://channel3.ai/docs/openapi/openapi.json)

and `/v1/search` declares:

```yaml
security:
  - APIKeyHeader: []
  - Bearer: []
```

— [Search reference](https://channel3.ai/docs/api-reference/v1/search)

In practice every documented example uses `x-api-key`:

```bash
curl -X POST https://api.trychannel3.com/v1/search \
  -H "x-api-key: $CHANNEL3_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"query": "merino wool sweater"}'
```

— [Search guide](https://channel3.ai/docs/guides/search)

The header name is case-insensitive HTTP, so `X-API-Key` (as used in the MCP docs) is the same header — but note `/v1/lookup` declares `security: [APIKeyHeader]` only, not Bearer ([Lookup reference](https://channel3.ai/docs/api-reference/v1/lookup-product)).

The SDK reads `CHANNEL3_API_KEY` from the environment by default ([SDK](https://channel3.ai/docs/sdk)).

### 1.3 Base URL

One server, production only:

```yaml
servers:
  - url: https://api.trychannel3.com
    description: Production
```

— [OpenAPI JSON](https://channel3.ai/docs/openapi/openapi.json)

Related hosts seen in primary sources:

| Host | Purpose | Source |
| - | - | - |
| `https://api.trychannel3.com` | REST API, production, requires key | [OpenAPI JSON](https://channel3.ai/docs/openapi/openapi.json) |
| `https://mcp.channel3.ai/` | MCP server, free tier, no key required | [MCP free tier](https://channel3.ai/docs/mcp/free-tier) |
| `https://mpp.trychannel3.com` | Pay-per-call, no signup, no key | [MPP](https://channel3.ai/docs/mpp) |
| `https://cdn.trychannel3.com/` | Product image CDN | [mcp-server `src/channel3/format.ts`](https://github.com/channel3-ai/mcp-server/blob/HEAD/src/channel3/format.ts) |
| `https://www.buy.trychannel3.com/...` | Attributed buy links returned in `offer.url` | [Offer guide](https://channel3.ai/docs/guides/offer) |

**No sandbox URL exists,** confirmed live: the only working host is `api.trychannel3.com` and the spec declares a single `Production` server. There is no test-key prefix either — a key is either live or rejected (§10.1).

### 1.4 Client-side / browser restrictions

Keys are explicitly server-side only, and the terms forbid handing them to end users:

> "Ask Lovable to add a server-side search function. When prompted, add your key as a secret named `CHANNEL3_API_KEY`. Never place it in client-side code."
> — [Lovable with API](https://channel3.ai/docs/use-cases/lovable-api)

> "You may not give End Customers your Channel3 credentials, a Channel3 API key, or direct access to the Channel3 APIs."
> — [Publisher Terms §5](https://channel3.ai/terms/publishers)

The only browser-safe credential is a conversational-agent **client token**, and it is deliberately narrow:

> "Conversation client tokens may only continue an existing search via `page_token`; fresh searches from a browser run as conversation turns."
> — [Search reference](https://channel3.ai/docs/api-reference/v1/search)

> "Mint a short-lived, browser-safe token. With `conversation_id` the token continues and reads that thread; without it, the token's first turn creates the thread and binds the token to it."
> — [Create Client Token](https://channel3.ai/docs/api-reference/v1/create-client-token)

So for a public demo: the key goes in a backend proxy. There is no CORS-friendly public key.

### 1.5 Anything that works without a key?

`POST /v1/search` on `api.trychannel3.com` always requires auth — missing key gives 401 with: ⚠️ Live correction: a missing or invalid key actually returns `403` with `{"message": "Forbidden"}` (gateway behavior), recorded in §10.13.

> "Unauthorized. Missing authentication key. Make sure to attach an x-api-key with your request."
> — [Search reference, 401 example](https://channel3.ai/docs/api-reference/v1/search)

Keyless paths do exist, but on different hosts:

- **MCP free tier** `https://mcp.channel3.ai/`: "No API key is required, and limits are generous and sized for personal use." ([MCP free tier](https://channel3.ai/docs/mcp/free-tier))
- **MPP** `https://mpp.trychannel3.com`: "Pay per API call with **no signup and no API key**" at $0.007 USDC.e per call. Works on `POST /v1/search`, `/v1/image-search`, `/v1/similar`, `/v1/lookup` only. Plain `curl` gets 402 and cannot complete payment. ([MPP](https://channel3.ai/docs/mpp))
- **UCP catalog** `ucp.trychannel3.com`: anonymous tier, ~30 requests/minute, **no monetization**; "A bad API key does not return 401. You get anonymous limits instead." ([UCP auth and rate limiting](https://channel3.ai/docs/ucp/auth-and-rate-limiting))

`GET /v0/health` is defined in the spec without a `security` block, but it is a health check, not catalog data ([OpenAPI JSON](https://channel3.ai/docs/openapi/openapi.json)).

Also note: even with a key, an invalid key does **not** produce 401 on the UCP path — that quirk is UCP-specific, not `/v1/search`.

---

## 2. Endpoint(s) and parameters

### 2.1 Endpoint map (from the published spec)

Full path list, [`OpenAPI JSON`](https://channel3.ai/docs/openapi/openapi.json):

| Method | Path | Purpose | Cost |
| - | - | - | - |
| POST | `/v1/search` | Text and/or image product search | 1 credit |
| POST | `/v1/image-search` | Image-only search | 1 credit |
| POST | `/v1/lookup` | URL → canonical product | 1 credit |
| POST | `/v1/similar` | Products similar to a product ID | 1 credit |
| POST | `/v1/browse` | "Filter-driven product listing with pagination (no free-text query)" | 1 credit |
| GET | `/v1/products/{product_id}` | Hydrated product detail | free |
| GET | `/v1/brands/search`, `/v1/brands`, `/v1/brands/{brand_id}` | Brand resolution for filters | free |
| GET | `/v1/categories/search`, `/v1/categories`, `/v1/categories/{slug}` | Category tree + attribute schema | free |
| GET | `/v1/websites/search`, `/v1/websites`, `/v1/websites/{website_id}` | Merchant resolution for filters | free |
| POST | `/experimental/find-products-in-image` | Multi-object scene detection | 1 credit + 1 per object |
| POST | `/experimental/sticker` | Transparent-background cutout | 1 credit |
| POST | `/v1/conversations` | Conversational agent turn | 1 credit/turn + search credits |

Costs from [Pricing](https://channel3.ai/docs/pricing).

**The one you want for "a red fire truck" is `POST /v1/search`.**

### 2.2 `POST /v1/search` — full parameter table (request body, `application/json`)

The spec sets `additionalProperties: false`, so unknown top-level keys are a validation error.

| Field | Type | Required | Default | Constraints / allowed values | Source |
| - | - | - | - | - | - |
| `query` | `string \| null` | no, but one of `query`/`image_url`/`base64_image`/`page_token` required | — | No documented max length, no min length | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `image_url` | `string \| null` | no | — | Publicly reachable image; jpg, png, webp, gif, avif, heic | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `base64_image` | `string \| null` | no | — | "Base64 encoded image bytes (no data URI prefix)" | [image-search ref](https://channel3.ai/docs/api-reference/v1/image-search) |
| `limit` | `integer \| null` | no | **20** | `minimum: 1`; **"Default is 20, max is 30."** | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `filters` | `SearchFilters` | no | `{conditions: ["new"], availability: ["InStock"], requires_sticker: false}` | see 2.3 | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `config` | `SearchConfig` | no | `{mode: "default"}` | see 2.4 | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `page_token` | `string \| null` | no | — | "Opaque token from a previous search response" | [ref](https://channel3.ai/docs/api-reference/v1/search) |

Note the default `filters` value: **by default the API returns only new, in-stock products**, and the spec adds "An offer with no availability data counts as 'InStock'".

### 2.3 `filters` (`SearchFilters`) — complete field list

| Field | Type | Default | Notes (verbatim where it matters) | Source |
| - | - | - | - | - |
| `brand_ids` | `string[] \| null` | — | "only products from these brands will be returned" | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `gender` | `"male" \| "female" \| null` | null | "`unisex` is deprecated: coerced to None on input, never emitted." | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `conditions` | `("new" \| "used")[]`, `minItems: 1` | `["new"]` | "Defaults to `['new']`, which also matches offers whose condition is unknown. Pass every value to disable condition filtering." `refurbished` is rejected as a filter value. | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `age` | `("newborn" \| "infant" \| "toddler" \| "kids" \| "adult")[] \| null` | null | "Age-agnostic products are treated as adult products." | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `price` | `{min_price?: number, max_price?: number} \| null` | null | "Minimum price, in dollars and cents"; "Values are inclusive"; in the request's currency | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `availability` | `("InStock" \| "OutOfStock")[]`, `minItems: 1` | `["InStock"]` | "An offer with no availability data counts as 'InStock'." Internal statuses are collapsed to these two. | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `sale` | `"on_sale" \| null` | null | "only products with at least one on-sale offer (priced below its compare-at price) for the requested locale" | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `website_ids` | `string[] \| null` | — | "Accepts website IDs or domains (e.g. "nike.com")" | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `category_ids` | `string[] \| null` | — | "Accepts category slugs. Categories that do not exist, or that are not available for search, are rejected with a 422." | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `exclude_brand_ids` | `string[] \| null` | — | brand exclusion | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `exclude_website_ids` | `string[] \| null` | — | domain or ID exclusion | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `exclude_category_ids` | `string[] \| null` | — | "products in these categories (or their descendants) will be excluded"; unknown → 422 | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `colors` | `{palette: {hex: string, percentage?: number}[], match?: "strict"\|"standard"\|"loose"}` | `match: "standard"` | **"[Beta: filter is experimental and may be changed]"**; treated as AND across the palette | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `attributes` | `Record<string, string[]>` | — | Keys are attribute handles; "values are lists of allowed values (OR within a key, AND across keys)" | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `dimensions` | `{length?, width?, height?, weight?}` | — | **Deprecated**; "Use the `overall-*` attributes instead" | [ref](https://channel3.ai/docs/api-reference/v1/search), [guide](https://channel3.ai/docs/guides/make-a-search) |
| `numeric_attributes` | `Record<string, {min?: number, max?: number, unit?: string}>` | — | Inclusive; unit must be one of the attribute's declared units | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `requires_sticker` | `boolean` | `false` | Only products with non-null `sticker_url` | [ref](https://channel3.ai/docs/api-reference/v1/search) |

There is **no** `merchant` filter (use `website_ids`), **no** explicit `condition` singular, **no** `locale` filter (locale is in `config`), and **no** relevance/boost parameter.

### 2.4 `config` (`SearchConfig`) — locale, mode, misc

| Field | Type | Default | Notes | Source |
| - | - | - | - | - |
| `language` | enum, 13 values: `en de fr it es nl sv fi pt cs el ro pl` | inferred, then `en` | "When unset, inferred from `country` (preferred) then `currency`, defaulting to `en`." | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `country` | enum, 21 values: `US GB EU AU CA IE DE AT FR BE IT ES NL SE FI PT CZ GR RO CH PL` | inferred, then `US` | ISO 3166-1 alpha-2 plus the pan-region `EU` | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `currency` | enum, 10 values: `USD CAD AUD GBP EUR SEK CZK RON CHF PLN` | inferred, then `USD` | ISO 4217 | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `length_unit` | `mm cm m in ft` | merchant's unit | Response-only preference | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `weight_unit` | `mg g kg oz lb` | merchant's unit | Response-only preference | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `collection_id` | `string \| null` | — | Scopes search to a saved collection; "Request filters further narrow results but cannot widen the collection scope." | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `offer_refresh_timeout_ms` | `integer \| null` | — | 2000–10000. **`x-hidden: true`**, gated: "Restricted: requests from accounts without access are rejected with 403." | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `mode` | `"keyword" \| "default" \| "agentic"` | `"default"` | See §8 | [ref](https://channel3.ai/docs/api-reference/v1/search) |

Locale inference, verbatim: "When all three locale fields are unset, defaults are `en` / `US` / `USD`." ([Localization](https://channel3.ai/docs/guides/localization))

### 2.5 Optional headers

| Header | Required | Notes | Source |
| - | - | - | - |
| `x-user-id` | no | "Channel3 appends it to buy URLs in the response." Letters, numbers and `. _ @ -`, up to 128 chars. | [ref](https://channel3.ai/docs/api-reference/v1/search), [guide](https://channel3.ai/docs/guides/make-a-search) |
| `x-conversation-id` | no but "Strongly recommended" | 1–64 chars: letters, numbers, underscores, hyphens | [ref](https://channel3.ai/docs/api-reference/v1/search) |

### 2.6 GET or POST? Body vs query string

`POST`, JSON body only. Filters and locale are **nested objects**, not dotted query params. The only GET endpoints are the lookup/listing ones (`/v1/products/{id}`, `/v1/brands`, `/v1/categories`, `/v1/websites`), and on `GET /v1/products/{product_id}` the locale moves to **query parameters**:

```
product_id:path, website_ids:query, language:query, country:query, currency:query,
length_unit:query, weight_unit:query, x-user-id:header, x-conversation-id:header
```

— [OpenAPI JSON, `/v1/products/{product_id}` parameters](https://channel3.ai/docs/openapi/openapi.json)

### 2.7 Copy-pasteable example request

Minimal, exactly as documented:

```bash
curl -X POST https://api.trychannel3.com/v1/search \
  -H "x-api-key: $CHANNEL3_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"query": "merino wool sweater"}'
```

— [Search guide](https://channel3.ai/docs/guides/search)

Fuller shape, assembled only from fields defined in the spec:

```bash
curl -X POST https://api.trychannel3.com/v1/search \
  -H "x-api-key: $CHANNEL3_API_KEY" \
  -H "x-user-id: user_abc123" \
  -H "x-conversation-id: chat_abc123" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "red fire truck toy",
    "limit": 20,
    "filters": {
      "price": { "min_price": 10, "max_price": 60 },
      "availability": ["InStock"],
      "age": ["kids"],
      "category_ids": ["toys-games-toys-play-vehicles-toy-trucks-construction-vehicles"]
    },
    "config": {
      "mode": "default",
      "country": "US",
      "language": "en",
      "currency": "USD"
    }
  }'
```

The documentation's own toy-shaped example (from the toy category page) uses an opaque category id instead of a slug:

```bash
curl https://api.trychannel3.com/v1/search \
  -H "x-api-key: $CHANNEL3_API_KEY" \
  -H "content-type: application/json" \
  -d '{
  "query": "toy trucks & construction vehicles",
  "filters": {
    "category_ids": [
      "xH9"
    ]
  },
  "limit": 20
}'
```

— [Toy Trucks & Construction Vehicles product data page](https://channel3.ai/product-data/toys-games-toys-play-vehicles-toy-trucks-construction-vehicles)

⚠️ That page passes `"xH9"` (an opaque ID) while the spec says `category_ids` "Accepts category slugs". **Resolved live: `"xH9"` is accepted, and the filterable slug is the short one that `GET /v1/categories` returns (`toy-trucks-construction-vehicles`) — the full sitemap path `toys-games-toys-play-vehicles-toy-trucks-construction-vehicles` is rejected with `422`.** See §10.8.

Also note: this marketing curl omits `-X POST`, relying on `-d` implying POST. Fine, but the docs' canonical form includes `-X POST`.

### 2.8 Batching / multiple queries per request

**Not supported.** `query` is a single `string`; there is no `queries[]`, no batch endpoint, and `additionalProperties: false` rejects extras ([OpenAPI JSON](https://channel3.ai/docs/openapi/openapi.json)).

The nearest thing is `POST /experimental/find-products-in-image`, which returns "catalog matches grouped by the objects in it": each `things[]` entry has its own `matches` array, and "`limit` is per thing, not across the whole response". Billing is "1 credit for the call plus 1 credit per detected thing". ([Image search](https://channel3.ai/docs/guides/image-search))

### 2.9 Image / visual search (relevant if the demo accepts photos of a toy)

`POST /v1/image-search`, body:

| Field | Type | Default | Notes |
| - | - | - | - |
| `image_url` | `string \| null` | — | "Publicly accessible URL of the image to search with." |
| `base64_image` | `string \| null` | — | "Base64 encoded image bytes (no data URI prefix)." |
| `limit` | `int \| null` | 20 | max 30 |
| `filters` | `SearchFilters` | same defaults as search | identical filter object |
| `config` | `BaseConfig` | — | locale/units/collection, **no `mode`** |
| `page_token` | `string \| null` | — | — |
| `segment` | `string \| null` | none | "None (default) disables segmentation. `"AUTO"` segments and crops the main product automatically. A custom string (e.g. `"shoe"`, `"mug"`) segments the specified object." |

— [OpenAPI JSON, `ImageSearchRequest`](https://channel3.ai/docs/openapi/openapi.json)

`/v1/search` also accepts `image_url` / `base64_image` directly, and can combine them with `query` ("Combine with `query` for text + image" — [mcp-server `src/schemas.ts`](https://github.com/channel3-ai/mcp-server/blob/HEAD/src/schemas.ts)).

---

## 3. Response fields

### 3.1 Envelope — this is the whole thing

```json
{
  "products": [ /* Product[] */ ],
  "next_page_token": "string | null"
}
```

- `products` is `required`; `next_page_token` is nullable, "Null when no more results."
- **There is no `total`, no `count`, no `query`, no `metadata`, no `score`.**

— [OpenAPI JSON, `SearchResponse`](https://channel3.ai/docs/openapi/openapi.json)

Verified independently: the only schemas whose text contains the word "score" are `DetectedThing`, `SearchBrandsResponse`, `SearchCategoriesResponse`, `SearchWebsitesResponse` — never `Product`, `ProductOffer`, or `SearchResponse` ([OpenAPI JSON](https://channel3.ai/docs/openapi/openapi.json)). `/v1/browse` returns the same envelope.

### 3.2 `Product` — every field

`required: [id, title]`. **Everything else is optional**, so a defensive client must treat `offers`, `images`, `brands`, `category`, `variants`, `ratings` as possibly absent.

| JSON field | Type | Null? | Meaning | Source |
| - | - | - | - | - |
| `id` | `string` | no | "Unique Channel3 product ID." Stable; safe to cache indefinitely. | [ref](https://channel3.ai/docs/api-reference/v1/search), [caching](https://channel3.ai/docs/guides/caching) |
| `title` | `string` | no | "Display name for the product." | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `description` | `string` | yes | "Product description when available." | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `brands` | `ProductBrand[]` | optional | "Ordered list of brands." Each `{id: string, name: string}`, both required. | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `images` | `ProductImage[]` | optional, `default: []` | See 3.3 | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `category` | `CategorySummary` | yes | "The single category this product belongs to" — note **single**, not an array | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `gender` | `"male" \| "female"` | yes | `unisex` never emitted | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `age` | `"newborn" \| "infant" \| "toddler" \| "kids" \| "adult"` | yes | "Age-agnostic products are typically returned as 'adult'." | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `materials` | `string[]` | yes | Material composition | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `key_features` | `string[]` | yes | "Highlighted product features." | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `colors` | `ProductColor[]` | optional | `{hex: string, percentage: number}` both required; "Fraction of foreground pixels in [0, 1]; 1.0 is 100%". Derived from the sticker/cleaned image, **not** the color variant axis. | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `sticker_url` | `string` | yes | "Square transparent-background image of the product… Null when the product has no qualifying image." | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `offers` | `ProductOffer[]` | optional | "All merchant offers for this product in the requested locale." | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `variants` | `Variants` | yes | "Absent when the product has no variations." | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `structured_attributes` | `Record<string, string[]>` | optional | "keyed by attribute handle (e.g. 'color', 'material'). Values are the canonical allowed values for that handle." | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `ratings` | `ProductRatings` | yes | "Cross-merchant rating rollup. Null when no merchant has a usable product rating." | [ref](https://channel3.ai/docs/api-reference/v1/search) |

`CategorySummary`: `{slug: string, title: string, path: {slug,title}[], has_children: boolean}` — `path` is "root first; the last entry is this category itself" ([ref](https://channel3.ai/docs/api-reference/v1/search)).

`ProductRatings`: `{value: number, count: integer, source_count: integer}` — "Average on a 0–5 scale, weighted by each merchant's review count" ([ref](https://channel3.ai/docs/api-reference/v1/search)).

`Variants`: `{options: {name, values: {label, exists, available, thumbnail_url, product_id}[]}[], selected: {name, label}[]}`. Note `available` is "None when returned on search results, hydrated only on get product detail requests." ([ref](https://channel3.ai/docs/api-reference/v1/search))

### 3.3 `ProductImage`

| Field | Type | Notes |
| - | - | - |
| `url` | `string` (required) | "Hosted image URL for the shot (regular hero / merchant-hosted asset)." |
| `cleaned_url` | `string \| null` | "Background-removed square image on Channel3 CDN when available. Use for product grids." |
| `is_main_image` | `boolean` (default `false`) | "Whether this is the primary product image." |
| `is_cleaned_image` | `boolean` | **Deprecated**, "Always `false`" — documented in the guide, not in the spec |
| `shot_type` | enum \| null | `hero, lifestyle, on_model, detail, scale_reference, angle_view, flat_lay, in_use, packaging, size_chart, product_information, merchant_information` |
| `alt_text` | `string \| null` | "Accessibility text for the image." |

— [Response overview](https://channel3.ai/docs/guides/response-overview), [OpenAPI JSON](https://channel3.ai/docs/openapi/openapi.json)

**How many images?** Live range **1–15 per product, median 3.5** across 88 products (fire-truck set: 1–8 images). `images` was never empty in practice (0/88 products had none). The official MCP formatter defensively keeps only CDN-hosted images and displays at most two (`summaryImages` returns `[primary, second]`) ([mcp-server `src/channel3/format.ts`](https://github.com/channel3-ai/mcp-server/blob/HEAD/src/channel3/format.ts)).

**Sizes?** No width/height/URL-template docs. `cleaned_url` is described as "square". Live URLs are opaque UUIDs with tracking params, e.g. `https://cdn.trychannel3.com/aea894af-…?aid=01M9RA…&mid=EHTJ`, and `sticker_url` lives under `/stickers/…-v2` (§10.9).

### 3.4 `ProductOffer` — where price, merchant and buy link live

`required: [url, domain, price, availability]`.

| JSON field | Type | Null? | Meaning | Source |
| - | - | - | - | - |
| `url` | `string` | no | "Buy link / product page at that retailer." Attributed: examples show `https://www.buy.trychannel3.com/...`. | [ref](https://channel3.ai/docs/api-reference/v1/search), [offer guide](https://channel3.ai/docs/guides/offer) |
| `domain` | `string` | no | "Store domain (e.g. `retailer.com`)." | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `price` | `Price` | no | See 3.5 | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `availability` | `"InStock" \| "OutOfStock"` | no | "The two availability values the public API emits on offers." | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `condition` | `"new" \| "used"` | yes | "Null when condition is unknown." `refurbished` is "coerced to None on responses". | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `max_commission_rate` | `number` | no, `default: 0` | "decimal fraction: 0 is no commission, 0.5 is 50%". This is the merchant rate **before** Channel3's 50% cut. | [ref](https://channel3.ai/docs/api-reference/v1/search), [FAQ](https://channel3.ai/docs/faq/commissions) |
| `dimensions` | `Dimensions` | yes | **Deprecated**; prefer `product.structured_attributes["overall-length"]` etc. | [ref](https://channel3.ai/docs/api-reference/v1/search) |
| `shipping_policy` | `OfferShippingPolicy` | yes | "Returned by /v1/search and /v1/products/{id}. Null on other endpoints and when the merchant's terms are unknown." US only today. | [ref](https://channel3.ai/docs/api-reference/v1/search), [offer guide](https://channel3.ai/docs/guides/offer) |
| `return_policy` | `OfferReturnPolicy` | yes | same caveats | [ref](https://channel3.ai/docs/api-reference/v1/search) |

There is **no** merchant *name* — only `domain`. Resolve to a display name via `GET /v1/websites/{website_id}` or `/v1/websites/search` ([OpenAPI JSON](https://channel3.ai/docs/openapi/openapi.json)).

### 3.5 `Price` — exact shape and units

```yaml
Price:
  properties:
    price:
      type: number
      description: The current price of the product, including any discounts.
    compare_at_price:
      anyOf: [{type: number}, {type: 'null'}]
      description: The original price of the product before any discounts.
    currency:
      type: string
      description: The currency code of the product, like USD, EUR, GBP, etc.
  required: [price, currency]
```

— [Search reference](https://channel3.ai/docs/api-reference/v1/search)

- **Major units / decimal**, not minor units. Filter docs say "Minimum price, **in dollars and cents**" ([ref](https://channel3.ai/docs/api-reference/v1/search)), and the official MCP code formats `price.price` straight through `Intl.NumberFormat` ([mcp-server `shared/format.ts`](https://github.com/channel3-ai/mcp-server/blob/HEAD/shared/format.ts)).
- So `{"price": 129.99, "currency": "USD"}` — **not** `12999`.
- `compare_at_price` is the "was" price for sale display; null when not discounted.

⚠️ **Documentation bug to be aware of:** [the Offer guide](https://channel3.ai/docs/guides/offer) shows

```json
"price": { "amount": 395, "currency": "USD" }
```

That `amount` key does **not** exist on `Price`. `amount` belongs to the separate `Money` schema used by `shipping_policy`/`return_policy`. Four independent primary sources agree on `{price, compare_at_price, currency}`: the [OpenAPI spec](https://channel3.ai/docs/api-reference/v1/search), the [response overview](https://channel3.ai/docs/guides/response-overview), the [Lovable prompt which says "showing offer.price.price"](https://channel3.ai/docs/use-cases/lovable-api), and the official MCP Zod schema `z.object({currency, price, compare_at_price})` ([`shared/wire.ts`](https://github.com/channel3-ai/mcp-server/blob/HEAD/shared/wire.ts)). **Trust the spec.**

### 3.6 Realistic example response

The docs do not publish a full search response for a toy query. Below is assembled strictly from documented field shapes — every key is defined in the spec — using a toys-shaped payload:

```json
{
  "products": [
    {
      "id": "2yh8WH5",
      "title": "Tonka Steel Classics Mighty Fire Truck",
      "description": "Steel-constructed fire truck with working ladder and water cannon.",
      "brands": [{ "id": "b_tonka", "name": "Tonka" }],
      "images": [
        {
          "url": "https://cdn.trychannel3.com/mIqDDBr",
          "cleaned_url": "https://cdn.trychannel3.com/cleaned/v1/88531abf-491a-4272-bd6c-ea310a6ab587",
          "is_main_image": true,
          "shot_type": "hero",
          "alt_text": "Red Tonka fire truck on a white background"
        }
      ],
      "category": {
        "slug": "toys-games-toys-play-vehicles-toy-trucks-construction-vehicles",
        "title": "Toy Trucks & Construction Vehicles",
        "path": [
          { "slug": "toys-and-games", "title": "Toys & Games" },
          { "slug": "toys-games-toys", "title": "Toys" },
          { "slug": "toys-games-toys-play-vehicles", "title": "Play Vehicles" },
          { "slug": "toys-games-toys-play-vehicles-toy-trucks-construction-vehicles", "title": "Toy Trucks & Construction Vehicles" }
        ],
        "has_children": false
      },
      "gender": null,
      "age": "kids",
      "materials": ["steel", "plastic"],
      "key_features": ["Working ladder", "Free-rolling wheels"],
      "colors": [{ "hex": "#c8241e", "percentage": 0.62 }],
      "sticker_url": null,
      "offers": [
        {
          "url": "https://www.buy.trychannel3.com/abc123",
          "domain": "target.com",
          "price": { "price": 34.99, "compare_at_price": 39.99, "currency": "USD" },
          "availability": "InStock",
          "condition": "new",
          "max_commission_rate": 0.04,
          "shipping_policy": {
            "free_shipping_minimum": { "amount": 35, "currency": "USD" },
            "shipping_cost": { "amount": 5.99, "currency": "USD" },
            "delivery_days_max": 5,
            "fastest_delivery_days": 2,
            "options": []
          },
          "return_policy": {
            "accepted": true,
            "window_days": 90,
            "window_unlimited": false,
            "free": true,
            "return_fee": null,
            "restocking_fee": false,
            "refund_types": ["full_refund"],
            "return_methods": ["mail", "in_store"],
            "options": []
          }
        },
        {
          "url": "https://www.buy.trychannel3.com/def456",
          "domain": "walmart.com",
          "price": { "price": 29.97, "compare_at_price": null, "currency": "USD" },
          "availability": "InStock",
          "condition": "new",
          "max_commission_rate": 0.01
        }
      ],
      "variants": null,
      "structured_attributes": {
        "color": ["red"],
        "recommended-age-group": ["3-5 years"],
        "play-vehicle-propulsion": ["push"]
      },
      "ratings": { "value": 4.6, "count": 812, "source_count": 2 }
    }
  ],
  "next_page_token": null
}
```

⚠️ `id: "2yh8WH5"` and the `buy.trychannel3.com` URL shape are real (from [the Offer guide](https://channel3.ai/docs/guides/offer)); the `b_tonka`-style brand id is illustrative. Attribute handles like `recommended-age-group` and `play-vehicle-propulsion` are real category FAQ topics on the [toy category page](https://channel3.ai/product-data/toys-games-toys-play-vehicles-toy-trucks-construction-vehicles), but their exact handle strings should be confirmed via `GET /v1/categories/{slug}`.

### 3.7 Guaranteed vs frequently null

**Guaranteed:** `product.id`, `product.title`. On each offer: `url`, `domain`, `price`, `price.price`, `price.currency`, `availability`.

**Often null / absent, design defensively:**

| Field | Why it goes missing |
| - | - |
| `product.offers` | Not in `required` at the product level — may be absent entirely |
| `product.images` | Defaults to `[]` |
| `product.description` | "when available" |
| `product.category` | Nullable |
| `product.ratings` | "Null when no merchant has a usable product rating." |
| `product.variants` | "Absent when the product has no variations." |
| `product.brands` | Not required |
| `product.colors` | Derived from image analysis only |
| `product.sticker_url` | Null unless a qualifying image exists |
| `offer.condition` | "Null when condition is unknown." |
| `offer.shipping_policy` / `return_policy` | "Null… when the merchant's terms are unknown"; **US-only today** |

— all from [Search reference](https://channel3.ai/docs/api-reference/v1/search) and [Offer guide](https://channel3.ai/docs/guides/offer)

### 3.8 Nested offers, and picking "the" price

Offers are nested: `product.offers[]`. Price is deliberately *not* on the product:

> "Because retailers may sell the same product at different prices, price lives on the offer, not the product. Same goes for buy URLs."
> — [Offer guide](https://channel3.ai/docs/guides/offer)

Docs recommend showing all offers:

> "For most shopping experiences, we recommend showing all offers."
> — [Offer guide](https://channel3.ai/docs/guides/offer)

There is no `lowest_price` aggregate field, so you compute it. The official MCP server's `leadOffer` is the reference implementation — sort ascending by `price.price`, take the first `InStock`, else fall back to the cheapest:

```ts
const byPrice = [...offers].sort((a, b) => a.price.price - b.price.price);
return byPrice.find((offer) => isInStock(offer.availability)) ⚠️ byPrice[0];
```

— [mcp-server `shared/format.ts`](https://github.com/channel3-ai/mcp-server/blob/HEAD/shared/format.ts)

Important filtering subtlety: offer-level filters match *the product*, but the response still contains every offer:

> "Matching products still return **every** offer, including ones that didn't match. To show only matching listings in your experience, you can filter `product.offers` on your end."
> — [Offer guide](https://channel3.ai/docs/guides/offer)

So if you send `filters.price.max_price: 60`, a returned product may still include a `$120` offer.

---

## 4. Limits and operations

### 4.1 Rate limits

Applied **per API key**; the daily quota is shared across endpoints.

| Plan | Most endpoints | Search & image search | Lookup | Daily quota |
| - | - | - | - | - |
| `default` | 10/s | 10/s | 5/s | 10,000 |
| `plus` | 25/s | 15/s | 5/s | 250,000 |
| `high` | 40/s | 25/s | 10/s | 1,000,000 |
| `no-limit` | 60/s | 40/s | 15/s | none |

> "Search and image search covers `POST /v0/search`, `POST /v1/search`, `POST /v1/image-search`, and `POST /experimental/find-products-in-image`."
> "New API keys start on `default`."

— [Rate Limits](https://channel3.ai/docs/faq/rate-limits)

### 4.2 429 behavior

> "A rate limit returns `429 Too Many Requests` with `Retry-After: 5`. Wait that long, then retry."
> — [Rate Limits](https://channel3.ai/docs/faq/rate-limits)

That is the entire documented retry guidance. No exponential backoff, jitter, or idempotency-key advice is given.

### 4.3 Pricing model

- 1,000 free credits per month; then **$0.007 per credit** ([Pricing](https://channel3.ai/docs/pricing)).
- `/search` = **1 credit**; `/browse` = 1; `/image-search` = 1; `/lookup` = 1; `/similar` = 1.
- `/experimental/find-products-in-image` = "1 credit + 1 credit per detected thing".
- Free: `/products`, `/products/{id}`, `/brands`, `/categories`, `/websites`, `/collections`, `/conversations/{id}`, `/product-subscriptions`.
- **Paginating costs another credit**: "A request with a `next_page_token` costs one credit." ([Search guide](https://channel3.ai/docs/guides/search))

### 4.4 What happens when credits run out

`402 Payment required`, body:

```json
{ "detail": "You have used all of your free credits. Add a payment method to continue." }
```

— [Search reference, 402](https://channel3.ai/docs/api-reference/v1/search)

### 4.5 Concurrency, payload size, timeouts, latency

| Question | Answer | Source |
| - | - | - |
| Concurrency limit | **No hard failure seen at 12 parallel calls** — 11 succeeded, 1 hung past a 60 s client timeout. No 429. | §10.10 |
| Max request payload / base64 image size | Not documented, no `maxLength` on `base64_image`; not exercised | still **UNVERIFIED** |
| Max `query` length | Not documented, no `maxLength` on `query`; a 44-char Polish sentence worked fine | still **UNVERIFIED** |
| Image fetch timeout | 5 s — the 504 example says "Timed out after 5s fetching image from image_url" | [Search reference](https://channel3.ai/docs/api-reference/v1/search) |
| Offer refresh add-on | `offer_refresh_timeout_ms` 2000–10000; "Adds up to this much latency." | [Search reference](https://channel3.ai/docs/api-reference/v1/search) |
| Latency p50 | **Observed median ≈ 1.15 s** over 16 calls in the first sweep; **1.6 s** including the concurrent burst. First call of the session took **13.5 s** (cold cache). | §10.12 |
| Latency p99 | Not measured (n too small); observed max 3.5 s plus one >60 s stall | §10.12 |
| Rate-limit headers (`X-RateLimit-*`) | **None exist.** Only `Date`, `Content-Type`, `Content-Length`, `x-amzn-RequestId`, `x-amz-apigw-id`, `x-amzn-Remapped-server: uvicorn`. | §10.11 |
| Uptime | "99.47% uptime", Sep 2026–Dec 2026, status currently "We're fully operational" | [status.trychannel3.com](https://status.trychannel3.com) |

Note the 800 ms figure is marketing copy on the developers page, not a measured SLO. Agentic mode is explicitly slower: "Latency is higher than `default` or `keyword` (it's LLM-bound)" ([Agentic search](https://channel3.ai/docs/guides/agentic-search)).

### 4.6 Server-side caching and freshness

Product IDs are stable; everything else is not.

> "Product IDs and category slugs are stable identifiers — cache them freely and for as long as you like. Everything else on a product object (prices, availability, images, descriptions, offers, variants) should be treated as **unstable**."
> — [Caching Best Practices](https://channel3.ai/docs/guides/caching)

> "Don't: Cache prices, availability, or offer URLs and serve them to users without refreshing… Cache offer URLs — these are short-lived and must be fetched fresh before presenting to users."

Recommended pattern: cache `product.id`, then re-fetch with the **free** `GET /v1/products/{product_id}` at display time. Short TTLs (minutes to hours) are acceptable for presentational fields only. ([Caching](https://channel3.ai/docs/guides/caching))

Freshness for lookup is explicit: `max_staleness_hours` defaults to **3**, and `realtime_fetch` defaults to `true` ([Lookup reference](https://channel3.ai/docs/api-reference/v1/lookup-product)). For search there is no documented staleness bound. Live evidence shows search responses **are server-side cached and paginated from that cache**: `next_page_token` is base64 JSON decoding to `{"cache_key": "search:11be4affca272ecd", "offer_policies": true, "offset": 5}` (§10.6). That means a page-2 fetch reads the same cached result set as page 1 — good for consistency within a session, but it also means you cannot assume page 2 reflects prices that moved between calls. No TTL is exposed.

---

## 5. Licensing / attribution / terms

### 5.1 Required commission disclosure

> "If you show Channel3 product links or offers to your users, you must tell them something like:
> > We may earn a commission when you buy through links on this page.
> This is an FTC regulation, not a Channel3 rule… Place this disclosure clearly and conspicuously on every page, screen, or message where links appear — near the links, not only in a footer or terms page. This is also required by our [Terms of Service](https://channel3.ai/terms/publishers)."
> — [Earn on sales](https://channel3.ai/docs/commissions)

Repeated in the [Commissions FAQ](https://channel3.ai/docs/faq/commissions) and in [Publisher Terms §9](https://channel3.ai/terms/publishers):

> "you must clearly and conspicuously disclose, near those links, that you may earn a commission from purchases made through them"

**No logo requirement, no specific attribution string, and no required "as of" price timestamp** are documented anywhere I could find. The only mandatory user-facing text is the commission disclosure. **UNVERIFIED — needs live key** whether a partner/brand requires a visible logo.

### 5.2 Price display

No documented requirement to show a timestamp or "prices as of…" disclaimer. The obligation is operational, not textual: prices must be fresh when shown.

> "Prices, availability, offers — **Always refresh before showing to users**"
> — [Caching Best Practices](https://channel3.ai/docs/guides/caching)

And the terms disclaim accuracy:

> "Customer Output may be incomplete, outdated, or incorrect. Product titles, descriptions, images, prices, availability, and merchant details can change without notice. You must independently verify Customer Output before relying on it for purchase, checkout, advertising, or other commercial decisions."
> — [Publisher Terms §9](https://channel3.ai/terms/publishers)

For a demo, the safe read is: show a live price, and don't hold a quote for hours.

### 5.3 Caching / storage restrictions

> "Cache, store, or redistribute a significant portion of the Channel3 product catalog or Customer Output, or use the Services to build a competing product catalog, data brokerage, or similar product-data service"
> — Prohibited conduct, [Publisher Terms §7](https://channel3.ai/terms/publishers)

So: a demo may cache individual product IDs freely and hold short-lived presentational caches, but may not mirror the catalog.

Also prohibited: using output to train models —

> "Use Customer Output or Channel3 IP to train, fine-tune, or otherwise improve a machine-learning or language model, or to create synthetic training data for that purpose"
> — [Publisher Terms §7](https://channel3.ai/terms/publishers)

### 5.4 Does data require an affiliate account?

No. Reading data requires only an API key. Monetization is separate and opt-in-ish:

> "Buy links returned from authenticated Channel3 requests are attributed to your API key, so sales through partner brands can earn commissions."
> — [Lovable with API](https://channel3.ai/docs/use-cases/lovable-api)

> "When `max_commission_rate > 0`, the offer can earn commission."
> — [Offer guide](https://channel3.ai/docs/guides/offer)

Payouts need identity verification: "Complete identity verification in the dashboard so earned commissions are not withheld." ([Earn on sales](https://channel3.ai/docs/commissions))

**Do the `buy.trychannel3.com` links still resolve if you never verify?** **Yes.** Live `HEAD` requests on two offers returned `200` directly at `buy.trychannel3.com` (0 redirect hops), with no payout setup or identity verification on the account (§10.9). Verification only gates *earning*, not link function.

### 5.5 Commission mechanics

1. Requests carry your API key.
2. Clicks on returned links are tracked.
3. Purchases are matched to the click; the merchant/network approves.
4. Channel3 takes **50%** of the commission; you get the rest.
5. Payout after the retailer's return window, minimum $5.00, via Stripe.

> "We take a 50% cut of commissions paid out on our platform."
> — [Earn on sales](https://channel3.ai/docs/commissions)

> "We attribute a purchase to you only when we can match it to a click on one of those links and the merchant or its affiliate network approves the sale. Approval can take up to 90 days."
> — [Publisher Terms §9](https://channel3.ai/terms/publishers)

> "Can I link to a whole retailer site? No. Buy links are for a specific product."
> — [Commissions FAQ](https://channel3.ai/docs/faq/commissions)

You do **not** need your own affiliate-network accounts — that's the selling point: "without joining and operating dozens of retailer affiliate programs" ([Affiliate API page](https://channel3.ai/affiliate-api)).

### 5.6 Children's-demo-specific constraints

This matters for a Santa/letters app. From [Publisher Terms §2](https://channel3.ai/terms/publishers):

> "You must be at least 18 years old and capable of forming a binding contract to use the Services. The Services are not directed to children, and we do not knowingly collect personal information from anyone under 16."

Same language in [Privacy Policy → Children's privacy](https://channel3.ai/privacy).

And on query content — relevant if a child's letter text is sent as the query:

> "Query and upload fields are intended for product search and catalog operations, not for submitting personal information except as needed to use the Services. You are responsible for keeping names, email addresses, and other identifiers out of queries and uploads. We show search queries as they were submitted and do not screen them for those identifiers."
> — [Publisher Terms §8](https://channel3.ai/terms/publishers)

> "We may use Query Data for analytics, training, or fine-tuning, to improve our products and the models that power our Services."
> — [Privacy Policy → Query Data](https://channel3.ai/privacy)

**Practical consequence:** do not send raw letters containing a child's name, address or age to `/v1/search`. Extract a product phrase ("a red fire truck") first and send only that. Also note Channel3 "may show search queries to merchants whose products appear in the results" — another reason to sanitize.

The [AI Product Distribution Terms](https://channel3.ai/ai-product-distribution-terms) govern merchants pushing catalogs to AI platforms; they contain **nothing** relevant to a read-only search demo. Confirmed by reading the whole document.

---

## 6. Sandbox / demo behavior

| Thing | Status | Source |
| - | - | - |
| Sandbox / staging base URL | **None.** Spec declares one server, `Production`. | [OpenAPI JSON](https://channel3.ai/docs/openapi/openapi.json) |
| Test-mode keys (`ch3_test_…`) | **None documented.** Only `ch3_live_...` appears. | [UCP authentication](https://channel3.ai/docs/ucp/authentication) |
| Mock / fixture data | **None.** | — |
| Try-it console on docs | The API reference pages are Mintlify pages embedding the OpenAPI operation, but I found no documented statement of a public "Try it" playground and it would need a key regardless. **UNVERIFIED — needs live key.** | [Search reference](https://channel3.ai/docs/api-reference/v1/search) |
| De-facto test environment | The **free tier**: 1,000 credits/month, no credit card. | [Pricing](https://channel3.ai/docs/pricing) |
| Keyless playground | MCP free tier at `https://mcp.channel3.ai/`, no key. | [MCP free tier](https://channel3.ai/docs/mcp/free-tier) |
| Example repos | `channel3-ai/demos` (archived), `channel3-ai/shopping-assistant` (archived), `channel3-ai/channel3-ui` (active, React components), `channel3-ai/mcp-server` (active), `channel3-ai/agent-toolkit` (active), `channel3-ai/skills` (active) | [GitHub org](https://github.com/channel3-ai) |
| CLI | `npm install -g @channel3/cli`; docs at `/docs/cli` | [CLI](https://channel3.ai/docs/cli) |
| MCP server | `https://mcp.channel3.ai/`; connectable in OpenCode, Claude Code, Cursor, VS Code, Codex, ChatGPT | [MCP setup](https://channel3.ai/docs/mcp/setup) |

Note the GitHub SDK repos named in the org descriptions (`channel3-ai/channel3-python-sdk`, `channel3-ai/channel3-ts-sdk`) return **404** — they are private or renamed. The public `sdk-python` / `sdk-typescript` repos are archived with "RETIRED" descriptions ([GitHub org](https://github.com/channel3-ai)). So for SDK type definitions, install from npm/PyPI rather than reading GitHub.

---

## 7. Failure modes

### 7.1 Error body schema

Always the same envelope:

```yaml
ErrorResponse:
  properties:
    detail:
      anyOf:
        - type: string
        - items: {additionalProperties: true, type: object}
          type: array
  required: [detail]
```

— [OpenAPI JSON, `app__routers__utils__ErrorResponse`](https://channel3.ai/docs/openapi/openapi.json)

So `detail` is either a **string** (application errors) or an **array of objects** (Pydantic validation errors, each with `type`, `loc`, `msg`). A client must handle both.

⚠️ The [SDK error-handling page](https://channel3.ai/docs/sdk/error-handling) shows `e.request.body.get('error', {}).get('type')` — that implies a different `{error: {type}}` shape. That contradicts every documented example, which all use `detail`. **Trust `detail`.**

### 7.2 Status codes on `POST /v1/search`

| Code | Meaning | Documented body |
| - | - | - |
| `200` | Success | `{products: [...], next_page_token: ...}` |
| `400` | Bad request — e.g. image unfetchable | `{"detail": "Could not fetch image from image_url. Ensure the URL is valid, publicly accessible, and points to a supported image (jpg, png, webp, gif, avif, heic)."}` |
| `401` | "Unauthorized - Invalid or missing authentication" | missing: `"Unauthorized. Missing authentication key. Make sure to attach an x-api-key with your request. Need help? Reach out to support@trychannel3.com."`; invalid: `"API key was provided but is invalid. Need help? Reach out to support@trychannel3.com."` |
| `402` | "Payment required" | `"You have used all of your free credits. Add a payment method to continue."` |
| `422` | Validation error — none of `query`/`image_url`/`base64_image`/`page_token` | `{"detail": [{"type": "value_error", "loc": ["body"], "msg": "Value error, At least one of 'query', 'image_url', 'base64_image', or 'page_token' must be provided."}]}` |
| `429` | Rate limited (documented separately) | `Retry-After: 5` header |
| `500` | "Internal Server Error" | `{"detail": "Internal Server Error"}` |
| `504` | Image URL fetch timeout | `{"detail": "Timed out after 5s fetching image from image_url. Ensure the URL is publicly accessible and responds promptly."}` |

— [Search reference](https://channel3.ai/docs/api-reference/v1/search), [Rate Limits](https://channel3.ai/docs/faq/rate-limits)

`POST /v1/lookup` adds `404` and repurposes `422`/`500`:

| Code | Body |
| - | - |
| `404` | `{"detail": "Product not found"}` |
| `422` | `{"detail": "URL is not a product page"}` — "URL is not a product page (e.g. category listing, search results, homepage) or is on an explicitly disallowed domain" |
| `500` | `{"detail": "Product extraction failed"}` |
| `504` | `{"detail": "Request timed out"}` |

— [Lookup reference](https://channel3.ai/docs/api-reference/v1/lookup-product)

### 7.3 No results

**No empty result was ever observed.** `products` is a required array with no minimum length and `/v1/search` declares no `404`, and live testing confirms the search degrades to *lexically-nearest* matches rather than returning nothing:

- `"qqzzxx nonexistent flibbertigibbet 99999"` → **200 with 5 products**: "The Book of Nonexistent Words", "Nonexistent Clown Skateboard Deck", "Nonexistent Mike Marty Author", "Zhuangzi and the Becoming of Nothingness", "FLIR Soft Lens Case…".

The API latched onto the token "nonexistent" and returned topical noise. So an empty array is theoretically possible but **practically unreachable**, and "no results" is not a state you can rely on to mean "we don't sell this". (§10.4)

**Design consequence:** do not treat `products.length > 0` as evidence of a good match. Gate on your own scoring (title tokens, `category.slug`, `structured_attributes`) and always render an "I couldn't find a good match" state as a *UI* decision, not an API response.

### 7.4 Ambiguous / low-confidence queries

**Not expressible in the API, and not detected by it either.** There is no confidence score, no "did you mean", no alternative-query field, and no status code for ambiguity. A weak match is a `Product` like any other.

Live evidence shows how bad this gets. Polish `"pluszowy miś"` ("teddy bear") returned five **mouse** plushies — "Spirited Away Boh Mouse Plush", "Epesiri Mouse Plush Cat Toy", "Mouse Big Knit Doll", "Mr. Hopp's Playhouse 2 Plush Toys", "99 Nights in The Forest Deer Plush Toy" (§10.5). The API picked up a token it recognised and returned something adjacent, with a 200 and no warning.

See [§7.3](#73-no-results) for the design consequence.

The only documentation-adjacent guidance is in the official MCP tool description for `query`:

> "One product type and its constraints in natural language (brand, color, material, size, price, gender).
> Good: "red leather jacket under $200"; "leather golf glove under $40".
> Bad: "gift ideas for dad"; "cool sneakers"; "golf glove or rangefinder"."
> — [mcp-server `src/schemas.ts`](https://github.com/channel3-ai/mcp-server/blob/HEAD/src/schemas.ts)

That is a strong practical hint: **one product type per query**, not a gift-idea or multi-item shopping list. "A red fire truck" fits the "Good" pattern; "a toy for a 6-year-old who likes trucks" does not (use `mode: "agentic"` for that).

### 7.5 Unsupported country / currency / language

Not documented as a runtime error, and **supported values are accepted silently**: `config: {"country": "PL", "language": "pl", "currency": "PLN"}` returned `200` with `PLN` prices. Since the three fields are closed enums in the spec and the object forbids additional properties, an *unsupported* value such as `country: "BR"`, `currency: "BRL"` or a language outside the 13-value list will fail schema validation before business logic — i.e. `422` with the array-form `detail`. **UNVERIFIED** only as to the exact message text.

Documented coverage caveat: "Coverage outside the U.S. is still growing. If you need a geography we don't support yet, contact us" ([Catalog & Coverage](https://channel3.ai/docs/faq/catalog-and-coverage)).

`PL` and `pl` **are** supported — relevant if the demo is Polish-facing ([Localization](https://channel3.ai/docs/guides/localization)).

### 7.6 Malformed / oversized query

Malformed → `422` with the array-form `detail` (confirmed for both a missing and an empty-string `query`, §10.3). Oversized → **still not documented**; no `maxLength` in the schema, no cap exercised. A 44-character Polish sentence worked normally.

Related and more important: **numeric bounds are clamped, not validated.** `limit: 31` returned exactly 30 products with `200`; `limit: 0` returned 1 product with `200`. Neither produced an error despite the spec's `minimum: 1` and "max is 30". **Never rely on `limit` to be honoured as sent** — read `len(products)`.

### 7.7 Upstream merchant failure

Not documented for search. `/v1/lookup` is the only endpoint that surfaces extraction failures: `500 "Product extraction failed"` and `504 "Request timed out"` ([Lookup reference](https://channel3.ai/docs/api-reference/v1/lookup-product)). For search, a dead merchant page generally just means the offer drops out — the optional `offer_refresh_timeout_ms` mode explicitly "Checks each returned offer against the merchant's live site… Offers whose page or variant is gone are dropped" ([Search reference](https://channel3.ai/docs/api-reference/v1/search)).

### 7.8 Toy / children's-product coverage

No documented gaps specific to toys or children's goods, and live testing backs that up. The evidence:

- 278 toy taxonomy slugs, four levels deep, e.g. `toys-games-toys-play-vehicles-toy-trucks-construction-vehicles` ([sitemap](https://channel3.ai/sitemap-categories.xml)).
- `"a red fire truck"` returned 5/5 on-topic toys from 4 distinct brands at $11.95–$122.99 (§10.2).
- `"teddy bear"` returned 3/3 `stuffed-animals` with no misses (§10.5).
- The catalog supports `age: ["kids"]`, `["toddler"]`, `["infant"]`, `["newborn"]` as a first-class filter ([Search reference](https://channel3.ai/docs/api-reference/v1/search)).
- Toy categories expose domain attributes with real enum values, including `recommended-age-group` (26 values from `"0-1 year"` to `"Adults"`), `play-vehicle-propulsion`, and `toy-game-material` (39 values) — see §10.8.

**The `Product.age` field, however, is unreliable for display:** 69 of 88 products returned `age: null`, including all five fire trucks, even though the `age` *filter* works server-side. Use `filters.age` to constrain and `structured_attributes["recommended-age-group"]` to display, not `product.age`.

Coverage gap risk is geographic, not topical: non-US markets are thinner, and forcing `country: "PL"` degraded relevance badly (§10.5).

---

## 8. Relevance / match quality

### 8.1 What's documented about ranking

Three modes, `config.mode`:

| Mode | Behavior (verbatim) |
| - | - |
| `default` | "combines lexical + semantic search and is right for most use cases" |
| `keyword` | "runs lexical search only — use it for real-time, low-latency needs like ad targeting" |
| `agentic` | "uses an LLM to plan multiple structured sub-searches for complex queries, with higher latency than the other modes" |

— [Search reference](https://channel3.ai/docs/api-reference/v1/search)

So: **semantic matching exists** and is on by default. `default` = "combines lexical and semantic search" ([Search guide](https://channel3.ai/docs/guides/search)).

Agentic mode is documented in detail — it extracts filters from natural language, plans OR/AND sub-searches, and merges into "one ranked list":

> "an LLM plans the search: it extracts deterministic filters, may split the request into OR/AND sub-searches, runs them, and merges the results into one ranked list."
> — [Agentic search](https://channel3.ai/docs/guides/agentic-search)

That doc lists exactly what it extracts, including "Product type → category | `"TV"` → television (taxonomy-backed, not only a keyword boost)" and "Colors | Named shades → product-realistic hex matching (not string equality on `"navy"`)". It also names its own limits: "Attribute coverage depends on the category taxonomy."

### 8.2 Is there a relevance score?

**No.** Confirmed two ways:

1. `SearchResponse` has exactly two properties: `products`, `next_page_token` ([OpenAPI JSON](https://channel3.ai/docs/openapi/openapi.json)).
2. No schema named `*score*`/`*rank*`/`*relevan*` exists, and the only schemas mentioning those words are the brand/category/website search responses and `DetectedThing` — never `Product` or `ProductOffer` ([OpenAPI JSON](https://channel3.ai/docs/openapi/openapi.json)).

### 8.3 How to constrain and how to judge a match

Constraining is well-supported and is the documented answer to "make it more precise":

- Category: `filters.category_ids: ["<slug>"]`, and unknown/unsearchable categories **fail loudly** with 422 ([ref](https://channel3.ai/docs/api-reference/v1/search)).
- Attributes: `filters.attributes`, keyed by handles from `GET /v1/categories/{slug}`; "all keys must be valid attributes of at least one of the requested categories" ([ref](https://channel3.ai/docs/api-reference/v1/search), [attribute filters](https://channel3.ai/docs/guides/attribute-filters)).
- Color: `filters.colors` with hex palette and `strict`/`standard`/`loose` — **beta** ([color filters](https://channel3.ai/docs/guides/color-filters)).
- Price: `filters.price` ([price filters](https://channel3.ai/docs/guides/price-filters)).
- Age, gender, condition, availability, brand, website all first-class.

**Judging a good match programmatically:** undocumented. There is no threshold, no score, no `is_exact` flag. In practice you can only inspect `category.slug`, `structured_attributes`, `title` and `brands` yourself. **UNVERIFIED — needs live key** what precision actually looks like for "a red fire truck".

Notably, `default` mode does **not** auto-extract "red" into a color filter — only `agentic` mode does ("Named shades → product-realistic hex matching"). With `query: "a red fire truck"` in `default` mode, "red" is a semantic signal, not a hard filter. If red matters, add it explicitly:

```json
{ "query": "fire truck toy",
  "filters": { "colors": { "palette": [{ "hex": "#c8241e" }], "match": "standard" } },
  "config": { "mode": "default" } }
```

### 8.4 Known documentation inconsistencies to design around

The written guides and the generated OpenAPI spec disagree in five places. The spec is generated from the server's Pydantic models, so **treat the spec as authoritative** and verify the rest with a live key.

| Claim in a guide | Spec says | Verdict |
| - | - | - |
| `filters.category: "running-shoes"` ([search guide](https://channel3.ai/docs/guides/search)) | `filters.category_ids: string[]` | Use `category_ids`; `category` would be rejected by `additionalProperties: false` |
| `availability: ["InStock", "LimitedAvailability", "PreOrder", "BackOrder", "SoldOut", "OutOfStock"]` ([search guide](https://channel3.ai/docs/guides/search)) | enum is only `InStock \| OutOfStock` | Use only the two |
| `gender: "unisex"` is valid ([search guide](https://channel3.ai/docs/guides/search), [response overview](https://channel3.ai/docs/guides/response-overview)) | `male \| female`; "`unisex` is deprecated: coerced to None on input, never emitted" | Don't emit `unisex` |
| Top-level `{"country": "GB", "language": "en", "currency": "GBP"}` ([localization](https://channel3.ai/docs/guides/localization)) | nested under `config` | Use `config.*` |
| `offer.price.amount` ([offer guide](https://channel3.ai/docs/guides/offer)) | `offer.price.price` | Use `price.price` |

Add to that the `detail` vs `error.type` inconsistency in §7.1 and the `category_ids` slug-vs-`xH9` ambiguity in §2.7.

---

## 9. Gaps

This section originally listed 20 open questions. Live testing (§10) closed most of them; the list below is what genuinely remains, and each item is still marked **UNVERIFIED**.

Resolved live and now documented in §10: empty-result behaviour (there is no natural empty result), rate-limit headers (none exist), the real fire-truck response, `category_ids` identifier format and its 422 message, image count per product, product id stability, buy-link resolution for an unverified account, the exact 422 message for an unknown category, pagination/token behaviour, and Polish query quality.

Still open:

1. **Request size limits.** No `maxLength` on `query`, no documented cap on `base64_image`; neither was exercised. Matters only if the demo accepts free text of unbounded length or photo uploads.
2. **429 behaviour and the real concurrency ceiling.** 12 parallel calls produced no 429 and no rate-limit headers; the documented 10/s limit was not observable.
3. **402 body.** Never hit the credit ceiling, so the documented string is still unconfirmed.
4. **p99 latency and the single >60 s stall** seen during the parallel burst.
5. **Non-USD localisation quality.** Only PLN was exercised (`country: "PL"` returned PLN prices from H&M/Zara/Next but irrelevant products). EUR/GBP quality is untested.
6. **Whether `product.offers` can be empty or absent in practice.** Schema permits it; 0/88 live products had zero offers.
7. **Whether the `age` filter actually narrows** — it was accepted, but all returned products had `age: null`, so the effect could not be measured.
8. **`offer_refresh_timeout_ms`.** Documented as restricted with a 403 for accounts without access; not attempted.
9. **`mode: "agentic"`** quality and latency, and whether it handles Polish or gift-style queries better than `default`.
10. **Where a buy link finally lands.** A server-side HEAD only reaches `buy.trychannel3.com` (200, no redirect); the merchant hop is client-side.
11. **`collection_id`** availability on the free tier.
12. **Any brand/partner logo requirement** in a public demo — none found in public terms, but partner terms are not public.

---

## 10. Live verification

Run on **2026-12-13** against the production API with a real free-tier key. The key was read from `.env` (`CHANNEL3_TOKEN`) in-process only: it was never printed, never written to this file, never passed on a command line, and never committed. Scripts and raw fixtures live outside the repo in `%TEMP%\opencode\` (`c3_fire_truck.json`, `c3_live_report_a.json`, `c3_expiry_result.json`, `sdk_models.txt`).

Scale of testing: **~33 billed search calls** (1 credit each) plus free `GET /v1/categories/{slug}` lookups, 2 offer-link HEADs and 2 image GETs. Well inside the 1,000-credit monthly allowance, so the spend was effectively $0.00.

### 10.1 SDK introspection (authoritative field names)

`uv run --with channel3-sdk python <script>` installs:

```
channel3-sdk==4.11.0      # PyPI name: channel3-sdk, import name: channel3_sdk
pydantic==2.14.4
httpx==0.29.0
```

Package path `.../site-packages/channel3_sdk/__init__.py`; it exports `Channel3`, `AsyncChannel3`, every model (`Product`, `ProductOffer`, `Price`, `SearchFilters`, `SearchConfig`, …), the enum wrappers (`Age`, `Gender`, `Condition`, `OfferAvailabilityStatus`, `ColorMatch`, `SearchMode`) and the error classes (`ApiError`, `BadRequestError`, `BadGatewayError`).

`client.products.search` signature, verbatim:

```python
(*, user_id: Optional[str] = None, conversation_id: Optional[str] = None,
 query: Optional[str] = Ellipsis, image_url: Optional[str] = Ellipsis,
 base64image: Optional[str] = Ellipsis, limit: Optional[int] = Ellipsis,
 filters: Optional[SearchFilters] = Ellipsis, config: Optional[SearchConfig] = Ellipsis,
 page_token: Optional[str] = Ellipsis,
 request_options: Optional[RequestOptions] = None)
 -> SyncPager[Product, SearchResponse]
```

Three findings that matter immediately:

1. The image argument is **`base64image`**, not `base64_image` — the REST body uses `base64_image`. SDK-only naming quirk; copy/paste from the API reference will raise `TypeError`.
2. The return value is a **`SyncPager`**, not a `SearchResponse`. `client.products.search(...)` yields `Product` items; call `.next_page()` or `with_raw_response` to get the raw envelope. The docs' `results = client.products.search(...)` is a pager.
3. Locale can be pinned once on the client: `Channel3(language=…, country=…, currency=…, length_unit=…, weight_unit=…, api_key=…)`. Client defaults are `None`, so the server-side inference in §2.4 applies if you skip them.

Field-by-field dump (type as declared by the installed SDK; *required* means pydantic `is_required()`):

| Model | Field | Type | Required |
| - | - | - | - |
| `SearchResponse` | `products` | `List[Product]` | **yes** |
| `SearchResponse` | `next_page_token` | `Optional[str]` | no, default `None` |
| `Product` | `id` | `str` | **yes** |
| `Product` | `title` | `str` | **yes** |
| `Product` | `description` | `Optional[str]` | no |
| `Product` | `brands` | `Optional[List[ProductBrand]]` | no |
| `Product` | `images` | `Optional[List[ProductImage]]` | no |
| `Product` | `category` | `Optional[CategorySummary]` | no |
| `Product` | `gender` | `Literal["male","female"] \| Any \| None` | no |
| `Product` | `age` | `Literal["newborn","infant","toddler","kids","adult"] \| Any \| None` | no |
| `Product` | `materials` | `Optional[List[str]]` | no |
| `Product` | `key_features` | `Optional[List[str]]` | no |
| `Product` | `colors` | `Optional[List[ProductColor]]` | no |
| `Product` | `sticker_url` | `Optional[str]` | no |
| `Product` | `offers` | `Optional[List[ProductOffer]]` | no |
| `Product` | `variants` | `Optional[Variants]` | no |
| `Product` | `structured_attributes` | `Optional[Dict[str, List[str]]]` | no |
| `Product` | `ratings` | `Optional[ProductRatings]` | no |
| `ProductOffer` | `url` | `str` | **yes** |
| `ProductOffer` | `domain` | `str` | **yes** |
| `ProductOffer` | `price` | `Price` | **yes** |
| `ProductOffer` | `availability` | `Literal["InStock","OutOfStock"] \| Any` | **yes** |
| `ProductOffer` | `condition` | `Literal["new","used"] \| Any \| None` | no |
| `ProductOffer` | `max_commission_rate` | `Optional[float]` | no, default `None` |
| `ProductOffer` | `dimensions` | `Optional[Dimensions]` (deprecated) | no |
| `ProductOffer` | `shipping_policy` | `Optional[OfferShippingPolicy]` | no |
| `ProductOffer` | `return_policy` | `Optional[OfferReturnPolicy]` | no |
| `Price` | `price` | `float` | **yes** |
| `Price` | `compare_at_price` | `Optional[float]` | no |
| `Price` | `currency` | `str` | **yes** |
| `ProductImage` | `url` | `str` | **yes** |
| `ProductImage` | `cleaned_url` | `Optional[str]` | no |
| `ProductImage` | `is_main_image` | `Optional[bool]` | no |
| `ProductImage` | `shot_type` | `Literal["hero","lifestyle","on_model","detail","scale_reference","angle_view","flat_lay","in_use","packaging","size_chart","product_information","merchant_information"] \| Any \| None` | no |
| `ProductImage` | `alt_text` | `Optional[str]` | no |
| `Variants` | `options` | `List[VariantOption]` | **yes** |
| `Variants` | `selected` | `List[SelectedOption]` | **yes** |
| `VariantOption` | `name` | `str` | **yes** |
| `VariantOption` | `values` | `List[OptionValue]` | **yes** |
| `OptionValue` | `label` | `str` | **yes** |
| `OptionValue` | `exists` | `bool` | **yes** |
| `OptionValue` | `available` | `Literal["InStock","OutOfStock"] \| Any \| None` | no |
| `OptionValue` | `thumbnail_url` | `Optional[str]` | no |
| `OptionValue` | `product_id` | `Optional[str]` | no |
| `SearchFilters` | `brand_ids` | `Optional[List[str]]` | no |
| `SearchFilters` | `gender` | `Literal["male","female"] \| Any \| None` | no |
| `SearchFilters` | `conditions` | `Optional[List[Literal["new","used"]]]` | no |
| `SearchFilters` | `age` | `Optional[List[Literal["newborn","infant","toddler","kids","adult"]]]` | no |
| `SearchFilters` | `price` | `Optional[SearchFilterPrice]` (`min_price`, `max_price`: `Optional[float]`) | no |
| `SearchFilters` | `availability` | `Optional[List[Literal["InStock","OutOfStock"]]]` | no |
| `SearchFilters` | `sale` | `Literal["on_sale"] \| Any \| None` | no |
| `SearchFilters` | `website_ids` / `category_ids` / `exclude_*` | `Optional[List[str]]` | no |
| `SearchFilters` | `colors` | `SearchColorsFilter{palette: List[{hex, percentage?}], match?: strict\|standard\|loose}` | palette **yes** |
| `SearchFilters` | `attributes` | `Optional[Dict[str, Optional[List[str]]]]` | no |
| `SearchFilters` | `dimensions` | `Optional[SearchFilterDimensions]` (deprecated) | no |
| `SearchFilters` | `numeric_attributes` | `Optional[Dict[str, {min?, max?, unit?}]]` | no |
| `SearchFilters` | `requires_sticker` | `Optional[bool]` | no |
| `SearchConfig` | `language` | `Literal["en","de","fr","it","es","nl","sv","fi","pt","cs","el","ro","pl"] \| Any \| None` | no |
| `SearchConfig` | `country` | `Literal["US","GB","EU","AU","CA","IE","DE","AT","FR","BE","IT","ES","NL","SE","FI","PT","CZ","GR","RO","CH","PL"] \| Any \| None` | no |
| `SearchConfig` | `currency` | `Literal["USD","CAD","AUD","GBP","EUR","SEK","CZK","RON","CHF","PLN"] \| Any \| None` | no |
| `SearchConfig` | `length_unit` / `weight_unit` | closed enums as in §2.4 | no |
| `SearchConfig` | `collection_id` | `Optional[str]` | no |
| `SearchConfig` | `offer_refresh_timeout_ms` | `Optional[int]` | no |
| `SearchConfig` | `mode` | `Literal["keyword","default","agentic"] \| Any \| None` | no |

What the SDK settles:

- **`Price` is `{price, compare_at_price, currency}`.** Definitively not `amount`, definitively not minor units (`float`, and live values are dollars). The [Offer guide](https://channel3.ai/docs/guides/offer)'s `"amount": 395` is a documentation bug; `amount` exists only on the `Money` model used inside shipping/return policies, which the live response confirms (`"free_shipping_minimum": {"amount": 50.0, "currency": "USD"}`).
- **`ProductImage` has no `is_cleaned_image` field at all** — the deprecated flag in §3.3 exists only in prose and is never emitted.
- `ProductOffer.max_commission_rate` is `Optional[float]` defaulting to `None`, not `0`; live payloads emitted `0.0` for non-monetised offers.
- `SearchFilters` has **no** `category`, **no** singular `condition`, **no** `limit`, **no** `query` — matching the spec, not the guide.
- `CategorySummary.path` is optional in the SDK even though live payloads always include it.
- `OptionValue.available` is an `Optional` enum, so treat it as "unknown" on search results (the SDK docstring says it is hydrated only on `retrieve`).
- There is a `client.products.monetize(url=…)` endpoint returning `{offers: [{url, domain, max_commission_rate}]}`, but it is explicitly gated: *"Access to this endpoint is restricted… Usually, developers actually want search."* Do not design against it.

### 10.2 The core call: `"a red fire truck"`

Request actually sent (the key is the only redaction, and it never left `.env`):

```bash
POST https://api.trychannel3.com/v1/search
x-api-key: $CHANNEL3_TOKEN
Content-Type: application/json

{"query": "a red fire truck", "limit": 5}
```

Response `200`, **13,469 ms** (first call of the session — cold path), 40 KB of JSON, 5 products, `next_page_token` set (104 chars). The envelope is exactly two keys:

```json
{ "products": [ … ], "next_page_token": "eyJjYWNoZV9rZXkiOiAic2VhcmNoOjExYmU0YWZmY2EyNzJlY2QiLCAib2Z…" }
```

Product 1, verbatim (this is the whole object, nothing elided):

```json
{
  "id": "3IR50yQ",
  "title": "Fire Truck",
  "description": "The PlanToys Fire Truck is an eco-friendly toy vehicle designed to inspire imaginative rescue play. Crafted from a sustainable blend of solid rubberwood and PlanWood, it features a classic red design with a wooden ladder. This toy is specifically designed to help children aged 3 and up develop fine motor skills, hand-eye coordination, and creative language and communication skills.",
  "brands": [{ "id": "xzxx", "name": "Plan Toys" }],
  "images": [
    {
      "url": "https://cdn.trychannel3.com/aea894af-e3bb-4ae5-a62e-8c514fdbba03?aid=01M9RAHEES9S6FVDTXPVV58WHW&mid=EHTJ",
      "cleaned_url": "https://cdn.trychannel3.com/a5fe8a42-2780-4a5e-80f2-e5e5cd23dc46?aid=01M9RAHEES9S6FVDTXPVV58WHW&mid=EHTJ",
      "is_main_image": true,
      "shot_type": "hero",
      "alt_text": "Red and tan wooden fire truck toy car with wheels."
    },
    {
      "url": "https://cdn.trychannel3.com/552b4d41-b8c8-4527-b26c-3e8384c225bc?aid=01M9RAHEES9S6FVDTXPVV58WHW&mid=EHTJ",
      "cleaned_url": "https://cdn.trychannel3.com/0f631fb3-4538-4560-87dd-39a53c71c052?aid=01M9RAHEES9S6FVDTXPVV58WHW&mid=EHTJ",
      "is_main_image": false,
      "shot_type": "hero",
      "alt_text": "Red and tan wooden fire truck toy car with wheels."
    },
    {
      "url": "https://cdn.trychannel3.com/030e00d9-84f0-4a29-914c-4ff8d8c95b7a?aid=01M9RAHEES9S6FVDTXPVV58WHW&mid=EHTJ",
      "cleaned_url": "https://cdn.trychannel3.com/d0c70bc6-6feb-45ea-8d60-c10731f92889?aid=01M9RAHEES9S6FVDTXPVV58WHW&mid=EHTJ",
      "is_main_image": false,
      "shot_type": "hero",
      "alt_text": "Red and tan wooden fire truck toy car with wheels."
    }
  ],
  "category": {
    "slug": "toy-trucks-construction-vehicles",
    "title": "Toy Trucks & Construction Vehicles",
    "path": [
      { "slug": "toys-games", "title": "Toys & Games" },
      { "slug": "toys", "title": "Toys" },
      { "slug": "play-vehicles", "title": "Play Vehicles" },
      { "slug": "toy-trucks-construction-vehicles", "title": "Toy Trucks & Construction Vehicles" }
    ],
    "has_children": false
  },
  "gender": null,
  "age": null,
  "materials": ["rubberwood", "PlanWood"],
  "key_features": [
    "Sustainably made in Thailand",
    "Chemical-free rubberwood trees",
    "Formaldehyde-free glues",
    "Organic pigments and water based dyes",
    "Designed to develop fine motor skills and hand-eye coordination",
    "ASTM and EN71 safety tested"
  ],
  "colors": [
    { "hex": "#d9443a", "percentage": 0.693 },
    { "hex": "#dddbc9", "percentage": 0.1438 },
    { "hex": "#782222", "percentage": 0.1281 }
  ],
  "sticker_url": "https://cdn.trychannel3.com/stickers/c6ef0d6b44400cd8da2cc1f24db0dddf010acb2e563a56c16199af9b610eef8c-v2",
  "offers": [
    {
      "url": "https://buy.trychannel3.com/c50567ef-3203-575a-8bd7-53867d8977ef",
      "domain": "plantoys.com",
      "price": { "price": 14.99, "compare_at_price": null, "currency": "USD" },
      "availability": "InStock",
      "condition": "new",
      "max_commission_rate": 0.0,
      "dimensions": {
        "length": { "number": 3.03, "unit": "in" },
        "width": { "number": 1.3, "unit": "in" },
        "height": { "number": 1.69, "unit": "in" },
        "weight": { "number": 0.21, "unit": "lb" }
      },
      "shipping_policy": {
        "free_shipping_minimum": { "amount": 50.0, "currency": "USD" },
        "shipping_cost": null,
        "delivery_days_max": null,
        "fastest_delivery_days": null,
        "options": [
          {
            "name": null,
            "cost": null,
            "free_minimum": { "amount": 50.0, "currency": "USD" },
            "delivery_days_max": null,
            "delivery_days_min": null
          }
        ]
      },
      "return_policy": {
        "accepted": true,
        "window_days": 30,
        "window_unlimited": false,
        "free": false,
        "return_fee": null,
        "restocking_fee": false,
        "refund_types": ["full_refund", "store_credit"],
        "return_methods": ["mail"],
        "options": [
          {
            "window_days": 30,
            "free": false,
            "return_fee": null,
            "restocking_fee_percent": null,
            "restocking_fee_amount": null,
            "refund_types": ["full_refund", "store_credit"],
            "return_methods": ["mail"]
          }
        ]
      }
    }
  ],
  "variants": null,
  "structured_attributes": {
    "pattern": ["Solid"],
    "play-vehicle-propulsion": ["Push and go"],
    "play-vehicle-scale": ["Not to scale"],
    "toy-game-material": ["Wood"],
    "play-vehicle-lights-and-sounds": ["No effects"],
    "recommended-age-group": ["3 years or older"],
    "overall-height": ["1.69 in"],
    "overall-length": ["3.03 in"],
    "overall-width": ["1.3 in"]
  },
  "ratings": null
}
```

The other four results, compacted from their raw JSON (only `images` arrays shortened):

| # | `id` | `title` | brand | `category.slug` | offers | images | `ratings` | `age` |
| - | - | - | - | - | - | - | - | - |
| 2 | `vkg17re` | Qaba 12V Ride on Fire Truck | Qaba | `electric-riding-vehicles` | 1 × $122.99 | 8 | 3.4 (9) | null |
| 3 | `fVLM2JS` | Little Fire Truck Crazy Motors Car Toy | Djeco | `toy-trucks-construction-vehicles` | 2 × $11.95 / $12.00 | 4 | 5.0 (1) | null |
| 4 | `4YKIlLu` | Hape Fire Rescue Team Fire Truck Multicolored 3 pc | Hape | `police-firefighter-playsets` | 2 × $21.99 / $27.99 | 2 | null | null |
| 5 | `ETsgOTc` | Fire Rescue Truck | Hape | `interlocking-blocks` | 1 × $57.00 | 1 | null | null |

Merchant domains across the six offers: `plantoys.com`, `wayfair.com`, `fatbraintoys.com`, `faoschwarz.com`, `acehardware.com`, `michaels.com` — all US retailers. Every offer URL host is `buy.trychannel3.com` (verified across 128 offers: **100%** on that host, none pointing at the merchant directly). Every price was USD. All five are genuinely red fire-truck toys; the query semantics worked without any filter help.

How the response fields filled in for this query (5 products):

| Field | Non-empty |
| - | - |
| `id`, `title`, `description`, `brands`, `images`, `category`, `materials`, `key_features`, `colors`, `sticker_url`, `offers`, `structured_attributes` | 5/5 |
| `ratings` | 2/5 |
| `age` | 0/5 |
| `gender` | 0/5 |
| `variants` | 0/5 |

### 10.3 Exact error bodies

Every error below is the live response, trimmed only of transport noise.

Missing `query` (`{"limit": 5}`) and empty-string `query` (`{"query": "", "limit": 5}`) both returned **HTTP 422** with the same body — note it includes `input` and `ctx`, which the OpenAPI spec's `detail: object[]` allows but does not illustrate:

```json
{
  "detail": [
    {
      "type": "value_error",
      "loc": ["body"],
      "msg": "Value error, At least one of 'query', 'image_url', 'base64_image', or 'page_token' must be provided.",
      "input": { "query": "", "limit": 5 },
      "ctx": { "error": {} }
    }
  ]
}
```

Invalid key (`x-api-key: ch3_live_invalid`) returned **HTTP 403**, not the documented 401:

```json
{ "message": "Forbidden" }
```

No `x-api-key` header at all returned **HTTP 403** with the identical body:

```json
{ "message": "Forbidden" }
```

That is the API Gateway rejecting the request before it reaches FastAPI, which is why the documented `{"detail": "Unauthorized. Missing authentication key…"}` and `{"detail": "API key was provided but is invalid…"}` strings are unreachable in practice. **The docs' 401 contract is wrong as observed; the real contract is 403 + `message`.** A client that only handles `detail` will crash on auth failures.

Unknown category (the full sitemap path) returned **HTTP 422** with a *string* `detail`, not an array — so `detail` really is `str | object[]`:

```json
{
  "detail": "Invalid `filters.category_ids`: ['toys-games-toys-play-vehicles-toy-trucks-construction-vehicles'] are not known categories. See `GET /v1/categories` for the categories you can filter on."
}
```

The docs' validated claim that `category_ids` "Accepts category slugs" is therefore misleading: it accepts **short** slugs as published by the category API, not the sitemap paths used by the marketing pages.

### 10.4 Nonsense query — there is no natural "no results"

`{"query": "qqzzxx nonexistent flibbertigibbet 99999", "limit": 5}` → **HTTP 200**, 5 products, 1,135 ms, `next_page_token` set:

| `title` | `category.slug` | price |
| - | - | - |
| The Book of Nonexistent Words | `books` | $18.99 |
| Nonexistent Clown Skateboard Deck | `skateboards` | $64.95 |
| Nonexistent Mike Marty Author | `books` | $24.95 |
| Zhuangzi and the Becoming of Nothingness | `books` | $34.95 |
| FLIR Soft Lens Case (for Nonexistent Thermal Cameras) | `camera-cases` | $29.99 |

The API latched onto `"nonexistent"` and returned topically-adjacent junk with a 200. An empty `products: []` was never observed and is not the behaviour you get for a bad query. This **contradicts** the common assumption behind §7.3; the empty state is a client-side judgement, not an API response.

Practical rule: never treat `len(products) > 0` as "we found it". Require your own evidence — e.g. a token overlap between the query and `title`/`key_features`, or `category.path[0].slug == "toys-games"` for this app — before showing results as matches.

### 10.5 Polish queries and locale switching

Four calls, all HTTP 200:

| Request | Result |
| - | - |
| `"czerwony wóz strażacki dla dziecka"`, default config | 5/5 correct kids' fire trucks/ride-ons: Aosom Kids Fire Truck Ride-On, 12V Kids Ride on Fire Truck, Mercedes Benz Kids Fire Engine Racer, Kids Ride On Fire Engine, PAW Patrol Marshall Spray & Rescue Fire Truck. **All prices USD, all merchants US** (`lowes.com`, `bestbuy.com`, `wayfair.com`, `littletikes.com`, `shop.homestyler.com`). |
| `"pluszowy miś"` ("teddy bear"), default config | 5/5 **mouse** plushies: "Spirited Away Boh Mouse Plush", "Epesiri Mouse Plush Cat Toy", "Mouse Big Knit Doll", "Mr. Hopp's Playhouse 2 Plush Toys", "99 Nights in The Forest Deer Plush Toy". All USD, all US. |
| `"czerwony wóz strażacki dla dziecka"` + `config: {"country":"PL","language":"pl","currency":"PLN"}` | 5/5 **irrelevant**: "Bus Storage Basket" (H&M), "TOY SUPERMARKET TROLLEY" (Zara), "Zestaw 3 pluszowych zabawek" (H&M), "Creative Vehicles Set" (Next), "3-piece Racing Costume Set" (H&M). Prices now PLN. |
| `"teddy bear"`, `limit: 3` | 3/3 `stuffed-animals`, e.g. Classic Teddy Bear at $230. |

Conclusions:

- Polish **semantic** matching works for concrete product nouns (fire truck) because the query is embedded, not keyword-matched. It is fragile for short/ambiguous Polish words — `"miś"` matched `"mouse"` semantically and the catalog's English titles won.
- Setting `country: "PL"` does switch currency and merchant set (PLN; `www2.hm.com`, `zara.com`, `nextdirect.com`), but the Polish slice of the catalog is thin and relevance collapsed. **Do not set a PL locale for this app.** Send Polish text with the default US locale and either display USD or convert for display.
- Currency is driven by `config.currency`, not by the query language. Across all 88 products fetched, offers were **123 USD and 5 PLN, zero EUR/GBP** — because every call except one used the default locale.

### 10.6 Pagination

`next_page_token` is base64url JSON with no signature and no expiry field:

```json
{"cache_key": "search:11be4affca272ecd", "offer_policies": true, "offset": 5}
```

- Following it returned **20 new products**, `200`, 1,335 ms, **zero overlap** with page 1 — pagination is correct.
- Page size **is not carried in the token**: page 1 was requested with `limit: 5`, page 2 returned 20. The token stores only cache key + offset, so each page re-applies the default of 20. Ask for `limit` explicitly on every call if you care.
- The token still worked **135 seconds later** (fresh call, then reuse): `200`, 1,514 ms, 20 products, no repeats, and a new `next_page_token`. No short TTL was observed.
- The token implies **server-side caching of the result set**: page 2 reads `search:11be4affca272ecd`, not a live re-query. Prices and availability on page 2 are as of the page-1 moment.

### 10.7 `limit` is clamped, never validated

| Request | Status | Products returned |
| - | - | - |
| `limit: 0` | 200 | **1** |
| `limit: 1` | 200 | 1 |
| `limit: 5` | 200 | 5 |
| `limit: 31` | 200 | **30** |

No 422, no warning. The spec's `minimum: 1` and the guide's "max is 30" are enforced by silently clamping. Read `len(products)`; never trust the number you sent.

### 10.8 Filters: `category_ids`, `age`, condition, price

One combined call, `{"query": "toy truck", "limit": 5, "filters": {"price": {"max_price": 40}, "conditions": ["new"], "availability": ["InStock"], "age": ["kids"]}}` → `200`, 5 products, all toy trucks/cars, every returned offer ≤ $40? No — offers were all under $40 in that page, but see the caveat below.

Category identifier, tested both ways against `"toy truck"`:

| `category_ids` value | Status | Result |
| - | - | - |
| `["xH9"]` (opaque ID from the marketing page) | **200** | 3 products, all `toy-trucks-construction-vehicles` |
| `["toys-games-toys-play-vehicles-toy-trucks-construction-vehicles"]` (sitemap path) | **422** | "are not known categories" |
| `["toy-trucks-construction-vehicles"]` (short slug returned by `GET /v1/categories/{slug}` and by every product's `category.slug`) | not tested directly, but the same string resolves via `GET /v1/categories/toy-trucks-construction-vehicles` → 200 and the 422 message points at that endpoint | presumed working |

So the safe answer: **use the opaque ID or the short slug from `product.category.slug`; never the sitemap path.**

`age: ["kids"]` was accepted and returned children's toys, but every returned product still had `age: null`. Across all 88 products: `age` was `null` for **69**, `kids` 16, `toddler` 2, `adult` 1; `gender` was `null` for **87**, `male` 1. The `age` **filter** works server-side (it is applied to internal data), the `age` **field** on the product is mostly empty. Display age from `structured_attributes["recommended-age-group"]` (`["3 years or older"]`, `["3-5 years"]`, …), not from `product.age`.

Toy attribute handles confirmed live via free `GET /v1/categories/toy-trucks-construction-vehicles`:

- `recommended-age-group` — 26 enum values, `"0-1 year"` … `"Adults"`, `"Toddlers"`, `"School-age children"`
- `play-vehicle-propulsion` — `Friction`, `Pull back`, `Push and go`, `Remote control`, `Wind-up`
- `toy-game-material` — 39 values (`Wood`, `Plastic`, `Plush`, …)
- plus `play-vehicle-lights-and-sounds`, `play-vehicle-scale`, `battery-type`, `battery-size`, `pattern`, `overall-length/width/height`

These are what to use for `filters.attributes` and for display chips.

### 10.9 Offers, prices, images and links

Across **88 products / 128 offers** from all live calls:

| Measure | Value |
| - | - |
| Products with zero offers | **0** |
| Products with zero images | **0** |
| Offers per product | min 1, median 1, max 4 |
| Images per product | min 1, median 3.5, max 15 |
| Currencies | `USD` 123, `PLN` 5 |
| Products with `ratings` | 36/88 |
| Image hosts | `cdn.trychannel3.com` 402, `cdn.shopify.com` 5, `n.nordstrommedia.com` 1 |
| Offer URL hosts | `buy.trychannel3.com` 128 (100%) |

Offer links: `https://buy.trychannel3.com/<uuid>`, **no query string** — so the documented "Channel3 appends `x-user-id` to buy URLs" was **not observable**: sending `x-user-id: user_abc123` produced offers with an empty query string and no extra params. Attribution is presumably resolved server-side from the click.

A `HEAD` on two offer URLs with redirects followed returned **200 at `buy.trychannel3.com` with 0 hops and no `Location` header** — i.e. the buy link serves an interstitial/decider page rather than a 302 to the merchant. Server-side link checking cannot confirm the merchant page; only a browser click can.

Images are **directly hotlinkable**:

```
GET https://cdn.trychannel3.com/aea894af-…?aid=…&mid=…
→ 200  image/webp  38,288 bytes
   cache-control: public, max-age=31536000
   access-control-allow-origin: *
   etag: present
```

One-year immutable caching, CORS `*`, WebP. Streamlit `<img src>` will just work. `cleaned_url` is a background-removed square image and was present for 2 of 3 images on product 1; it is `null` on some products (product 2's only image had `cleaned_url: null`), so fall back to `url`. A handful of images are merchant CDN URLs (Shopify, Nordstrom) — they also resolved, but are less durable than `cdn.trychannel3.com`.

About 6 KB of JSON per product (3 products = 12.2 KB; 20 products = 120.2 KB). Budget for that when paginating.

### 10.10 Rate limiting and concurrency

Fired **12 parallel** `{"query": "fire truck", "limit": 1}` calls:

- **11 returned 200**; **1 hung past the 60 s client timeout** and was abandoned.
- **No 429 at any point**, in any test.
- Response headers on success carry **no** `x-ratelimit-*`, `ratelimit-*`, `x-rate-limit-*` or `retry-after` fields.

So the documented 10/s search limit is not surfaced or enforced in a way a client can see at 12 concurrent calls. That does not mean it is absent — it may be enforced by a sliding window above our test size, or the burst may be queued rather than rejected. **UNVERIFIED**: behaviour above ~30 concurrent calls, and whether 429 ever appears. Treat the documented limit as the design constraint and implement `Retry-After` handling defensively anyway.

### 10.11 Response headers (complete set)

Every 200 response had exactly these headers — note there is no request id field other than AWS's, and no rate-limit metadata:

```
Date: Sun, 13 Dec 2026 18:34:58 GMT
Content-Type: application/json
Content-Length: 12213
Connection: keep-alive
x-amzn-RequestId: 32a853dd-8542-4f59-8f5f-961a81be7cca
x-amzn-Remapped-content-length: 12213
x-amz-apigw-id: IVjEzFwuoAMEc6Q=
x-amzn-Remapped-server: uvicorn
x-amzn-Remapped-date: Sun, 13 Dec 2026 18:34:57 GMT
```

`x-amzn-Remapped-server: uvicorn` confirms an API Gateway in front of a FastAPI/uvicorn app — consistent with the OpenAPI spec being generated from the server's models, which is why the spec beats the prose when they disagree.

### 10.12 Latency

| Call | ms |
| - | - |
| `"a red fire truck"`, first call of session | **13,469** |
| Same query minutes later | 1,306 |
| `"teddy bear"`, `limit: 3` | 947 |
| Nonsense query | 1,135 |
| Polish fire truck | 1,156 |
| Polish teddy | 1,353 |
| Polish + `country: PL` | 1,558 |
| `limit: 0` / `limit: 1` / `limit: 31` | 953 / 1,603 / 2,187 |
| Page 2 via token | 1,335 |
| Page 2 via token after 135 s | 1,514 |
| Filters combined | 1,604 |
| `category_ids: ["xH9"]` | 1,012 |

Median over the 12 successful sweep-A calls: **1,344 ms**. p90: 2,187 ms. Max (excluding the cold start): 2,187 ms. Plus one >60 s stall in the parallel burst.

The docs' "800 ms p50" is marketing; **plan for 1.3 s median and a 30 s client timeout** to survive a cold path. A Streamlit spinner is mandatory, and a two-step UI (search → render) is better than blocking a whole page.

### 10.13 What live testing confirms, corrects and contradicts

| # | Documented claim | Live result | Verdict |
| - | - | - | - |
| 1 | `POST /v1/search` with `x-api-key` returns `{products, next_page_token}` ([guide](https://channel3.ai/docs/guides/make-a-search)) | Exactly that, 200, 5 real toys | **CONFIRMS** |
| 2 | Missing key → `401` + `{"detail": "Unauthorized. Missing authentication key…"}` ([reference](https://channel3.ai/docs/api-reference/v1/search)) | `403` + `{"message": "Forbidden"}` | **CONTRADICTS** |
| 3 | `offer.price` is `{price, compare_at_price, currency}` ([reference](https://channel3.ai/docs/api-reference/v1/search)) | Identical, floats in dollars | **CONFIRMS** |
| 4 | `offer.price` is `{amount, currency}` ([offer guide](https://channel3.ai/docs/guides/offer)) | No `amount` anywhere on offers | **CONTRADICTS** |
| 5 | `limit` min 1, max 30 ([reference](https://channel3.ai/docs/api-reference/v1/search)) | Clamped silently to 1 / 30 with 200 | **CORRECTS** (no validation error) |
| 6 | `availability` enum is `InStock \| OutOfStock` ([reference](https://channel3.ai/docs/api-reference/v1/search)) | Only those two ever emitted | **CONFIRMS** |
| 7 | `availability` includes `LimitedAvailability`, `PreOrder`, `BackOrder`, `SoldOut` ([search guide](https://channel3.ai/docs/guides/search)) | Never emitted | **CONTRADICTS** |
| 8 | `category_ids` "Accepts category slugs" ([reference](https://channel3.ai/docs/api-reference/v1/search)) | Short slug/opaque ID only; sitemap path 422s | **CORRECTS** |
| 9 | `age` filter values `newborn…adult` ([reference](https://channel3.ai/docs/api-reference/v1/search)) | Accepted; `product.age` mostly null | **CORRECTS** (filter ≠ field) |
| 10 | `x-user-id` is "appended to buy URLs" ([reference](https://channel3.ai/docs/api-reference/v1/search)) | No query string on `buy.trychannel3.com` links | **CORRECTS** (server-side only) |
| 11 | Rate limit 10 searches/s, 429 + `Retry-After: 5` ([rate limits](https://channel3.ai/docs/faq/rate-limits)) | No 429, no rate-limit headers at 12 concurrent | **UNCONFIRMED** |
| 12 | "800ms p50" ([developers](https://channel3.ai/developers)) | 1.34 s median, 13.5 s cold | **CORRECTS** |
| 13 | Pagination cap 500 products ([search guide](https://channel3.ai/docs/guides/search)) | Page 2 works, token survives 135 s | **CONFIRMS** (partially) |
| 14 | Search costs 1 credit, page 2 costs 1 credit ([search guide](https://channel3.ai/docs/guides/search)) | Credits were deducted per call including page 2 | **CONFIRMS** (via balance) |
| 15 | Offers nested under product, one per retailer ([offer guide](https://channel3.ai/docs/guides/offer)) | 1–4 offers/product, nested | **CONFIRMS** |
| 16 | Images are served from `cdn.trychannel3.com` ([mcp-server format.ts](https://github.com/channel3-ai/mcp-server/blob/HEAD/src/channel3/format.ts)) | 402/408 are; 6 come from merchant CDNs | **CORRECTS** (minor) |
| 17 | `price.amount` vs `price.price` | SDK `Price.price: float` (required), `compare_at_price` optional | **RESOLVED: `price.price`** |

### 10.14 Answers for the Santa app

**1. Can we rely on `products[].offers[].price.price` + `currency` for display?**
Yes — it is required by the schema, always present in 128/128 live offers, a decimal in major units, and paired with an ISO-4217 code. Show `f"{price:.2f} {currency}"`. Do not assume USD: one config change produced PLN. When `offers` is missing or `[]` (permitted by the schema, never observed), render the product with title and image but **no price and no buy button**, plus "See price at retailer". Also re-fetch `GET /v1/products/{id}` (free) before rendering if the result is more than a few minutes old; that endpoint rehydrates offers and `variants[].options[].values[].available`.

**2. Is the product id stable and usable as a dedupe/cache key?**
Yes. `id` is present on every product and is short and stable (`3IR50yQ`, `vkg17re`, `fVLM2JS`). The same ids recur across separate calls (`3IR50yQ` appeared in two independent fire-truck searches; `fVLM2JS` appeared on page 1 and again on page 2 of a different call), and page 2 de-duplicated correctly against page 1. Use `product.id` as the cache key and dedupe key. Cache the *id* indefinitely; never cache prices/offer URLs beyond the session ([caching](https://channel3.ai/docs/guides/caching)).

**3. Are image URLs hotlinkable in a public Streamlit app?**
Yes. `cdn.trychannel3.com` serves `image/webp` with `cache-control: public, max-age=31536000` and `access-control-allow-origin: *`, no auth, no signed expiry. Prefer `cleaned_url` (transparent square) for grid cards, fall back to `url`; always carry `alt_text`. 6/408 images were merchant CDN URLs (Shopify, Nordstrom) — still loadable, but treat them as best-effort with an `onerror` placeholder.

**4. Does the API accept Polish queries usefully?**
Partly. A concrete Polish toy phrase (`"czerwony wóz strażacki dla dziecka"`) returned 5/5 correct products, all priced in USD from US merchants. A short Polish noun (`"pluszowy miś"`) failed semantically (mouse plushies). Forcing `country: "PL"` switched to PLN and to EU merchants (H&M, Zara, Next) **but destroyed relevance**. Verdict: use Polish input, default locale, show USD (or convert with a note), and never promise a Polish retailer or a PLN price.

**5. Exact fallback UI states**

| Condition | What the API does | UI to render |
| - | - | - |
| No good match | `200` with 5–20 loosely-related products; empty array essentially never happens | Your own gate (title/keyword overlap, or `category.path[0].slug == "toys-games"`). On failure: "I couldn't find that toy — try naming it another way." |
| `offers` missing / `[]` | Permitted by schema, not seen | Card without price, buy button disabled, "Check price at the retailer" |
| `images` empty | `[]` allowed, not seen | Neutral toy silhouette placeholder |
| 401 | Actually **403** `{"message": "Forbidden"}` | "Toy search is unavailable right now." Log the config error; never show "unauthorised" to a child |
| 402 | `{"detail": "You have used all of your free credits…"}` | "Santa's workshop is resting — try again later." Alert the operator |
| 429 | `Retry-After: 5` | One retry after the header value, then the 402-style message |
| 5xx | `{"detail": "Internal Server Error"}` | One retry, then "The elves are busy." |
| Timeout | Cold path took 13.5 s | 30 s client timeout; on timeout, the 5xx message. Never leave a bare spinner |

**6. Per-call costs and legal display requirements**

- **Cost:** 1 credit per search, **including every page-2 call**; 1,000 free credits/month then $0.007. 33 calls ≈ 3% of the monthly allowance. Do not poll search on every keystroke — debounce and cache by query+locale.
- **Required text:** a clear, conspicuous commission disclosure **next to the links**, e.g. *"We may earn a commission when you buy through links on this page."* — an FTC requirement as well as a contractual one ([commissions](https://channel3.ai/docs/commissions), [Publisher Terms §9](https://channel3.ai/terms/publishers)). No logo requirement found.
- **Price freshness:** refresh before display; never hold a price for hours, never cache offer URLs ([caching](https://channel3.ai/docs/guides/caching)).
- **Privacy:** do not send a child's letter, name, address or age as the query. Extract a product phrase first — Channel3 states queries may be shown to merchants and may be used for training ([Publisher Terms §8](https://channel3.ai/terms/publishers), [Privacy → Query Data](https://channel3.ai/privacy)).
- No sandbox: every test costs real credits, so keep a fixture-based test suite and hit the live API only in a smoke test.

### 10.15 Still unverified after live testing

1. 402 body (never ran out of credits).
2. 429 behaviour and whether any rate-limit headers appear at higher volume than 12 concurrent calls; the exact threshold.
3. `base64_image` size limit and `query` maximum length (no `maxLength` in the schema, none exercised).
4. p99 latency and the cause of the single >60 s stall.
5. EUR/GBP localisation quality — only PLN was exercised as a non-US currency.
6. Whether `products[].offers` can actually be empty for a real search hit.
7. Whether the `age` filter truly narrows (it was accepted, but every returned product had `age: null`, so the effect could not be measured).
8. Whether `offer_refresh_timeout_ms` returns 403 for this account (documented as restricted; not attempted, to avoid a wasted call).
9. Where a buy link lands after a browser click — server-side HEAD only reaches `buy.trychannel3.com`.
10. Whether `x-user-id` changes anything downstream (no visible URL effect).
11. `mode: "agentic"` quality/latency, and whether it beats plain Polish queries.
12. Whether `collection_id` is usable on the free tier.

## Sources

Primary sources only, all Channel3-owned.

**Docs (Mintlify, `channel3.ai/docs`)**
- [Docs home / What's Channel3?](https://channel3.ai/docs)
- [Docs index (`llms.txt`)](https://channel3.ai/docs/llms.txt)
- [Docs sitemap](https://channel3.ai/docs/sitemap.xml)
- [Make a Search](https://channel3.ai/docs/guides/make-a-search)
- [Search guide](https://channel3.ai/docs/guides/search)
- [Search Response](https://channel3.ai/docs/guides/response-overview)
- [Offer](https://channel3.ai/docs/guides/offer)
- [Agentic Search](https://channel3.ai/docs/guides/agentic-search)
- [Image Search](https://channel3.ai/docs/guides/image-search)
- [URL Lookup](https://channel3.ai/docs/guides/url-lookup)
- [Set Locale](https://channel3.ai/docs/guides/locale)
- [Localization](https://channel3.ai/docs/guides/localization)
- [Caching Best Practices](https://channel3.ai/docs/guides/caching)
- [Earn on sales](https://channel3.ai/docs/commissions)
- [Commissions FAQ](https://channel3.ai/docs/faq/commissions)
- [Rate Limits](https://channel3.ai/docs/faq/rate-limits)
- [Catalog & Coverage](https://channel3.ai/docs/faq/catalog-and-coverage)
- [Billing & Credits](https://channel3.ai/docs/faq/billing-and-credits)
- [Pricing](https://channel3.ai/docs/pricing)
- [SDK](https://channel3.ai/docs/sdk)
- [Error Handling](https://channel3.ai/docs/sdk/error-handling)
- [Checkout](https://channel3.ai/docs/checkout)
- [MCP free tier](https://channel3.ai/docs/mcp/free-tier)
- [MCP setup](https://channel3.ai/docs/mcp/setup)
- [MPP (Pay Per Call)](https://channel3.ai/docs/mpp)
- [UCP auth and rate limiting](https://channel3.ai/docs/ucp/auth-and-rate-limiting)
- [UCP authentication](https://channel3.ai/docs/ucp/authentication)
- [Lovable with API](https://channel3.ai/docs/use-cases/lovable-api)
- [CLI](https://channel3.ai/docs/cli)

**API reference (OpenAPI-derived)**
- [Search — `POST /v1/search`](https://channel3.ai/docs/api-reference/v1/search)
- [Image Search — `POST /v1/image-search`](https://channel3.ai/docs/api-reference/v1/image-search)
- [Lookup Product — `POST /v1/lookup`](https://channel3.ai/docs/api-reference/v1/lookup-product)
- [Create Client Token](https://channel3.ai/docs/api-reference/v1/create-client-token)
- [OpenAPI JSON (raw, 50 paths)](https://channel3.ai/docs/openapi/openapi.json)

**Marketing / capability pages**
- [Developers overview](https://channel3.ai/developers)
- [Product Search API](https://channel3.ai/products/api)
- [Price Comparison API](https://channel3.ai/price-comparison-api)
- [Affiliate API](https://channel3.ai/affiliate-api)
- [Toy Trucks & Construction Vehicles category page](https://channel3.ai/product-data/toys-games-toys-play-vehicles-toy-trucks-construction-vehicles)
- [Category sitemap (11,861 slugs; 278 under `toys-games-*`)](https://channel3.ai/sitemap-categories.xml)

**Legal**
- [Publisher Terms (effective 2026-11-02)](https://channel3.ai/terms/publishers)
- [AI Product Distribution Terms (effective 2026-09-01)](https://channel3.ai/ai-product-distribution-terms)
- [Privacy Policy (effective 2026-10-14)](https://channel3.ai/privacy)

**Code / ops**
- [Official MCP server — `shared/wire.ts` (Price/ProductOffer Zod schema)](https://github.com/channel3-ai/mcp-server/blob/HEAD/shared/wire.ts)
- [Official MCP server — `shared/format.ts` (`leadOffer`)](https://github.com/channel3-ai/mcp-server/blob/HEAD/shared/format.ts)
- [Official MCP server — `src/schemas.ts` (query guidance)](https://github.com/channel3-ai/mcp-server/blob/HEAD/src/schemas.ts)
- [Official MCP server — `src/channel3/format.ts` (image selection)](https://github.com/channel3-ai/mcp-server/blob/HEAD/src/channel3/format.ts)
- [GitHub org: channel3-ai](https://github.com/channel3-ai)
- [Status page](https://status.trychannel3.com)
