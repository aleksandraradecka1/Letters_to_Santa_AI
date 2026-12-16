# Geocoding & Santa's Sleigh Routing

Date: 2026-12-13
Status: Final
Research Ticket: [06](../issues/06-geocoding-and-sleigh-routing.md)

## Summary

The "Letters to Santa AI" application visualizes the journey from Santa's base to the sender's location. To stay within Streamlit Cloud's resource limits and comply with external service policies, we use a hybrid routing strategy that avoids heavy local geospatial libraries.

## 1. Geocoding Strategy

We resolve extracted addresses to latitude/longitude coordinates using `geopy` and the **Nominatim** (OpenStreetMap) API.

- **Policy Compliance**:
    - Maximum 1 request per second.
    - Mandatory identifying `User-Agent`.
    - Result caching via `st.cache_data` is required.
- **Starting Point**: Defaults to Rovaniemi, Finland, but can be updated by the user via a geocoded search bar.

## 2. Hybrid Routing Strategy

The application chooses one mode per route based on the farthest geocoded stop from the Base of Operations. Mixed-distance batches use Sleigh Mode for the whole route.

| Mode | Distance | Method | Visual Effect |
| :--- | :--- | :--- | :--- |
| **Xmas Car** | all stops < 50 km | OSRM Public API | Realistic road-network paths (polylines) for local deliveries. |
| **Sleigh Mode** | any stop >= 50 km | Great Circle Arcs | Curved flight paths (arcs) for long-distance global travel. |

## 3. Stop Order and Route Shape

- The route is one continuous path in visit order: `Base -> stop 1 -> ... -> last stop` (no return to Base).
- Stop order is optimized for travel, not taken from letter order.
- **Xmas Car:** use OSRM `GET /trip/v1/{profile}/{coordinates}` with `source=first`, `destination=any`, `roundtrip=false`. The endpoint solves TSP (brute force for <10 points, farthest-insertion heuristic for >=10) and returns optimized waypoint order plus route geometry.
- **Sleigh Mode:** compute the optimized order locally from great-circle distance (batches are <= ~5 stops, so exact/near-exact search is cheap). Draw arcs in that order.

## 4. Technical Constraints

- **No Heavy GIS Libraries**: `osmnx` and `geopandas` are explicitly avoided at runtime due to their heavy system dependencies (GDAL, GEOS) and high memory footprint.
- **Service Dependency**: OSRM is accessed via HTTP. If the service is down, the app falls back to Great Circle lines (direct flight) for all distances.

## 5. Precomputation (Demo Mode)

To ensure a zero-API experience for the demo:
- Coordinates for the 10 demo letters are pre-cached and committed to the repository.
- Optimized stop order and route geometries (GeoJSON) for the demo letters are precomputed and committed.
- Live API calls are triggered only when a user uploads a new, custom letter.

## 6. Sources

- [Nominatim Usage Policy](https://operations.osmfoundation.org/policies/nominatim/)
- [OSRM HTTP API Documentation](https://project-osrm.org/docs/v5.24.0/api/) (includes `/trip` route optimization)
- [Geopy Documentation](https://geopy.readthedocs.io/en/stable/)
