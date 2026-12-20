# Assemble the build-ready spec

Type: task
Status: resolved
Blocked by: 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 12
Assignee: none

## Question

Assemble every resolved decision into `.scratch/santa-app/spec.md`: architecture and module boundaries, Pydantic schemas, YAML config layout, LangGraph workflow, external-service adapters and fallbacks, UI specification, demo artifacts, safety and cost guardrails, acceptance criteria, and deployment steps. Resolve the work when the spec lets an implementer build and deploy the app without making further design decisions.

## Answer

The build-ready spec is written to `.scratch/santa-app/spec.md` with Status: ready-for-agent. It covers architecture and module boundaries (Streamlit-only runtime, top-level `app.py`, `services/`, `workflow/` (LangGraph), `clients/`, top-level `config.yaml`, secrets via `.env` locally and Streamlit Secrets on Cloud), the YAML config layout (MODEL / SAFETY / PATHS / SERVICES sections with all domain values and magic numbers), Pydantic schemas (ToyExtraction, GeoCoord, LetterState, ProductMatch, Offer, Price, Channel3SearchResponse, ExtractionResult), the LangGraph nodes (validate_input, extract, santa_check, find_products, geocode_addresses, route, assemble), the external-service adapters and their timeouts/retries/escalation, the fail-soft fallback table with exact copy, the UI specification including exact microcopy and demo theme names, the demo letter set and per-demo artifact layout, the safety and cost guardrails (all input limits, image rules, LLM cost ceilings, breaker thresholds, and the logging rules), acceptance criteria, and deployment steps. Open fog items were decided: English-only UI copy v1, "Don't mess with the Santa" for non-letters, warm magic reply for emotional wishes, no committed animation asset files (client-side route animation, arcs densified into polylines), no accessibility beyond native Streamlit widgets and a responsive stacked layout, stdlib stdout-only logging with no tracing, PDF and low-quality handwriting unsupported (PNG, JPEG, WebP only), no shareable route links or session replay. ProductMatch relevance: Channel3 has no relevance score, so each Toy maps to at most one ProductMatch (the first product returned for that Toy's search). Commission: both disclosures kept. Existing `src/` stub work is ignored and will be rewritten against the spec.
