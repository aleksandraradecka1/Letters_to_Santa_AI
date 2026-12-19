# Verification and acceptance strategy

Type: grilling
Status: resolved
Blocked by: 04, 05, 06, 07, 08, 09
Assignee: none

## Question

How will the build be verified? Define unit seams for graph nodes and external adapters, contract tests with recorded fixtures, deterministic snapshots of demo artifacts and routes, privacy checks for logging and session storage, and a deployment smoke checklist for Streamlit Community Cloud. State what must be true before the app counts as done, including the offline "Try" path and the zero-address path, which must render no map and no route.

## Answer

1. Unit seams: LangGraph nodes are pure functions over the typed state; external services sit behind thin adapter classes or interfaces (extraction client, product search client, geocoder, router) and are injected as dependencies.
2. Contract tests with recorded fixtures pin the external-service contracts: extraction JSON schema, Channel3 search response, geocoding and routing responses.
3. Deterministic snapshot tests: demo artifacts (extraction snapshots, product snapshots, geocodes, route geometry) match committed JSON.
4. Privacy checks: raw letter text or images, ProductSearch queries, and secrets never appear in logs; simple extracted info (child name, address, wishes, toys) may be logged.
5. The final stage of development runs a test with real external connections; the recorded-fixture tests stay separate from it.
6. Deployment smoke checklist and done criteria: clean install via `uv sync`; the app boots on Streamlit Community Cloud; the offline "Try" path runs end-to-end with zero live API calls; the zero-address path renders the shopping list with no map and no route.
