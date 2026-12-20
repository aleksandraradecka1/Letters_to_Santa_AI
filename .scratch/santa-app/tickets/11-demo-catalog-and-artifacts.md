# 11: Demo catalog and artifacts

**What to build:** The committed Demo artifacts for the five Demos (sleigh-batch 5 letters, car-batch 3, car-single 1, no-address 1, heart 1; each batch letter from a separate child): per-demo folders with letters (already authored), extraction/NN.json snapshots, products.json (all ProductMatches across the letters; identical Toys searched once and reused), images/ (cached product images), geocodes.json (only when at least one letter has an address), route.json (GeoJSON; polyline for Xmas Car, arc segments for Sleigh Mode in travel-optimized order; only when at least one Address is geocoded), plus demos/manifest.json; a Demo Letter's missing or corrupt artifact shows the exact message "This demo letter is unavailable right now — please try another".

**Blocked by:** 01, 02, 04, 06, 07, 08

**Status:** resolved

- [x] artifacts produced from live services as a one-off preparation
- [x] a Demo run reads only the committed artifacts and makes zero live API calls, with no secrets needed
- [x] artifact schema and snapshot tests match the committed JSON

## Comments

Implemented in `6fb595d`.

- `src/letters_to_santa_ai/services/demo_catalog.py` lists the demos from `demos/manifest.json` and loads one demo's letters, `extraction/NN.json` snapshots, `products.json`, `geocodes.json`, `route.json` and cached `images/`, raising `DemoUnavailable` for any missing or corrupt artifact.
- `src/letters_to_santa_ai/services/demo_runner.py` replays a demo through the existing pure nodes (preflight, extract, santa-check, find-products, geocode, assemble) with artifact-backed adapters, so a Demo run makes zero live calls and needs no secrets. The `AssembleNode` now takes any route provider callable instead of a `RouteNode`.
- `src/letters_to_santa_ai/services/demo_builder.py` (console script `build-demo-artifacts`) produced all five demos once from the live OpenRouter, Channel3, Nominatim and OSRM services; the results are committed under `demos/`.
- Four invented Rovaniemi addresses in `car-batch` and `car-single` did not geocode, so they were changed to real nearby Rovaniemi streets; they now resolve inside the Sleigh Mode distance, keeping those demos in Xmas Car mode.
- `demos/manifest.json` carries only demo ids and letter counts; the theme names stay with ticket 10.
- A code review followed: `DemoUnavailable` now exposes the exact demo-unavailable message (`notices.demo_unavailable`), the catalog surfaces corrupt route geometry and missing cached images and checks each route's stop order against the letters' geocodes, the shared letter-file glob moved to `demo_utils`, the JSON indent and demo snapshot cost moved into config, and `tests/test_demo_builder.py` now covers the builder.

