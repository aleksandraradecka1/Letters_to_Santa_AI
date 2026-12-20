# Build-Ready Spec: Letters to Santa AI

Status: ready-for-agent

This spec assembles every resolved decision from the ticket set into a build-ready specification for the public Streamlit app "Letters to Santa AI". It is published to the issue tracker as the spec for ticket 11. The source decisions live in the [Wayfinder map](map.md) and in the issue files under [issues/](issues/); the domain vocabulary lives in [GLOSSARY.md](../../GLOSSARY.md); the hybrid routing decision is recorded in [ADR 0001](../../docs/adr/0001-hybrid-sleigh-routing.md).

## Problem Statement

The public Streamlit app "Letters to Santa AI" turns a child's letter to Santa into a validated letter, extracted toys and an address, purchasable product matches, and — when at least one delivery address is found — a Santa route from Rovaniemi, Finland that is mapped and animated. A set of authored example letters (the Demo Letters) must run end-to-end with zero live API calls. Every external service must degrade gracefully with a clearly labelled fallback, and the whole thing must fit the Streamlit Community Cloud deployment envelope.

## Solution

A Streamlit-only app with an in-process LangGraph workflow. The app offers a landing hero with three choices (Single letter / Batch of letters / Demo), a compose step with write/photo tabs (batch mode has one field per child), a "Santa is reading…" processing step with friendly substeps, and progressively revealed result sections: the Letter with wishes, the Shopping list on a conveyor belt, and the route (animated Sleigh Mode arc or Xmas Car on an OSM-style map; no map without an address). Demo Letters run from committed artifacts with zero live API calls. All external services degrade gracefully with labelled fallbacks, and all safety, cost, and logging rules from tickets 01, 02, 03, 05, 06, 07, 08, 09, and 10 are binding.

## User Stories

1. As a visitor, I want to choose between a Single letter, a Batch of letters, or a Demo, so that I can start in the simplest way.
2. As a visitor, I want the letter input to accept text or one PNG, JPEG, or WebP image (which is checked, downscaled, re-encoded, and stripped of EXIF metadata), so that I can send a photo of my letter.
3. As a visitor, I want to see a warning, next to the letter input controls, that real names, addresses, school details, phone numbers, or other personal information should not be included, so that I can keep my letters pretend.
4. As a visitor, I want my letter to be checked by the Santa check, so that I get the right reply for a non-letter or for a letter with only emotional wishes.
5. As a visitor, I want my wishes to be extracted as toys (the first 5 per Letter are searched), so that I know what Santa should buy.
6. As a visitor, I want each searched Toy to be turned into at most one ProductMatch (the first product Channel3 returns for that Toy), so that I can see products and buy links for my wishes.
7. As a visitor, I want the Channel 3 commission disclosures to appear, so that I know a commission may be earned from the items bought through the provided links.
8. As a visitor, I want my address to be extracted and geocoded when present, so that I can see where my letter should be delivered.
9. As a visitor, I want the route from the Base of Operations (default Rovaniemi, changeable via a search box) to the geocoded addresses in travel-optimized order, drawn as real road paths (Xmas Car) or great-circle arcs (Sleigh Mode) according to the distance rule, so that I can follow Santa's route.
10. As a visitor, I want the Demo Letters to run end-to-end with zero live API calls, so that the app works even if every secret is missing and every provider is down.
11. As a visitor, I want every limit (10 Letters per Submission, 5 Toys per Letter, 20 distinct Toys searched per Submission, 4000 characters per Letter, one image per Letter with format and size caps) to be enforced with the exact labelled notices, so that I know what was set aside and why.
12. As a visitor, I want service failures to degrade gracefully with labelled messages instead of dead ends, so that a broken provider never removes my earlier results.
13. As a developer, I want logs that never contain raw Letter text, Letter images, ProductSearch queries, or secrets, so that I can share logs safely.
14. As a developer, I want the spec to be complete enough that I can build the app without making further design decisions.

## Implementation Decisions

### Architecture and module boundaries

- The app is Streamlit-only: one `streamlit run` process, no FastAPI anywhere, and no separately deployed HTTP service, because Streamlit Community Cloud exposes only the Streamlit port.
- Top-level `app.py` is the Streamlit entry script; it hosts the Streamlit UI code.
- `src/letters_to_santa_ai/services/` is the in-process service layer: orchestration glue that runs the letter-processing pipeline in-process and wires the workflow to the clients; the service layer is stateless.
- `src/letters_to_santa_ai/workflow/` holds the LangGraph graph: typed state, nodes, and edges; nodes are pure functions over the typed state.
- `src/letters_to_santa_ai/clients/` holds the external API clients: the OpenRouter extraction client, the Channel3 product search client, the geocoding client (geopy plus Nominatim), and the OSRM routing client.
- Top-level `config.yaml` holds all domain values; it is loaded by a single typed dataclass loader built on `yaml.safe_load` and dataclasses, with no config library dependency.
- `demos/` holds the Demo Letter catalog and cached artifacts.
- Session state lives in Streamlit `session_state`, UI-only and per-tab; the service layer is stateless.
- Repo reads (config, demo artifacts) go through `st.cache_data`; API clients are created as `st.cache_resource` singletons; nothing is persisted to disk.
- Secrets come from `.env` via python-dotenv locally and from Streamlit Secrets on Cloud (root keys are injected as environment variables). Secret names: `OPENROUTER_API_KEY` and `CHANNEL3_TOKEN`.

### Runtime and deployment envelope

- Dependency management: commit `uv.lock` and treat it as the first-priority dependency file; do not add `requirements.txt`; `pyproject.toml` is for local tooling only (a lone `pyproject.toml` would be read as Poetry if `uv.lock` were ever removed).
- Python version: require 3.12 or newer (the platform default is 3.12).
- Resource envelope: at most 2 CPU cores, 2.7 GB RAM, 50 GB disk, 12-hour idle sleep; outbound HTTPS works; per-tab session state is lost on reload; only repo files are guaranteed to survive.
- `osmnx` and `geopandas` must not be imported on the deployed path.
- Runtime dependencies to declare: `streamlit`, `pydantic`, `pyyaml`, `python-dotenv`, `langgraph`, `langchain`, `langchain-openai`, the Channel3 client (SDK or `requests`), `geopy`, `streamlit-folium`, `requests`, and `pillow`.
- The deployed app still needs a top-level Streamlit entry script (`app.py`); console entry points in `pyproject.toml` are ignored by Streamlit Community Cloud.

### Configuration layout

Top-level `config.yaml` is a YAML mapping organized into capitalized top-level sections, capitalized consistently even in small configs. The sections are:

- `MODEL`: the extraction model ladder, ordered from cheapest to most expensive (OpenRouter tiers: `openai/gpt-6-luna`, `google/gemini-3.5-flash`, `openai/gpt-6.2-sol`), each tier with `max_completion_tokens` (1500), the planning `prompt_tokens_max` assumption (20000), the per-letter dollar cap (`cap_per_letter_usd`, 0.11), reasoning effort (low), and the OpenRouter base URL.
- `SAFETY`: all input limits and guardrails: letters per Submission (10), toys kept per Letter (5), distinct Toys searched per Submission (20), max text characters per Letter (4000), max image bytes (10000000), max image pixels (625), max image side after downscale (1568), LLM timeout (60 s), Channel3 timeout (15 s), Nominatim timeout (10 s), Nominatim max retries (1), OSRM timeout (10 s), max LLM retries (2), retry backoff (1 s, 2 s), max retry wait (30 s), OpenRouter monthly limit (USD 20), breaker thresholds (300 live Letters per rolling hour, USD 5.00 spend per rolling 24 h, 2000 distinct ProductSearches per rolling day), the Sleigh Mode distance threshold (50 km), and the per-tier worst-case dollar amounts (0.00325, 0.0435, 0.055).
- `PATHS`: the demos directory path and the config file path.
- `SERVICES`: Channel3 endpoint and auth header name, OpenRouter endpoint, Nominatim policy (1 req/s, identifying User-Agent), OSRM endpoint and profile, the map tile provider, and the secret names.

### Pydantic schemas

- `ToyExtraction`: `name` (str, the toy description as written by the child) and `quantity` (int | None, the optional quantity mentioned).
- `GeoCoord`: `latitude` (float) and `longitude` (float).
- `LetterState`: `raw_input` (str), `is_letter_to_santa` (bool, default False), `toys` (list of `ToyExtraction`, default empty), `address` (str | None, default None), `geocoding_address` (str | None, default None), `child_name` (str, default "Santa's Fun"), `rejection_message` (str | None, default None), `product_matches` (list of `ProductMatch`, default empty), `geocoded_address` (`GeoCoord` | None, default None), `route_geometry` (dict | None, default None), and `ui_progress` (str, default "").
- `ProductMatch`: `id` (str, required) and `title` (str, required), with the optional Channel3 product fields: `description`, `brands`, `images`, `category`, `gender`, `age`, `materials`, `key_features`, `colors`, `sticker_url`, `offers`, `variants`, `structured_attributes`, `ratings`.
- `Offer`: `url` (the buy link, hosted on buy.trychannel3.com), `domain`, `price` (a `Price`), `availability` (InStock | OutOfStock), `condition` (new | used | null), `max_commission_rate`, `shipping_policy`, and `return_policy`.
- `Price`: `price` (float), `compare_at_price` (float), and `currency` (ISO-4217 code).
- `Channel3SearchResponse`: `products` (list of `ProductMatch`) and `next_page_token` (str | None).
- `ExtractionResult` (the OpenRouter structured output for one Letter): `is_letter_to_santa` (bool), `child_name` (str), `toys` (list of `ToyExtraction`), `address` (str | None), and `geocoding_address` (str | None, the same address rewritten for a map search in the fixed pattern street name, building number, city, country, with apartment and other unit details left out).

### LangGraph workflow

Nodes are pure functions over the typed state. The graph is:

1. `validate_input`: preflight per Letter — text length (max 4000 characters) and image rules (one image max; formats PNG, JPEG, WebP only; at most 10 MB; at most 25 megapixels checked from the image header before decoding; accepted images are decoded, downscaled to a 1,568 px longest side, re-encoded, and stripped of EXIF metadata). A preflight rejection rejects only the offending Letter, before any API spend, with its specific reason; sibling Letters still process.
2. `extract`: multimodal extraction of toys, the address, and its geocoding address from the Letter (text or processed image) via the extraction client and the model ladder; the structured output must validate as `ExtractionResult`; escalation to the next tier happens only on validation failure or an unusable result.
3. `santa_check`: if no toys were extracted, decide whether the Letter is a letter to Santa from the entire Letter. If it is a letter to Santa but has no physical toy requests (only emotional wishes), set `is_letter_to_santa=True` and `rejection_message` to the warm magic text; otherwise set `is_letter_to_santa=False` and `rejection_message=None`. If toys were extracted, proceed regardless of emotional content.
4. `find_products`: search distinct Toys — identical Toys (same words after trimming, collapsing whitespace, and case-folding) are searched once and reused; toys beyond 5 per Letter are still named in that Letter's Shopping list but are not searched (the Letter shows the 5-wish message); distinct searches are capped at 20 per Submission (Toys beyond are listed by name, unsearched, under the catalogue notice). Each Toy yields at most one ProductMatch: the first product returned for that Toy's search.
5. `geocode_addresses`: geocode each letter's geocoding address, falling back to its verbatim address, and the Base of Operations via the geocoding client.
6. `route`: choose the mode once per route from the farthest geocoded stop from the Base (all stops under 50 km => Xmas Car; any stop at or above 50 km => Sleigh Mode for the whole route), compute the travel-optimized stop order, and produce the route geometry (one continuous route from the Base to the last stop, no return).
7. `assemble`: assemble the final result; handle the no-address fan-out (no geocoded address means no route and no map, while the shopping list still renders).

### External-service adapters

- Extraction client (OpenRouter): uses `ChatOpenAI` against the OpenRouter base URL with structured outputs; applies the model ladder with app-orchestrated escalation (next tier only on validation failure or an unusable result) under the per-letter dollar cap and the LLM retry policy; records actual `usage.cost`.
- Product search client (Channel3): `POST /v1/search` with the `x-api-key` header; the query is the extracted Toy description only — raw Letters are never sent as ProductSearch queries; one query per request; the response envelope is `{ "products": [...], "next_page_token": ... }`.
- Geocoding client: geopy with Nominatim; 1 req/s delay, identifying User-Agent, mandatory caching; Nominatim timeout 10 s with one retry after a full pacing slot when the service cannot be reached, while an address the service does not know is never asked for twice.
- Routing client: OSRM HTTP; `/trip/v1/{profile}/{coordinates}` with `source=first`, `destination=any`, `roundtrip=false` for multi-stop Xmas Car routes, and `/route` is sufficient for a single car leg; returns polyline or GeoJSON geometry; OSRM timeout 10 s with one retry after 1 s.

### Fallbacks and failure UX

Fail-soft per stage: a stage failure degrades only its own output, earlier successful results stay visible, and the degradation is labelled. Nothing is fabricated and nothing is silently substituted. The visitor-visible behaviors are:

| Failure | Visitor-visible behavior |
| --- | --- |
| OpenRouter extraction fails after the ladder/retries | That Letter shows "Santa's elves couldn't read this letter right now", with a Try-Demo/retry-later suggestion; other Letters continue; no Toys or Address are fabricated. |
| Budget/breaker pause | No new live Letters start; the resting notice is shown; Demo runs keep working. |
| Channel3 fails, is rate-limited, or its free credits are gone | Toys are listed by name with no BuyLinks and no Attribution line, labelled "Santa's toy catalogue is unavailable right now". |
| A secret is missing or invalid at startup | Only that service's live feature is labelled unavailable from the start; the app never crashes wholesale over one missing key; Demo runs are unaffected. |
| Geocoding fails or finds no match | The shopping list still renders; no map; the notice "Santa Claus will know where you are, no worries, he will use his magic." |
| OSRM road routing fails for an Xmas Car route | The route falls back to Sleigh Mode: Great-Circle arcs between the stops, with the affected deliveries labelled exactly "Santa will come by sleigh for this delivery!". No mention of cars or failure to the Visitor; the fallback is recorded internally. |
| Map tiles fail to load | The shopping list and a plain text list of geocoded Addresses still render, with the labelled "Santa's map is unavailable right now" notice. |
| Base of Operations search fails | The previous Base is kept (Rovaniemi by default), with exactly: "Santa couldn't find that base — he'll start from his home in Rovaniemi!". |
| A Demo Letter's artifact is missing or corrupt | That one Demo shows exactly "This demo letter is unavailable right now — please try another"; never a silent live substitution. |

Resolved conflict decisions:

- Commission disclosures: the issue 01 mandatory disclosure "We may earn a commission when you buy through links on this page." stays next to BuyLinks; the issue 09 note about Channel 3 (stating that Channel 3 enables a commission from the items bought using the provided links) now sits in a greyed footer at the bottom of every page (issue 13).
- The privacy notice uses the issue 09 exact copy but now sits in a greyed footer at the bottom of every page, including the landing; it is no longer placed beside the Letter input controls (issue 13): "Please don't include real names, addresses, school details, phone numbers, or other personal information. Santa's demo works fine with pretend details — and anything you type or upload may be sent to external AI and product-search services to work its magic.".
- The batch and toy caps use the issue 09 texts: "Santa can handle 10 letters at a time — the rest were set aside, please submit them again." and "We took the first 5 wishes from this letter — Santa needs to save some $$$ for other wishes too!"
- ProductMatch relevance: Channel3 provides no relevance score, so the simplest rule is that each Toy maps to at most one ProductMatch, the first product returned for that Toy's search.
- The Sleigh Mode exception to the 50 km rule (shorter when the car route does not work) is recorded in the [GLOSSARY](../../GLOSSARY.md) definitions of Sleigh Mode and Xmas Car, and ADR 0001 already records the hybrid strategy.

### UI specification

- Landing hero: big Santa, the app title "Letters to Santa AI", the tagline "Share your wishes with Santa!", and exactly three choices: "Single letter", "Batch of letters", "Demo".
- Compose: write/photo tabs; batch mode shows one field per child with an add-letter control.
- Demo picker names themes, not outcomes: "Space enthusiast with friends", "Train lover next door with friends", "Bear hug seeker", "Wish from the heart", "Star gazer" — the " with friends" suffix is added only for the multi-child batch demos (issue 15).
- "Santa is reading…" heading with the substeps (opening envelope → really-for-Santa check → listening for wishes → shopping list → reindeer directions), auto-advancing about 0.65 s per step; the rejected path stops at the Santa check.
- Sections reveal only when they carry news: the Letter with wishes section (prints the whole text of the letter and highlights the child's name, the address, and the wishes each as dark text on its own coloured background highlight; a value the model reworded is still highlighted by its longest run of consecutive words shared with the letter (issue 17); each letter is formatted as a graphical card/paper letter; in the batch case several cards appear next to each other, scattered a little), then the Shopping list on a conveyor belt, then the route (animated Sleigh Mode night arc, or Xmas Car on an OSM-style map; no map without an address), then the finale "The elves have started work already!" with a Christmas-elf scene.
- Two distinct no-toy replies: input that is not a letter to Santa at all shows the "Don't mess with the Santa" stamp and processing stops at the Santa check; a genuine letter to Santa with only emotional wishes shows a warm magic card carrying the exact text "Good luck! Santa Claus will know where you are, no worries, he will use his magic.".
- No technical talk anywhere user-facing: no cache/live/limit wording; degradation is phrased as "from the workshop shelf" with a plain-language explanation.
- The privacy notice and the Channel 3 commission note are placed in a greyed footer at the bottom of every page, including the landing; the near-BuyLink disclosure stays beside BuyLinks (issue 13).
- The landing choices are clickable wood panels with their label and detail inside the button, the five Demo choices are laid out 3-over-2 and centred, the shopping list shows one product image per row (and groups rows under "For <child name>" for a batch), route stops in a batch carry a numbered badge beside the gift emoji, and every non-landing page ends with a "↺ Start over" control (issue 13).
- Base of Operations is changeable via a search box, defaulting to Rovaniemi, Finland.
- Route rendering: car-mode demos (car-batch, car-single) render the route with streamlit-folium (Folium) with the route as a polyline and stop addresses as markers; the basemap is live OpenStreetMap tiles via Folium — the only exception to the zero-live-API Demo run guarantee. Sleigh Mode arcs cannot be drawn as great-circle curves by Folium; each arc is densified into a polyline for display.
- Route animation decisions: no animation asset files are committed; the route visuals are client-side animated presentations — the Sleigh Mode Santa moves along the densified arc polylines, and the Xmas Car moves along the street polyline on the car map. Densification uses a configured maximum vertex count.

### Demo letters and artifacts

- Five Demo Letters, all text; failure-path demos are excluded and are covered by internal tests only.
- Demo set: `sleigh-batch` (5 letters, Sleigh Mode), `car-batch` (3 letters, Xmas Car), `car-single` (1 letter, Xmas Car), `no-address` (1 letter, no address), `heart` (1 letter, emotional wishes only). Each batch letter comes from a separate child; children are worldwide; addresses at the end of the letters.
- Per-demo folder under `demos/`:
  - `letters/NN.txt`: one text file per letter (NN two-digit zero-padded in letter order).
  - `extraction/NN.json`: one extraction snapshot per letter.
  - `products.json`: the product snapshot for the demo (all ProductMatches across the letters; identical Toys searched once and reused).
  - `images/`: cached product image files downloaded from Channel3 image URLs.
  - `geocodes.json`: geocoding results for all letters of the demo, keyed by each letter's geocoding address (falling back to its verbatim address), merged into one file; present only when at least one letter has a geocodable address.
  - `route.json`: route geometry in GeoJSON (polyline for Xmas Car; arc segments for Sleigh Mode) in travel-optimized stop order; present only when at least one address is geocoded.
- `demos/manifest.json` lists the demo ids and letter counts.
- A Demo run reads only the committed artifacts and makes zero live API calls (with the basemap exception for car-mode demos). A live run never auto-switches to a Demo Letter.

### Safety and cost guardrails

Input and batch limits (all values configuration, checked before any live API call for the affected Letter):

- Letters per Submission: 10; the first 10 in submitted order are processed; the rest are set aside unprocessed with the notice "Santa can handle 10 letters at a time — the rest were set aside, please submit them again."
- Toys kept per Letter: 5, in extraction order; toys beyond 5 are still named in that Letter's Shopping list but are not searched; the Letter shows exactly: "We took the first 5 wishes from this letter — Santa needs to save some $$$ for other wishes too!" A quantity ("5 teddy bears") counts as one Toy.
- Distinct Toys searched per Submission: 20, in first-appearance order; toys beyond 20 are listed by name, unsearched, under the catalogue notice.
- Text per Letter: 4000 characters; a Letter over this is rejected before any LLM call with a labelled message asking the Visitor to shorten it.
- Images per Letter: 1; formats PNG, JPEG, WebP only; at most 10 MB per file; at most 25 megapixels (checked from the image header before decoding). An unsupported, oversized, over-pixel-limit, or undecodable image rejects only that Letter and always tells the Visitor both the specific reason and what is accepted: "This image couldn't be used: <specific reason — unsupported format, file too large, image too large, or couldn't be read>. Please upload one PNG, JPEG, or WebP image up to 10 MB and 25 megapixels — a regular phone photo works fine."

LLM cost ceilings:

- Hard aggregate ceiling: a dedicated OpenRouter key with a USD 20 monthly limit; Channel3 runs on its free credits only.
- Output tokens per request: `max_completion_tokens` 1500, reasoning effort low; `finish_reason == "length"` counts as validation failure.
- Input tokens per request: bounded indirectly by the input limits; the planning assumption `prompt_tokens_max` stays 20000 until calibrated.
- Per-letter dollar cap: 0.11; a per-letter ledger pre-checks `spent + tier_worst_case <= cap` before every attempt and records actual `usage.cost` after each call.
- Timeouts and retries: LLM attempts time out at 60 s; transient errors (429/5xx/timeout) get up to 2 retries with 1 s/2 s backoff plus jitter; Retry-After is honoured with waits capped at 30 s; validation failures are not retried on the same tier and escalate; persistent transport failure climbs to the next tier if the ledger allows, then the Letter falls back. 402 responses are never retried in the same run.
- Channel3: 15 s timeout, one retry on 429/5xx only, against the same reserved search slot.
- Nominatim: 10 s, one retry after a full pacing slot when the service cannot be reached, then the no-address fallback. OSRM: 10 s, one retry after 1 s, then the Sleigh fallback.

Rate limiting: a single process-wide circuit breaker (a `st.cache_resource` singleton alongside the API clients) counts live activity only (Demo runs never count and are never paused) and resets on process restart:
- Live Letters started, rolling hour: at most 300; on tripping, no new live Letters start.
- Actual LLM spend (`usage.cost` summed from per-letter ledgers), rolling 24 h: at most USD 5.00; on tripping, no new live Letters start.
- Distinct ProductSearches, rolling day: at most 2000; on tripping, only product search pauses.
In-flight provider calls finish; a Submission in progress keeps its finished Letters and stops starting the rest. The resting notice is: "Santa's elves are resting right now — please try a Demo Letter, and come back soon for live letters".

Content safety:

- The Santa check is the only content gate; there is no filtering by price, realism, or appropriateness of a wish.
- Wording aimed at the system is ignored as an instruction; any physical Toy wish in the same Letter still counts.
- Raw Letters are never sent as ProductSearch queries; only extracted Toy descriptions are.

Logging rules:

- Standard-library logging to stdout only; every module logs through its module-level logger; expected failures log at warning with sanitized codes; unexpected internal errors log with `logger.exception`; never log the same event twice.
- Allowed event fields: event/stage names, outcome and error codes, provider HTTP status, counts, character/byte sizes, formats, latency, cache hit/miss, LLM tier, token counts, USD costs, budget and breaker decisions, fallback kind, and Demo Letter catalog ids.
- Forbidden: raw Letter text or images, ProductSearch queries, secrets, and exception messages of expected failures (Pydantic validation errors embed input values, so validation failures are logged as codes only).
- Allowed simple info: child name, address, wishes, and toys.

### Verification plan

Unit seams: LangGraph nodes are pure functions over the typed state; external services sit behind thin adapter classes (extraction client, product search client, geocoder, router) and are injected as dependencies. Contract tests with recorded fixtures pin the external-service contracts: the extraction JSON schema, the Channel3 search response, the geocoding and routing responses. Deterministic snapshot tests: demo artifacts (extraction snapshots, product snapshots, geocodes, route geometry) match the committed JSON. Privacy checks: raw letter text or images, ProductSearch queries, and secrets never appear in logs; simple extracted info (child name, address, wishes, toys) may be logged. The final stage of development runs a test with real external connections; the recorded-fixture tests stay separate from it. Done criteria: clean install via `uv sync`; the app boots on Streamlit Community Cloud; the offline Try path runs end-to-end with zero live API calls; the zero-address path renders the shopping list with no map and no route.

### Acceptance criteria

- A Demo run makes zero live API calls (with the car-mode basemap exception) and works with every secret missing and every provider down.
- The zero-address path renders the shopping list with no map and no route.
- All input limits, image rules, LLM cost ceilings, and breaker thresholds behave as specified, with the exact notices.
- Every service failure degrades only its own output, is labelled, and never silently substitutes.
- Demo artifacts match the committed snapshots.
- Logs contain no raw Letter content, ProductSearch queries, or secrets.
- The app deploys to Streamlit Community Cloud with `uv sync` and runs the offline Try path.

### Deployment steps

- Keep `uv.lock` committed; do not add `requirements.txt`.
- Declare the runtime dependencies in `pyproject.toml` and the lock; use Python 3.12.
- Provide the top-level `app.py` as the Streamlit entry script.
- Supply secrets: locally via `.env`, on Cloud via Streamlit Secrets (root keys become environment variables).
- Do not import `osmnx` or `geopandas` on the deployed path.
- The demo path must be fully precomputed with zero live API calls.

### Decisions applied from the ticket conflicts and open-fog items

- Commission: the mandatory near-BuyLink disclosure is shown beside BuyLinks; the Channel 3 note sits in the greyed footer (issue 13).
- Privacy note: issue 09 exact copy, moved to the greyed footer at the bottom of every page (issue 13).
- Batch and toy caps: issue 09 texts win over the prototype's hidden-cap wording.
- ProductMatch relevance: no Channel3 relevance score; each Toy maps to at most one ProductMatch (the first product returned for that Toy's search).
- Branding and copy: the app title is "Letters to Santa AI", the tagline is "Share your wishes with Santa!", UI copy is English only in v1, the not-a-letter microcopy is "Don't mess with the Santa", the warm magic reply is "Good luck! Santa Claus will know where you are, no worries, he will use his magic.", and the no-address notice is "Santa Claus will know where you are, no worries, he will use his magic.".
- Santa animation: no committed animation asset files; client-side animated route presentation (sleigh along densified arc polylines; car along the street polyline); densification capped by a configured maximum vertex count.
- Accessibility and mobile layout: native Streamlit widgets with labels, a responsive column layout that stacks on narrow screens, and sufficient contrast per the theme.
- Observability: stdlib logging to stdout only; no LangSmith/Langfuse tracing in v1.
- Unsupported formats: PDF and GIF are rejected for image Letters (PNG, JPEG, WebP only); there is no OCR stage; low-quality handwriting is unsupported (extraction proceeds via the vision model and may fail through the standard extraction fallback).
- Shareable route links and session replay: not supported in v1 (no accounts, no persistence).

## Testing Decisions

- Good tests test external behavior, not implementation details.
- Unit seams: graph nodes as pure functions over the typed state; external adapters as injected thin adapter classes.
- Contract tests with recorded fixtures pin the extraction JSON schema, the Channel3 search response, the geocoding response, and the routing response.
- Deterministic demo snapshot tests: demo artifacts (extraction snapshots, product snapshots, geocodes, route geometry) match the committed JSON.
- Privacy tests: raw letter text or images, ProductSearch queries, and secrets never appear in logs; simple extracted info (child name, address, wishes, toys) may be logged.
- The final stage of development runs a test with real external connections; the recorded-fixture tests stay separate from it.
- Prior art: the recorded fixtures are the live API responses captured during the research tickets (Channel3 search, OpenRouter extraction, Nominatim, OSRM), and the committed demo artifacts under `demos/`.

## Out of Scope

- Implementing or deploying the app (that is post-map execution).
- User accounts, authentication, databases, and any persistence of letters or addresses.
- Real checkout, purchasing, or address validation; product links point out only.
- Real aviation or flight planning; Sleigh Mode is a visual simulation, not a flight plan.
- Analytics, monetization, model fine-tuning.
- PDF or GIF input, OCR, or low-quality handwriting support.
- Shareable route links and session replay.
- LangSmith/Langfuse tracing.
- Exact pixel placement and wider microcopy polish beyond the exact strings recorded above.

## Further Notes

- The Wayfinder map (`map.md`) and the issue files under `issues/` remain the decision record; this spec is the build-ready summary.
- The existing source under `src/` is placeholder work and will be rewritten against this spec.
- The demo letters are already authored under `demos/<demo-id>/letters/`; the extraction snapshots, product snapshots, geocodes, and route geometries are to be produced from the live services and committed.
