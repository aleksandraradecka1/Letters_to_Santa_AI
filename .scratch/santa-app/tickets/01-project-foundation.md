# 01: Project foundation: uv package, Streamlit entry, typed config, logging

**What to build:** A uv-managed Python package that runs the public app: a top-level `app.py` Streamlit entry script, the `services/`, `workflow/`, and `clients/` subpackages under `src/letters_to_santa_ai/`, a top-level `config.yaml` with the `MODEL`, `SAFETY`, `PATHS`, and `SERVICES` sections, a single typed dataclass config loader built on `yaml.safe_load`, one-time logging setup reading from the config, and secret loading from `.env` locally or Streamlit Secrets on Cloud (`OPENROUTER_API_KEY`, `CHANNEL3_TOKEN`), with no `osmnx` or `geopandas` import on the deployed path.

**Blocked by:** None (can start immediately)

**Status:** resolved

- [x] `uv sync` installs all runtime dependencies (streamlit, pydantic, pyyaml, python-dotenv, langgraph, langchain, langchain-openai, the Channel3 client (SDK or requests), geopy, requests, pillow) plus dev pytest
- [x] config.yaml loads through the typed loader into dataclasses; missing or invalid config fails loudly at startup
- [x] every module logs through `logging.getLogger(__name__)`; no `print`; handlers, level, and format are set once from the config
- [x] `osmnx` and `geopandas` are never imported on the deployed path

## Comments

Implemented in `8f85c33`, with review fixes in `c8940d0`. The uv package, the top-level `app.py` Streamlit entry, the typed config loader (`src/letters_to_santa_ai/config.py` over `config.yaml`), one-time logging setup (`src/letters_to_santa_ai/logging_setup.py`) and secret loading (`src/letters_to_santa_ai/secrets.py`) landed here. Covered by `tests/test_config.py`, `tests/test_logging_setup.py`, `tests/test_secrets.py` and `tests/test_bootstrap.py`.
