# 04: Extraction client and extract node

**What to build:** The extract node plus the OpenRouter extraction client — model ladder openai/gpt-6-luna → google/gemini-3.5-flash → openai/gpt-6.2-sol; structured outputs validated as ExtractionResult; escalation to the next tier only on validation failure or unusable result; per request max_completion_tokens 1500, reasoning effort low, LLM timeout 60 s, up to 2 retries with 1 s/2 s backoff plus jitter, Retry-After honoured capped at 30 s, 402 never retried; per-letter budget ledger pre-checks spent + tier_worst_case <= 0.11 before every attempt and records actual usage.cost; the extract node is a pure function over typed state, wired to an injected thin extraction adapter.

**Blocked by:** 01, 02, 03

**Status:** resolved

- [x] contract tests with recorded fixtures for the extraction JSON schema
- [x] unit tests for ladder order, escalation only on validation failure or unusable result, retry policy, and the budget pre-check

## Comments

Implemented in `831b161`, with review fixes in `9d2d86b`. The extract node is a pure function over `LetterState` (`src/letters_to_santa_ai/workflow/extract.py`) wired to the injected `ExtractionClient` (`src/letters_to_santa_ai/clients/extraction.py`), which runs the model ladder with app-orchestrated escalation, the retry policy and the per-letter budget ledger. Covered by `tests/test_extraction_contract.py`, `tests/test_extraction_client.py`, `tests/test_extract_node.py` and `tests/test_extraction_utils.py`.
