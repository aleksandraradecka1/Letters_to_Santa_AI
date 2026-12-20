# 11: Demo catalog and artifacts

**What to build:** The committed Demo artifacts for the five Demos (sleigh-batch 5 letters, car-batch 3, car-single 1, no-address 1, heart 1; each batch letter from a separate child): per-demo folders with letters (already authored), extraction/NN.json snapshots, products.json (all ProductMatches across the letters; identical Toys searched once and reused), images/ (cached product images), geocodes.json (only when at least one letter has an address), route.json (GeoJSON; polyline for Xmas Car, arc segments for Sleigh Mode in travel-optimized order; only when at least one Address is geocoded), plus demos/manifest.json; a Demo Letter's missing or corrupt artifact shows the exact message "This demo letter is unavailable right now — please try another".

**Blocked by:** 01, 02, 04, 06, 07, 08

**Status:** ready-for-agent

- [ ] artifacts produced from live services as a one-off preparation
- [ ] a Demo run reads only the committed artifacts and makes zero live API calls, with no secrets needed
- [ ] artifact schema and snapshot tests match the committed JSON
