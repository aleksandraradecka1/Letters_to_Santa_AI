# Letters to Santa AI

This is a Streamlit app that allows the user to input a letter to Santa (typed or photographed) and then turns it into a toy shopping list and a Santa delivery route. LangGraph orchestrates the workflow: OpenRouter reads the letter, Channel3 performs a semantic search to obtain the toys, Nominatim geocodes the address, OSRM plans the route, and Folium draws the map.

<img src="images/streamlit.png" width="120" alt="Streamlit"> <img src="images/langgraph.png" width="120" alt="LangGraph"> <img src="images/openrouter.png" width="120" alt="OpenRouter"> <img src="images/channel3.svg" width="120" alt="Channel3"> <img src="images/osm.jpg" width="120" alt="Nominatim"> <img src="images/osrm.svg" width="120" alt="OSRM"> <img src="images/folium.png" width="120" alt="Folium">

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

## Deploy

The app runs on Streamlit Community Cloud. Please visit the link: [app](https://letters-to-santa-ai.streamlit.app)

![Demo](images/app_demo.png)
