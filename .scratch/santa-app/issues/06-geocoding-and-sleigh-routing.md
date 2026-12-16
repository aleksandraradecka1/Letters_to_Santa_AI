# Geocoding and Santa's sleigh routing

Type: grilling
Status: resolved

## Answer

### 1. Starting Point
- **Default:** Rovaniemi, Finland.
- **Customization:** A text search box (geocoded via Nominatim) allows the user to change Santa's "Base of Operations".

### 2. Hybrid Routing Strategy
The app uses two distinct visual modes. The mode is chosen once per route from the farthest geocoded stop from the Base of Operations:

| Mode | Distance Threshold | Method | Rationale |
| :--- | :--- | :--- | :--- |
| **Xmas Car** | all stops < 50 km | OSRM API (HTTP) | Real road paths for local "neighborhood" deliveries. |
| **Sleigh Mode** | any stop >= 50 km | Great Circle Arcs (Math) | Flight simulation for global travel; avoids heavy OSM data/memory. |

For a mixed-distance batch, the whole route uses Sleigh Mode so the visualization stays coherent.

### 3. Stop Order and Route Shape
- **Route shape:** one continuous route in visit order, starting at the Base of Operations and ending at the last stop. No return to Base.
- **Order is optimized (not letter order):** when a batch has more than one geocoded address, the app computes a travel-optimized visit order.
- **Xmas Car optimization:** use OSRM `GET /trip/v1/{profile}/{coordinates}` (TSP heuristic; brute force for <10 points) with `source=first` (Base), `destination=any`, `roundtrip=false`. The response provides the optimized waypoint order (`waypoint_index`) and route geometry/legs.
- **Sleigh Mode optimization:** compute the optimized order locally from great-circle distance (the batch is at most ~5 stops, so exact/near-exact search is trivial). Draw Great Circle arcs between consecutive stops in that order.
- **Single stop:** Base -> stop, no optimization needed.

### 4. Implementation Details
- **Geocoding:** `geopy` with Nominatim.
    - **Policy:** 1 req/s delay, identifying User-Agent, mandatory result caching via `st.cache_data`.
- **Street Routing:** OSRM public API (HTTP).
    - Use `/trip` for optimized multi-stop car routes; `/route` is sufficient for a single car leg.
    - Returns polyline/GeoJSON geometry.
    - Zero native geospatial libraries (`osmnx`/`geopandas`) are imported at runtime.
- **No-Address Behavior:** If an address cannot be geocoded, the map is omitted or shows a "Base Only" view, while the shopping list still renders with a clear "Address not found on Santa's map" notice.

### 5. Precomputation
- For the **10 Demo Letters**, all coordinates, optimized stop order, and route geometries (both Car and Sleigh as applicable) are precomputed and committed to the repo as JSON/GeoJSON.
- Runtime API calls are used **only** for new user-inputted letters.
