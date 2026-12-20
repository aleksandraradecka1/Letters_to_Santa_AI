# Deploying Letters to Santa AI

The app is a single Streamlit process, so it deploys as one Streamlit Community
Cloud app. This page shows how to put it online and the checks to run before
calling a release done.

## What you need

- A [Streamlit Community Cloud](https://share.streamlit.io) account connected to
  this GitHub repository.
- Optional keys: `OPENROUTER_API_KEY` for reading letters and `CHANNEL3_TOKEN`
  for toy search. The app still works without them, with labelled fallbacks and
  the ready-made demo letters.

## Put it online

1. Push the repository to GitHub. Keep `uv.lock` committed and do not add a
   `requirements.txt`; Streamlit Community Cloud installs from `uv.lock` first.
2. In Streamlit Community Cloud choose **New app**, pick the repository and the
   `main` branch, and set the main file to `app.py`.
3. Under **Advanced settings → Secrets**, paste the keys you have:

   ```toml
   OPENROUTER_API_KEY = "your-key"
   CHANNEL3_TOKEN = "your-token"
   ```

4. Deploy. The first boot installs the dependencies and takes a couple of
   minutes.

The app targets Python 3.12 or newer, and the demo path is fully precomputed, so
it needs no keys and no live services.

## Smoke checklist

Run these before every release. The automated checks live in `tests/` and run
offline; the live checks at the end opt in separately.

| # | Check | How to verify |
| - | ----- | ------------- |
| 1 | A clean install works | `uv sync` finishes with no errors |
| 2 | The app boots | `uv run streamlit run app.py` opens the landing page |
| 3 | The whole suite is green | `uv run pytest` |
| 4 | The offline Try path runs end to end with zero live calls | `tests/test_acceptance.py::test_the_offline_try_path_runs_every_demo_without_secrets` |
| 5 | Every secret can be missing | `tests/test_acceptance.py::test_the_app_builds_with_every_secret_missing` |
| 6 | The zero-address path shows the shopping list with no map and no route | `tests/test_acceptance.py::test_the_zero_address_path_shows_the_shopping_list_without_a_map` |
| 7 | The recorded fixtures still pin the external contracts | `tests/test_extraction_contract.py`, `tests/test_product_search_contract.py`, `tests/test_geocoding_contract.py`, `tests/test_routing_contract.py` |
| 8 | The demo artifacts still match their committed snapshots | `tests/test_demo_artifacts.py` |
| 9 | Logs never carry letters, images, queries, or secrets | `tests/test_privacy.py` |

## Running the live checks

The fixture and demo checks never touch the network. The final-stage live checks
are separate and opt in with an environment variable plus real keys:

```bash
LETTERS_TO_SANTA_LIVE_TESTS=1 uv run pytest tests/test_live_connections.py
```

```powershell
$env:LETTERS_TO_SANTA_LIVE_TESTS=1; uv run pytest tests/test_live_connections.py
```

They are skipped by default, so ordinary runs stay offline and free. When you opt
in, configure both `OPENROUTER_API_KEY` and `CHANNEL3_TOKEN` first: a missing key
fails the run loudly rather than passing quietly, so the live stage can never
report green without touching the paid providers.
