# Streamlit Community Cloud Constraints

Date: 2026-12-13
Status: Final
Research Ticket: [02](../issues/02-streamlit-cloud-deployment-envelope.md)

## Summary

Streamlit Community Cloud is a platform-as-a-service for hosting Streamlit applications directly from GitHub. It operates with a specific set of resource and operational constraints that dictate the architectural choices for the "Letters to Santa AI" project.

## 1. Runtime Environment

| Resource | Limit | Notes |
| :--- | :--- | :--- |
| **Operating System** | Debian 11 (Bullseye) | Standard Linux environment. |
| **Python Version** | 3.12 (Default) | Configurable via deploy settings. |
| **CPU** | ~2 Cores | Burstable; exceeding triggers resource limit warnings. |
| **Memory** | 2.7 GB RAM | OOM errors terminate the process. |
| **Disk** | 50 GB (Ephemeral) | Not persistent across reboots or idle sleeps. |
| **Session Lifetime** | 12-hour idle sleep | App wakes on new traffic; state is lost on sleep. |

## 2. Dependency Management

The platform uses `uv` for dependency resolution if a lockfile is present.

- **Priority**: `uv.lock` > `Pipfile` > `environment.yml` > `requirements.txt` > `pyproject.toml`.
- **Constraint**: `pyproject.toml` is interpreted as a **Poetry** file if no lockfile is found.
- **Decision**: Commit `uv.lock` to the repository to ensure reproducible builds.
- **System Packages**: Add required `apt` packages to a `packages.txt` file at the repo root if needed (e.g., for certain image or GIS libraries).

## 3. Architecture & Network

- **Process Model**: Runs exactly one `streamlit run` process.
- **Port Visibility**: Only the Streamlit HTTP port is exposed to the internet.
- **FastAPI In-Process**: FastAPI can be used as a library for structured service seams but **cannot** be served as a separate public API.
- **Outbound Traffic**: HTTPS egress is allowed, enabling calls to OpenRouter, Channel3, and geocoding services.
- **Secrets**: Managed via the Streamlit dashboard and accessed via `st.secrets`. Environment variables are also injected for root-level secret keys.

## 4. Performance & Reliability Strategy

Given the shared egress IP and rate limits of free-tier APIs, the app must implement the following:

- **Zero-API Demo**: 10 canonical letters and their associated artifacts (toy lists, coordinates, route geometry) must be precomputed and committed to the repository.
- **Mandatory Caching**: All external calls and heavy file reads must use `st.cache_data` or `st.cache_resource`.
- **Avoid Heavy Libraries**: Do not import `osmnx` or `geopandas` at runtime. Use light alternatives like `geopy` (with caching) and precomputed GeoJSON for maps.
- **Graceful Degradation**: Error details are hidden from public visitors; the app must provide explicit UI feedback for API failures (429s, 500s).

## 5. Persistence

- **No Local DB**: Do not use SQLite for long-term storage unless it is treated as a read-only artifact.
- **Ephemeral Writes**: Runtime file writes are allowed for temporary processing but will be lost when the container restarts.
- **Artifacts**: All demo data must be tracked in Git.

## 6. Primary Sources

- [Streamlit Cloud Dependencies](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies)
- [Resource Limits Knowledge Base](https://docs.streamlit.io/knowledge-base/deploy/resource-limits)
- [Secrets Management](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)
- [Nominatim Usage Policy](https://operations.osmfoundation.org/policies/nominatim/)
- [OpenRouter API Limits](https://openrouter.ai/docs/api-reference/limits)
