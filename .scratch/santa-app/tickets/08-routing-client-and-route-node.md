# 08: Routing client and route node

**What to build:** The route node plus the OSRM client (/trip/v1/{profile}/{coordinates} with source=first, destination=any, roundtrip=false for multi-stop routes; /route suffices for a single car leg; returns polyline or GeoJSON; 10 s timeout, one retry after 1 s); mode chosen once per route from the farthest geocoded stop (all under 50 km → Xmas Car; any at or above 50 km → Sleigh Mode for the whole route); travel-optimized stop order; route geometry as one continuous route from the Base to the last stop, no return; Sleigh Mode arcs as Great Circle segments; OSRM failure → whole route falls back to Sleigh Mode, affected deliveries labelled exactly "Santa will come by sleigh for this delivery!".

**Blocked by:** 01, 02, 05, 07

**Status:** resolved

- [x] unit tests with a fake router for the mode rule and ordering
- [x] contract tests with recorded fixtures for the routing responses
- [x] sleigh fallback test

## Comments

Implemented in `a9a1e4e`, with review fixes in `0980aad`. `src/letters_to_santa_ai/workflow/route.py` picks the mode from the farthest geocoded stop and the OSRM client (`src/letters_to_santa_ai/clients/routing.py`) returns the travel-optimized geometry, falling back to Sleigh Mode when road routing fails. Covered by `tests/test_routing_contract.py`, `tests/test_routing_client.py`, `tests/test_route_node.py` and `tests/test_routing_utils.py`.
