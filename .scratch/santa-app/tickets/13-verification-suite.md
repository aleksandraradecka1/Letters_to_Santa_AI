# 13: Verification suite

**What to build:** The verification plan: contract tests with recorded fixtures (extraction JSON schema, Channel3 search response, geocoding response, routing response), deterministic demo snapshot tests (committed artifacts match), privacy tests (raw Letter text/images, ProductSearch queries, and secrets never appear in logs; simple extracted info may), and the deployment smoke checklist (uv sync, app boots on Streamlit Community Cloud, offline Try path with zero live API calls, zero-address path renders the Shopping list with no map and no route).

**Blocked by:** 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12

**Status:** resolved

- [x] all tests pass via uv run pytest
- [x] every checklist item is verifiable

## Comments

Implemented in `940405c`.

Implemented the verification suite:

- `tests/test_privacy.py`: runs a sentinel letter end to end (letter text, an EXIF image caption, the toy query, the address and both keys) and asserts none of them reach the logs; also covers extraction failure, catalogue failure, secret loading, and that simple extracted info may still be logged. It configures logging exactly like the app so library loggers behave as they do when deployed.
- `tests/test_acceptance.py`: builds the real services with every secret missing and the network blocked; runs every demo offline; drives a live letter with no keys and no network to prove it degrades to the labelled "couldn't read this letter" result instead of crashing; and renders the address-less demo through the real Streamlit app to check the shopping list appears with no map and no route.
- `tests/test_live_connections.py`: the final-stage live checks against OpenRouter, Channel3, Nominatim and OSRM, skipped unless `LETTERS_TO_SANTA_LIVE_TESTS=1`; once enabled a missing key fails the run loudly so the live stage can never pass without touching the paid providers.
- `docs/deployment.md`: Streamlit Community Cloud deploy steps plus the release smoke checklist.
- `README.md`: links the new deployment page.
- `config.yaml` and `tests/test_config.py`: quiet the `PIL` logger so image metadata can never reach the logs.

Found and fixed a real privacy leak: Pillow logs image metadata (including EXIF comments and GPS) at DEBUG, so `PIL` is now silenced alongside the HTTP libraries.

`uv run pytest`: 352 passed, 4 skipped.

