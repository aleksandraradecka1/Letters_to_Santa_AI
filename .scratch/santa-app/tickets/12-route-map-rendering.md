# 12: Route map rendering

**What to build:** Route rendering — car-mode routes via streamlit-folium with live OpenStreetMap tiles as the background map, the route as a polyline and stop Addresses as markers; Sleigh Mode arcs densified into polylines for display (densification max vertex count from config); client-side animated presentation (sleigh moves along the densified arc polylines; car moves along the street polyline; no committed animation assets); Base of Operations search box defaulting to Rovaniemi, Finland; base search failure keeps Rovaniemi with the exact message "Santa couldn't find that base — he'll start from his home in Rovaniemi!".

**Blocked by:** 01, 02, 07, 08

**Status:** resolved

## Handoff from ticket 10 (UI)

Ticket 10 shipped a data-only route section. It renders the mode label, the ordered
stop addresses, the base name and any fallback notice, but deliberately no map and
no animation. Ticket 12 replaces/extends that rendering.

Where to plug in:

- `src/letters_to_santa_ai/ui/views.py` — `RouteView` currently carries `heading`,
  `mode_label`, `note`, `base_label`, `stops` (ordered addresses), `fallback_notice`.
  Add whatever the map/animation needs.
- `src/letters_to_santa_ai/ui/presenter.py` — `UiPresenter._route(...)` builds the
  `RouteView` from a `RouteResult` plus the letters (stop addresses are recovered by
  matching each `route.stops` coordinate back to a letter's `geocoded_address`).
- `src/letters_to_santa_ai/ui/streamlit_app.py` — `SantaApp._render_route(...)` is the
  rendering seam: heading, mode badge, base caption, stops line, fallback notice.
  This is where the streamlit-folium map and the client-side animation go.

Data already available on `RouteResult`:

- `mode` — `RouteMode.XMAS_CAR` (`"car"`) or `RouteMode.SLEIGH_MODE` (`"sleigh"`).
- `stops` — ordered `tuple[GeoCoord, ...]` (visiting order, already computed).
- `geometry` — car: `{"type": "LineString", "coordinates": [[lon, lat], ...]}`;
  sleigh: `{"type": "MultiLineString", "coordinates": [[[lon, lat], ...], ...]}`
  (one arc segment per stop).
- `fallback_notice` — set when a car route fell back to Sleigh Mode.

Config already in place (do not hardcode):

- `SERVICES.MAP` — `tile_provider`, `tiles_url`, `attribution` for the OSM basemap.
- `ROUTING.sleigh_arc_vertices` — densification max vertex count for sleigh arcs.
- `ROUTING.default_base` — Rovaniemi, Finland.
- `streamlit-folium` is already a declared dependency.

Base of Operations search box:

- Use `BaseOfOperationsResolver(geocoder, default_base, notices)` in
  `src/letters_to_santa_ai/workflow/base_of_operations.py`. A blank query keeps the
  previous base silently; a failed or unmatched search keeps the previous base
  (default Rovaniemi) and returns `NOTICES.base_not_found` for the exact message.
- The search box belongs in the compose/route UI; ticket 10 did not wire it.

- [x] rendering tests with fake geometry for car and sleigh modes
- [x] base search failure test

## Comments

Implemented in `3519bae`, with a follow-up in `585ec06`.

- **2026-12-20** — Implemented. `RouteView` now carries `is_car`, `base_point`,
  `stop_points`, `paths`, `tiles_url`, `attribution` and `map_unavailable`;
  `UiPresenter.result_view(result, base_name=None)` fills them from the route
  geometry and config. New pure module `src/letters_to_santa_ai/ui/route_map.py`
  with `RouteMapBuilder.build(view)` draws an animated `folium.plugins.AntPath`
  per polyline (one for a car LineString, one per sleigh arc segment) plus emoji
  markers for the base and stops, on live OSM tiles. `SantaApp._render_route`
  renders it through `st_folium`, falling back to the text stop list and the
  "Santa's map is unavailable right now" notice on any failure. The compose
  screens gained a Base of Operations search box (`base-query` / `set-base`)
  backed by `BaseOfOperationsResolver`, which keeps Rovaniemi and shows the exact
  not-found notice on a failed search. `UiServices` gained `base_resolver`; the
  map and base copy live in the `UI` config section. Tests: `tests/test_route_map.py`
  (fake car/sleigh geometry), presenter map-data tests, and AppTest base-search
  failure plus sleigh render tests.
