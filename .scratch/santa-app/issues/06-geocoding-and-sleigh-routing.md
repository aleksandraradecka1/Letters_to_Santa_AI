# Geocoding and Santa's sleigh routing

Type: grilling
Status: resolved

## Answer

### 1. Starting Point
- **Default:** Rovaniemi, Finland.
- **Customization:** A text search box (geocoded via Nominatim) allows the user to change Santa's "Base of Operations".

### 2. Hybrid Routing Strategy
The app uses two distinct visual modes based on the distance between the starting point and the geocoded delivery address:

| Mode | Distance Threshold | Method | Rationale |
| :--- | :--- | :--- | :--- |
| **Xmas Car** | < 50 km | OSRM API (HTTP) | Real road paths for local "neighborhood" deliveries. |
| **Sleigh Mode** | >= 50 km | Great Circle Arcs (Math) | Flight simulation for global travel; avoids heavy OSM data/memory. |

### 3. Implementation Details
- **Geocoding:** `geopy` with Nominatim.
    - **Policy:** 1 req/s delay, identifying User-Agent, mandatory result caching via `st.cache_data`.
- **Street Routing:** OSRM public API (HTTP).
    - Returns a polyline/geometry string.
    - Zero native geospatial libraries (`osmnx`/`geopandas`) are imported at runtime.
- **No-Address Behavior:** If an address cannot be geocoded, the map is omitted or shows a "Base Only" view, while the shopping list still renders with a clear "Address not found on Santa's map" notice.
- **TSP:** Since visits are limited to small batches (~5 letters), the route is a simple sequence from the Base to each geocoded address in the order they appear in the visit, or a simple greedily-sorted sequence if batching.

### 4. Precomputation
- For the **10 Demo Letters**, all coordinates and route geometries (both Car and Sleigh) are precomputed and committed to the repo as JSON/GeoJSON.
- Runtime API calls are used **only** for new user-inputted letters.
