# 08: Routing client and route node

**What to build:** The route node plus the OSRM client (/trip/v1/{profile}/{coordinates} with source=first, destination=any, roundtrip=false for multi-stop routes; /route suffices for a single car leg; returns polyline or GeoJSON; 10 s timeout, one retry after 1 s); mode chosen once per route from the farthest geocoded stop (all under 50 km → Xmas Car; any at or above 50 km → Sleigh Mode for the whole route); travel-optimized stop order; route geometry as one continuous route from the Base to the last stop, no return; Sleigh Mode arcs as Great Circle segments; OSRM failure → whole route falls back to Sleigh Mode, affected deliveries labelled exactly "Santa will come by sleigh for this delivery!".

**Blocked by:** 01, 02, 05, 07

**Status:** ready-for-agent

- [ ] unit tests with a fake router for the mode rule and ordering
- [ ] contract tests with recorded fixtures for the routing responses
- [ ] sleigh fallback test
