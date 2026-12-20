# 13: Verification suite

**What to build:** The verification plan: contract tests with recorded fixtures (extraction JSON schema, Channel3 search response, geocoding response, routing response), deterministic demo snapshot tests (committed artifacts match), privacy tests (raw Letter text/images, ProductSearch queries, and secrets never appear in logs; simple extracted info may), and the deployment smoke checklist (uv sync, app boots on Streamlit Community Cloud, offline Try path with zero live API calls, zero-address path renders the Shopping list with no map and no route).

**Blocked by:** 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12

**Status:** ready-for-agent

- [ ] all tests pass via uv run pytest
- [ ] every checklist item is verifiable
