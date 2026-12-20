# Letters to Santa AI

Share a child's letter to Santa and watch it turn into a toy shopping list and a Santa delivery route from Rovaniemi — or try one of the ready-made demo letters.

## Setup

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/).
2. Install the project and its dependencies:

   ```bash
   uv sync
   ```

3. Optionally add your own keys in a local `.env` file:

   ```env
   OPENROUTER_API_KEY=your-key
   CHANNEL3_TOKEN=your-token
   ```

   The app still works without keys, with clearly labelled fallbacks and demo letters.

## Run

```bash
uv run streamlit run app.py
```

## Test

```bash
uv run pytest
```

## Deploy

The app runs as one Streamlit app on Streamlit Community Cloud. See
[docs/deployment.md](docs/deployment.md) for the deploy steps and the release
smoke checklist.
