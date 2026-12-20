# 04: Extraction client and extract node

**What to build:** The extract node plus the OpenRouter extraction client — model ladder openai/gpt-6-luna → google/gemini-3.5-flash → openai/gpt-6.2-sol; structured outputs validated as ExtractionResult; escalation to the next tier only on validation failure or unusable result; per request max_completion_tokens 1500, reasoning effort low, LLM timeout 60 s, up to 2 retries with 1 s/2 s backoff plus jitter, Retry-After honoured capped at 30 s, 402 never retried; per-letter budget ledger pre-checks spent + tier_worst_case <= 0.11 before every attempt and records actual usage.cost; the extract node is a pure function over typed state, wired to an injected thin extraction adapter.

**Blocked by:** 01, 02, 03

**Status:** ready-for-agent

- [ ] contract tests with recorded fixtures for the extraction JSON schema
- [ ] unit tests for ladder order, escalation only on validation failure or unusable result, retry policy, and the budget pre-check
