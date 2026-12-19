# Demo letter catalog and cached artifacts

Type: grilling
Status: resolved
Blocked by: 01, 05, 09
Assignee: none

## Answer

### 1. The Demo set

Five Demo Letters, all text (image letters are not part of the Demo set). Failure-path demos are excluded: they are covered by the internal tests only, not exposed as Demo Letters. Each letter in a batch is from a totally separate child — different name, wishes, and address.

| # | Demo id | Letters | Each letter from a separate child | Paths exercised | Route mode |
| --- | --- | --- | --- | --- | --- |
| 1 | `sleigh-batch` | 5 | yes | batch + Sleigh Mode (any address >= 50 km from Base) | Sleigh Mode arcs, travel-optimized stop order |
| 2 | `car-batch` | 3 | yes | batch + Xmas Car (all addresses < 50 km) | Xmas Car polyline, optimized waypoint order |
| 3 | `car-single` | 1 | n/a | single + Xmas Car | Xmas Car polyline |
| 4 | `no-address` | 1 | n/a | single + no address | none (no map) |
| 5 | `heart` | 1 | n/a | single + emotional-wish rejection (warm magic reply) | none (no route) |

Dropped from the original ten: the image demo (all Demo Letters are text), the non-letter rejection demo, and the failure-path demos (geocode-fail, catalogue-unavailable, car-fallback).

### 2. Artifact set per Demo Letter

Per-demo folder (Option A):

```
demos/
  manifest.json
  <demo-id>/
    letters/<NN>.txt
    extraction/<NN>.json
    products.json
    images/
    geocodes.json        # only when at least one letter has an address
    route.json           # only when at least one address is geocoded
```

- `letters/`: one text file per letter.
- `extraction/`: one extraction snapshot per letter, named `<NN>.json` with NN as a two-digit zero-padded number in letter order (01, 02, ...).
- `products.json`: product snapshot for the demo: all ProductMatches across the letters (identical Toys searched once and reused).
- `images/`: cached product image files, downloaded from Channel3 image URLs (`images[].url`, `images[].cleaned_url`, `sticker_url`).
- `geocodes.json`: geocoding results for all letters of the demo, merged into one file (only for demos with at least one address).
- `route.json`: route geometry in GeoJSON (polyline for Xmas Car; arc segments for Sleigh Mode) in travel-optimized stop order (only for demos with at least one geocoded address).
- Demos without an address (`no-address`, `heart`) have no `geocodes.json` and no `route.json`.
- No animation frames; route geometry carries the route (animation is decided under ticket 08).

### 3. Live runs vs Demo runs

A Demo run reads only the committed artifacts and makes zero live API calls (with the Background map exception). If a Demo Letter's artifact is missing or corrupt, it shows exactly "This demo letter is unavailable right now — please try another". A live run never auto-switches to a Demo Letter.

### 4. Map rendering for car-mode demos

Car-mode demos (`car-batch`, `car-single`) render the route with streamlit-folium (Folium): route coordinates as a PolyLine, stop addresses as markers. The basemap is live OpenStreetMap (Folium default tile layer) — the only exception to the zero-live-API Demo guarantee. Sleigh Mode arcs cannot be drawn as great-circle curves by Folium; each arc is densified into a polyline for display.

### 5. Failure-path demos

geocode-fail, catalogue-unavailable, and car-fallback are not Demo Letters; they are covered by the internal tests (Ticket 10).
