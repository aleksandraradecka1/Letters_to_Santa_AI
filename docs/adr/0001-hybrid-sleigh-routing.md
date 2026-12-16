# ADR 0001: Hybrid Routing Strategy (Xmas Car vs. Sleigh Mode)

## Context
The app must be deployable to Streamlit Community Cloud, which has strict memory (2.7 GB) and CPU (2 cores) limits. Heavy geospatial libraries like `osmnx` and `geopandas` drag in native dependencies (GDAL, GEOS) and consume significant memory for graph processing, making them unsuitable for live runtime use on the platform.

## Decision
We will use a hybrid routing strategy that avoids heavy native libraries at runtime:
1.  **Xmas Car (< 50 km):** For short distances, the app will fetch street-level routing geometry via the public OSRM HTTP API. This provides realistic "last-mile" delivery paths without local graph processing.
2.  **Sleigh Mode (>= 50 km):** For longer distances, the app will calculate Great Circle arcs (mathematical curves) between points. This simulates flight and requires zero external data or heavy computation.

## Consequences
- **Positive:** The app remains lightweight, fast, and stable on Streamlit Community Cloud.
- **Positive:** No need to manage complex native builds or large OSM graph files in the repo.
- **Negative:** Street-level routing is only available for local deliveries; long-distance "road trips" are visually simplified to flight arcs.
- **Requirement:** Nominatim (geocoding) and OSRM (routing) results must be cached to respect rate limits.
