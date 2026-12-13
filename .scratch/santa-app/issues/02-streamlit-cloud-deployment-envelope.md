# Streamlit Community Cloud deployment envelope

Type: research
Status: resolved
Blocked by: none
Assignee: none

## Question

What are the hard deployment constraints on Streamlit Community Cloud for this stack: Streamlit plus an in-process FastAPI option, LangChain/LangGraph, OpenRouter HTTP calls, geopy, pandas/pydeck/plotly/folium, and optional osmnx/geopandas? Cover dependency management (`pyproject.toml`/uv versus `requirements.txt`), available system libraries, memory/CPU/disk, outbound network access, secrets handling, session lifetime, and public-traffic or rate limits. Which components must be precomputed, cached, or avoided entirely to stay inside those limits?

## Answer

### 1. Bottom line

- Community Cloud runs exactly one `streamlit run <entrypoint>` process per app and exposes only that port, so FastAPI cannot be served publicly; any FastAPI-shaped seam must collapse to in-process calls.
- `uv.lock` is a first-class dependency file and wins over `pyproject.toml`; a lone `pyproject.toml` is interpreted as Poetry. Keep `uv.lock` committed and do not add a second dependency file.
- The runtime envelope is small and fixed: Debian 11, Python 3.12 by default, at most 2 CPU cores, 2.7 GB RAM, 50 GB ephemeral disk, 12-hour idle sleep, per-tab session state that dies on reload.
- Outbound HTTPS works, so OpenRouter and geocoding *can* run live, but the demo path should not: free OpenRouter models cap at 20 req/min and 50/day (1000/day after 10 credits purchased), and Nominatim enforces 1 req/s with mandatory caching and an identifying User-Agent.
- The demo must be a precomputed-artifact app: 10 committed letters, committed coordinates and route geometry, zero live API calls, all reads wrapped in `st.cache_data`. `osmnx` and `geopandas` should not be imported on the deployed path.
- Every fact below came from public pages; the research needed no API token or paid account. Account-dependent items are flagged in section 5.

### 2. Facts by area

#### 2.1 Dependency management

| Question | Answer | Source |
|---|---|---|
| Is `uv.lock` supported? | Yes. It is the first-priority dependency file (uv), searched in the entrypoint directory then the repo root. | official docs |
| Is `pyproject.toml` supported? | Yes, but only as a **Poetry** file. A lone `pyproject.toml` is not read as PEP 621 or uv. | official docs |
| Is `requirements.txt` supported? | Yes; processed with uv first, falling back to pip. | official docs |
| What if several files exist? | Only the first file found is used; the rest are ignored with a warning. | official docs |
| Priority order | `uv.lock` > `Pipfile` > `environment.yml` > `requirements.txt` > `pyproject.toml` | official docs |
| Is the `[project.scripts]` entry point used? | No. Community Cloud runs `streamlit run <entrypoint file>`, not the package console script. | official docs |

Consequence for this repo: commit `uv.lock` (already present), keep `pyproject.toml` for local tooling, and do not add `requirements.txt`. The deployed app still needs a top-level Streamlit script; `letters_to_santa_ai.main:main` is not the entrypoint.

#### 2.2 Python version

| Question | Answer | Source |
|---|---|---|
| Default version | 3.12 | official docs |
| Selectable versions | All Python releases still receiving security support; an unsupported pin is force-upgraded to the oldest supported release | official docs |
| Streamlit requirement | `streamlit` 1.68.0 declares `requires-python = ">=3.11"` | Streamlit repo |
| This repo | `requires-python = ">=3.12"` | repo |

Pinning 3.12 in the deploy dialog matches both the repo and the platform default.

#### 2.3 System libraries

| Question | Answer | Source |
|---|---|---|
| Base image | Debian 11 ("bullseye") | official docs |
| Extra apt packages | `packages.txt` at repo root, one package per line, installed with `apt-get` | official docs |
| Path rules | Forward slashes only; working directory is the repo root | official docs |
| Config file | Root `.streamlit/config.toml` is shared; a config next to a subdirectory entrypoint is also read and takes precedence | official docs |

`geopandas`/`osmnx` would pull GDAL/GEOS/PROJ either from wheels or from `packages.txt`; that is one reason to keep them off the deployed path.

#### 2.4 Memory, CPU, disk

| Resource | Limit | Notes | Source |
|---|---|---|---|
| CPU | 0.078 cores minimum, 2 cores maximum | burstable; exceeding shows "🤯 This app has gone over its resource limits." | official docs |
| Memory | 690 MB minimum, 2.7 GB maximum | OOM shows "😦 Oh no." | official docs |
| Disk | 50 GB maximum | container-local and ephemeral | official docs |
| Persistence | none guaranteed; local files may be deleted at any time | only GitHub-tracked files are guaranteed | staff forum |

"Ephemeral disk" is not stated as a hard guarantee on the main deploy page; the strongest primary statements are Streamlit staff answers on the forum (Caroline, 2022; mathcatsand, 2025). Treat it as operational fact.

#### 2.5 Outbound network

| Question | Answer | Source |
|---|---|---|
| Can the app make outbound HTTPS calls? | Yes; this is how OpenRouter, Nominatim, and Overpass are reached. | official docs / observed pattern |
| Is egress allowlisted or blocked? | Not documented as restricted. The status page publishes egress IPs that "may change at any time". | official status page |
| Are inbound connections to arbitrary ports allowed? | No. Only the Streamlit HTTP endpoint is exposed. | official docs |

#### 2.6 Secrets

| Question | Answer | Source |
|---|---|---|
| How are secrets supplied? | Paste `secrets.toml` contents into the app's Advanced settings / app settings; they are stored with the app, not in the repo. | official docs |
| How are they read? | `st.secrets[...]`; root-level keys are also injected as environment variables. | official docs |
| What happens if missing? | `st.secrets` raises `FileNotFoundError` or `KeyError`; wrap reads and degrade gracefully. | official docs |
| Size limit? | Not documented. | official docs |
| Rotation | Change in app settings; triggers a reboot. | official docs |

The OpenRouter key belongs in secrets, never in `uv.lock`, code, or a committed `.env`.

#### 2.7 Session lifetime and restart

| Event | Behaviour | Source |
|---|---|---|
| Idle | App sleeps after 12 hours with no traffic; any visit wakes it. | official docs |
| Browser reload / new tab | `st.session_state` is per tab and is lost. | official docs |
| Disconnect | Reconnect only within `server.disconnectedSessionTTL` (default 120 s). | official docs |
| Server crash / reboot / redeploy | Session state and any runtime-written files are lost. | official docs + staff forum |
| Repo push | Triggers rebuild; dependency changes force a full redeploy. | official docs |
| Update rate limit | Repo-driven updates are rate-limited to 5 per minute. | official docs |

#### 2.8 Public traffic and platform limits

| Question | Answer | Source |
|---|---|---|
| Visitor rate limit | Not documented per app; public apps are open to anyone. | official docs |
| Private apps | One private app at a time. | official docs |
| Custom domain | Not offered; apps live at `<subdomain>.streamlit.app`. | official docs |
| Hosting region | US only. | official docs |
| Forced config | `client.showErrorDetails=false`, `runner.fastReruns=true`, `server.runOnSave=true`, `server.enableXsrfProtection=false`, `browser.gatherUsageStats=true`. | official docs |
| Upload / message size | `server.maxUploadSize` and `server.maxMessageSize` default to 200 MB. | official docs |

Because error details are hidden from visitors, fallback UI must be explicit rather than relying on tracebacks.

#### 2.9 Repository and artifact size

| Limit | Value | Source |
|---|---|---|
| Git warning | 50 MiB per file | GitHub docs |
| Hard block | 100 MiB per file | GitHub docs |
| Browser upload | 25 MiB per file | GitHub docs |
| Recommended repo size | < 1 GB, strongly < 5 GB | GitHub docs |

Demo letters, images, and route GeoJSON should stay well under these caps; large rasters or full OSM extracts do not belong in the repo.

#### 2.10 FastAPI / custom ports

| Question | Answer | Source |
|---|---|---|
| Can a second HTTP server be exposed? | No. The platform runs one `streamlit run` process and exposes only its port. | official docs |
| Is Streamlit a WSGI/ASGI app? | No; the knowledge base says Streamlit does not support the WSGI protocol. | official docs |
| Can FastAPI run in-process? | Yes, as a library called from Streamlit code, but it cannot receive public requests. | inferred from the above |
| Staff position | "Streamlit Community Cloud only supports deploying Streamlit apps." | staff forum |

A `localhost:5000` FastAPI process reported on the forum is anecdotal and not publicly reachable. Design ticket 04 around plain Python service classes, not a served API.

### 3. Component verdicts

| Component | Verdict | Constraint |
|---|---|---|
| Streamlit | runs live | the only server process; one entrypoint |
| FastAPI | avoid at runtime | no public port; in-process calls only |
| LangChain / LangGraph | runs live (in-process) | pure Python, but heavy; pin versions; keep graphs small |
| OpenRouter HTTPS | runs live | outbound OK; free tier 20 req/min, 50/day or 1000/day; handle 429 |
| geopy | cache or precompute | Nominatim 1 req/s, identifying UA, mandatory caching, shared egress IP |
| pandas | runs live | keep frames small against the 2.7 GB cap |
| pydeck / plotly / folium | runs live | rendered client-side; folium needs an HTML iframe; avoid large inline payloads |
| osmnx | avoid at runtime | heavy install, Overpass policy, large graphs |
| geopandas | avoid at runtime | GDAL/GEOS/PROJ system stack and memory |
| Pillow | runs live | light; cap image dimensions |
| Cached demo artifacts | cache or precompute | commit to repo; load via `st.cache_data`; never write to disk at runtime |

### 4. What must be precomputed or cached

Keyed to tickets 06, 07, and 12:

| Need | Required treatment | Reason |
|---|---|---|
| 10 demo letters | Commit as JSON/Markdown in the repo; load through `st.cache_data` | Zero live API on the demo path; survives restarts |
| Letter metadata / catalog | Static file or Python literal | No database on Community Cloud |
| Address → coordinates | Precompute for the demo addresses; store in the catalog | Nominatim 1 req/s, caching required, shared IP |
| Route geometry | Precompute GeoJSON per demo address | osmnx/Overpass too heavy and policy-bound at runtime |
| Route rendering | Show only when an address and geometry exist | Ticket 06 rule: route only when address exists |
| Map tiles | Client-side provider; no server-side tile fetch | Avoid runtime network and memory |
| Images / previews | Commit small PNGs; regenerate with Pillow only on demand | Ephemeral disk; 100 MiB file cap |
| API clients | `st.cache_resource` singletons, created lazily | Reuse connections; no per-rerun construction |
| File reads | `st.cache_data` with `ttl`/`max_entries` | Avoid repeated parsing within the 2.7 GB cap |
| Runtime writes | Forbidden as a persistence mechanism; temp files only within a request | Disk is ephemeral |
| Fallbacks | Explicit UI for missing key, 429, missing address, no route | Error details are hidden from visitors |

Caching rules that matter here: `st.cache_data` returns serialized copies and is scoped to the process; `st.cache_resource` is a global singleton and must be thread-safe; neither survives a reboot, and `persist="disk"` still lands on ephemeral disk. `server.maxCacheDataSize` bounds serialized cache bytes.

### 5. Open risks / things to verify at build time

- **Empty dependency set**: `pyproject.toml` currently has `dependencies = []`. If `uv.lock` is used, every runtime package (`streamlit`, `pandas`, `pydeck`, `plotly`, ...) must be declared so the lock actually contains it; otherwise the app starts without them.
- **Entrypoint shape**: confirm the repo has a top-level Streamlit script; `[project.scripts]` is ignored by Community Cloud.
- **Dependency file collision**: keep exactly one of `uv.lock`, `requirements.txt`, `pyproject.toml`-as-Poetry; a stray `requirements.txt` silently changes the resolver.
- **Poetry misread**: if `uv.lock` is ever removed, `pyproject.toml` will be parsed as Poetry and the build may fail.
- **Python drift**: pin 3.12 in the deploy dialog; an unsupported pin is force-upgraded.
- **Memory**: measure peak RSS with pandas plus any charting library under 2.7 GB; cold import cost counts toward startup.
- **OpenRouter free tier**: 20 req/min and 50/day below 10 credits purchased, 1000/day at or above; extra accounts or keys do not raise platform limits. Verify current numbers before relying on live calls.
- **Nominatim**: 1 req/s absolute, identifying User-Agent/Referer required, results must be cached, bulk and autocomplete forbidden; the shared egress IP is the quota unit.
- **Overpass**: public instances are for small, non-commercial, non-interactive use; the main instance's policy discourages app backends. Do not depend on it at runtime.
- **Ephemeral disk**: no documented persistence guarantee; only repo files survive. Do not treat `st.cache_data(persist=...)` as durable.
- **Resource-limit UX**: the platform shows generic emoji errors; build explicit fallbacks.
- **Egress IPs**: if an external service needs allowlisting, the published list may change at any time.
- **Custom domain**: not available; plan links around `*.streamlit.app`.
- **Secrets**: no documented size limit; rotation reboots the app.
- **Account requirements**: deploying needs a GitHub account and a Streamlit account; live OpenRouter calls need an API key and credits for meaningful limits. The research itself needed neither.

### 6. Sources

All accessed 2026-12-13.

| # | URL | Type |
|---|---|---|
| 1 | https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies | official Streamlit docs |
| 2 | https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app | official Streamlit docs |
| 3 | https://docs.streamlit.io/knowledge-base/deploy/resource-limits | official Streamlit docs |
| 4 | https://docs.streamlit.io/develop/concepts/architecture/caching | official Streamlit docs |
| 5 | https://docs.streamlit.io/develop/concepts/architecture/session-state | official Streamlit docs |
| 6 | https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management | official Streamlit docs |
| 7 | https://docs.streamlit.io/knowledge-base/deploy/does-streamlit-support-wsgi-protocol | official Streamlit docs |
| 8 | https://status.streamlit.io | official Streamlit status page |
| 9 | https://github.com/streamlit/streamlit/issues/9502 | streamlit/streamlit issue (uv.lock support) |
| 10 | https://operations.osmfoundation.org/policies/nominatim/ | official OSMF policy |
| 11 | https://geopy.readthedocs.io/en/stable/ | official geopy docs |
| 12 | https://wiki.openstreetmap.org/wiki/Overpass_API | OSM community wiki |
| 13 | https://openrouter.ai/docs/api-reference/limits | official OpenRouter docs |
| 14 | https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github | official GitHub docs |
| 15 | https://osmnx.readthedocs.io/en/stable/installation.html | official OSMnx docs |
| 16 | https://geopandas.org/en/stable/getting_started/install.html | official GeoPandas docs |
| 17 | https://discuss.streamlit.io/t/local-data-disappeared/116936 | Streamlit staff forum answer (mathcatsand) |
| 18 | https://discuss.streamlit.io/t/streamlit-clouds-deployed-app-writes-data-to-json-file/34941 | Streamlit staff forum answer (Caroline) |
