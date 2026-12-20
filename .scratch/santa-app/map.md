# Letters to Santa AI — Wayfinder Map

## Destination

A decision-complete, build-ready spec for a public Streamlit app where a child's letter to Santa is validated, toys and an address are extracted, products are found, and a Santa route from Rovaniemi is mapped and animated — plus the authored example letters and the research and decisions every implementer needs so no design questions remain when building starts. Implementation, deployment, and cached pipeline artifacts are a separate, later effort.

## Notes

- **Domain**: playful public demo — children's letters to Santa, turned into a Santa shopping list and delivery route.
- **Planning only**: resolve decisions, prototypes and facts; do not implement or deploy the app in this effort, except for authoring the example letters.
- **Preferred stack**: uv, OpenRouter and Streamlit are must-haves. LangChain/LangGraph, FastAPI, Channel3 product search, Pydantic structured output, osmnx routing and `requests` are preferred and may change if a ticket gives a good reason; record that reason in the ticket and, when hard to reverse, in an ADR.
- **Repo rules**: follow `AGENTS.md` — YAML config with typed loader, classes/dataclasses over loose functions, stdlib `logging` only, full typing, one-line docstrings, no inline comments, tests with `uv run pytest`.
- **Destination constraints**:
  - Must be deployable to Streamlit Community Cloud as a public app; OpenRouter and other keys come from Streamlit Secrets.
  - Every external service degrades gracefully with a clearly labelled fallback; a visitor is never dead-ended.
  - The authored example letters, reachable from a "Try" button, must run end-to-end with zero live API calls.
  - Letters may be text or images, single or a small batch of up to ~5 per visit.
  - Privacy is warning-only: a prominent notice discourages real addresses and personal data; nothing blocks a letter.
  - The route starts in Rovaniemi, Finland; "private jet/helicopter" sleigh mode is simulated as far as the tools allow.
  - The route is computed and the map is visualized only when at least one delivery address is found; with no address, the shopping list still renders with a clear notice.
- **Execution inside this effort**: the authored example letters are authored here, because the user does not have them; every other implementation step stays after handoff.
- **Skills per ticket**: every `grilling` ticket calls the `grilling` and `domain-modeling` skills; `research` tickets resolve through the `research` skill; `prototype` tickets use the `prototype` skill. Update `GLOSSARY.md` and `docs/adr/` lazily as terms and hard-to-reverse decisions land.

## Decisions so far

<!-- One line per closed ticket: gist, then a link to the ticket holding the detail. -->

- Streamlit Community Cloud gives one `streamlit run` process, no public FastAPI port, `uv.lock`-driven deps, ~2 CPU / 2.7 GB RAM / 50 GB ephemeral disk, and 12 h idle sleep — so the demo path must be fully precomputed with zero live API calls. See [02](issues/02-streamlit-cloud-deployment-envelope.md).
- Channel3 search is fully researched: `POST /v1/search` with `x-api-key` auth (key in `.env` as `CHANNEL3_TOKEN`), offer price is `{price, compare_at_price, currency}`, buy links go through `buy.trychannel3.com`, mandatory commission disclosure, no sandbox, and docs/spec inconsistencies corrected live; see [01](issues/01-channel3-product-search-api.md).
- Hybrid routing selected: one continuous route from Base of Operations (default Rovaniemi, searchable) to stops in travel-optimized order (no return). Mode is chosen per route by farthest stop: all < 50 km => Xmas Car via OSRM `/trip` (street polyline, optimized waypoint order); any >= 50 km => whole route Sleigh Mode with locally optimized Great Circle arcs. No-address means no map, shopping list still renders. See [06](issues/06-geocoding-and-sleigh-routing.md) and [research](research/06-geocoding-and-sleigh-routing.md).
- Channel3 API identified as primary product search provider. Returns canonical products with aggregated merchant offers. Supports semantic search, USD/GBP/EUR regions, and requires FTC disclosure. See [01](issues/01-channel3-product-search-api.md).
- OpenRouter model selection: start with cheap multimodal `openai/gpt-6-luna`, app-orchestrated escalation to `google/gemini-3.5-flash` and then `openai/gpt-6.2-sol` only on validation failure. No native per-request dollar cap, so enforce a per-letter budget from `max_completion_tokens`, `provider.max_price`, bounded input tokens and `usage.cost` accounting. See [03](issues/03-openrouter-model-for-letter-extraction.md).
- Runtime structure decided: Streamlit-only app, no FastAPI and no separately deployed HTTP service; module boundaries are top-level `app.py`, the `services/`, `workflow/`, and `clients/` subpackages, plus top-level `config.yaml`; secrets come from `.env` via python-dotenv locally and from Streamlit Secrets on Cloud. See [04](issues/04-runtime-architecture-fastapi-streamlit.md).
- Public safety, cost, and failure UX decided: hard provider ceilings (USD 20 dedicated OpenRouter key, free-tier-only Channel3) behind a $0.11-per-letter app-orchestrated ladder, input caps of 10 Letters/Submission, 5 Toys/Letter, 20 distinct searches/Submission, 4,000 text characters and one ≤10 MB/≤25 MP downscaled EXIF-stripped image per Letter, a process-wide live breaker (300 Letters/hour, $5 spend/day, 2,000 searches/day), an absolute zero-live-call Demo guarantee, labelled per-service fallbacks including sleigh-arc substitution when car routing fails, logging that never includes raw letter contents (simple extracted info may be logged), and warning-only privacy copy placed beside the Letter input. See [09](issues/09-public-safety-cost-and-failure-ux.md).
- UI decided by prototype: mostly-A "Santa's Toy Factory" flow — landing hero with Single / Batch of letters / Demo choices, sections revealed only as they carry news (Santa-is-reading processing → Letter with wishes → conveyor Shopping list → animated Sleigh Mode arc or Xmas Car OSM-style route, no map without an address → elves finale), theme-named demos that hide outcomes, and two distinct no-toy replies ("Don't mess with the Santa" for non-letters vs the warm magic reply for emotional wishes). See [08](issues/08-ui-prototype.md).
- Demo letter set and cached artifacts decided: five Demo Letters (`sleigh-batch`, `car-batch`, `car-single`, `no-address`, `heart`), all text, failure-path demos excluded, each batch letter from a separate child; per-demo folders with letter sources, per-letter extraction snapshots, product snapshot with cached product images, geocodes, and route geometry. See [07](issues/07-demo-letter-catalog-and-artifacts.md).
- Route map rendering decided: car-mode demos render the route with streamlit-folium (Folium), with live OpenStreetMap tiles as the basemap; this is the only exception to the zero-live-API Demo guarantee. Sleigh Mode arcs are densified into polylines for display. See [07](issues/07-demo-letter-catalog-and-artifacts.md).
- Demo letters authored: 11 text letters under `demos/<demo-id>/letters/NN.txt` (sleigh-batch 5, car-batch 3, car-single 1, no-address 1, heart 1), each batch letter from a separate child, children worldwide, varied Santa greetings, addresses at the end of the letters, some letters with multiple wishes or an extra good-year sentence, ready to become cached artifacts; see [12](issues/12-author-the-10-demo-letters.md).
- Letter display decided: the section the prototype called "Wishes" is renamed "Letter with wishes"; it prints the whole text of the letter and highlights the child's name, the address, and the wishes each with a different color; each letter is formatted as a graphical card/paper letter, and in the batch case several cards appear next to each other, scattered a little; the "listening for wishes" processing substep keeps its name. See [08](issues/08-ui-prototype.md).
- Child name decided: the child's name is extracted by the LLM as part of the structured extraction schema, with default "Santa's Fun" when the letter provides no name. See [03](issues/03-openrouter-model-for-letter-extraction.md).
- Santa check decided: is_letter_to_santa is decided by the LLM from the entire letter, not by a deterministic greeting-prefix check. See [05](issues/05-langgraph-letter-workflow.md).
- Language support decided: letters may be in other languages; extraction processes the letter in its own language; UI copy stays English only in v1; Channel3 supports 13 languages (en, de, fr, it, es, nl, sv, fi, pt, cs, el, ro, pl; default en) and a pl locale must not be forced. See [01](issues/01-channel3-product-search-api.md).
- Commission notice decided: a second small notice next to the privacy notice (beside the Letter input controls) states that Channel 3 enables a commission from the items bought using the provided links; the app creator did not configure any commission on their side. See [09](issues/09-public-safety-cost-and-failure-ux.md).
- Logging decided: raw letter text or images, ProductSearch queries, and secrets are never logged; simple extracted info (child name, address, wishes, toys) may be logged. See [09](issues/09-public-safety-cost-and-failure-ux.md).
- Verification decided (ticket 10): unit seams (graph nodes as pure functions over the typed state; external adapters as injected thin adapter classes), contract tests with recorded fixtures, deterministic demo snapshot tests, privacy checks, a final-stage test with real external connections, and a deployment smoke checklist including the offline Try path (zero live API calls) and the zero-address path (no map, no route). See [10](issues/10-verification-and-acceptance.md).

- Build-ready spec assembled: `.scratch/santa-app/spec.md` now covers architecture and module boundaries, config layout, schemas, workflow, adapters and fallbacks, UI microcopy, demo artifacts, safety/cost guardrails, acceptance criteria, and deployment steps; the previously open fog items (branding/copy, animation, accessibility, observability, unsupported formats, shareable route links/session replay) are decided there. See [11](issues/11-assemble-build-ready-spec.md).
- Extraction geocoding address decided: the model returns a second field `geocoding_address`, the delivery address rewritten for a map search in the fixed pattern `street name, building number, city, country` (or `city, country` when no street is named), with apartment and other unit details left out, while the verbatim `address` keeps powering the letter card highlight and the route stop labels; geocoding prefers `geocoding_address` and falls back to `address`. See [16](issues/16-normalize-address-for-geocoding.md).
- Letter card highlight made tolerant: the presenter highlights the longest run of consecutive words an extracted value shares with the letter when the value is not an exact substring, and the prompt requires the address and the toy names to be copied character-for-character, with only `geocoding_address` rewritten. See [17](issues/17-keep-the-letter-card-highlights.md).
- Geocoding made resilient: a lookup that cannot reach Nominatim is retried once after a full pacing slot (`SAFETY.nominatim_max_retries`), because a single timed-out request was silently costing a letter its map while its address stayed highlighted; an address the service does not know is still never asked for twice. See [18](issues/18-retry-a-timed-out-geocoding-request.md).

## Not yet specified

<!-- In-scope fog: real questions not yet sharp enough to ticket. All of these are now decided in `.scratch/santa-app/spec.md`. -->

- Copy and branding: the app's name, festive tone, and exact rejection microcopy ("Don't mess with the Santa") — sharpen after the UI prototype.
- Santa animation asset and performance: sleigh visual, frame count, and how animation stays smooth on a public Cloud app — sharpen after the UI prototype.
- Accessibility and mobile layout: contrast, keyboard use, small screens — sharpen after the UI prototype.
- Observability: whether to add LangSmith/Langfuse tracing, and how errors surface in a public app — sharpen after deployment and safety research.
- Unsupported formats: PDF and low-quality handwriting, plus how much OCR/vision quality is acceptable — sharpen after model research and UI prototype.
- Duplicate toys across letters, and behavior when one letter asks for dozens of toys — sharpen after workflow design and safety guardrails.
- Product-match relevance: when a Channel3 result is "good enough" versus omitted, and how matches are ranked — sharpen after Channel3 research and workflow design.
- Shareable route links and session replay — sharpen after UI prototype and safety guardrails.

## Out of scope

<!-- Work consciously ruled beyond this destination; closed, never graduates. -->

- Implementing the app, deploying it, and producing cached pipeline artifacts (extraction snapshots, product snapshots, routes, animation frames) — that is post-map execution.
- User accounts, authentication, databases, and any persistence of letters or addresses.
- Real checkout, purchasing, shipping, or address validation — product links point out only.
- Real aviation or flight planning; sleigh mode is a visual simulation, not a flight plan.
- Analytics, monetization, and model fine-tuning.

## Status and current frontier

<!-- Issue statuses recomputed on each session from .scratch/santa-app/issues/. Open tickets are not listed in the map body; this section records a snapshot only. -->

| Issue | Title | Type | Status | Blocked by |
| --- | --- | --- | --- | --- |
| [01](issues/01-channel3-product-search-api.md) | Channel3 product search API capabilities | research | resolved | — |
| [02](issues/02-streamlit-cloud-deployment-envelope.md) | Streamlit Community Cloud deployment envelope | research | resolved | — |
| [03](issues/03-openrouter-model-for-letter-extraction.md) | OpenRouter model for letter validation and extraction | research | resolved | — |
| [04](issues/04-runtime-architecture-fastapi-streamlit.md) | Runtime architecture: FastAPI and Streamlit together | grilling | resolved | 02 |
| [05](issues/05-langgraph-letter-workflow.md) | LangGraph letter-processing workflow | grilling | resolved | 03 |
| [06](issues/06-geocoding-and-sleigh-routing.md) | Geocoding and Santa's sleigh routing | grilling | resolved | — |
| [07](issues/07-demo-letter-catalog-and-artifacts.md) | Demo letter catalog and cached artifacts | grilling | resolved | 01, 05, 09 |
| [08](issues/08-ui-prototype.md) | UI prototype: page flow, shopping list, and Santa animation | prototype | resolved | 01, 06 |
| [09](issues/09-public-safety-cost-and-failure-ux.md) | Public-app safety, cost, and failure UX | grilling | resolved | 02 |
| [10](issues/10-verification-and-acceptance.md) | Verification and acceptance strategy | grilling | resolved | 04, 05, 06, 07, 08, 09 |
| [11](issues/11-assemble-build-ready-spec.md) | Assemble the build-ready spec | task | resolved | 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 12 |
| [12](issues/12-author-the-10-demo-letters.md) | Author the demo letters | task | resolved | 07 |

**Current frontier**: All tickets 01-12 are resolved; the build-ready spec is published at `.scratch/santa-app/spec.md`.
