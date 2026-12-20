"""Tests for the pure folium map builder that draws Santa's route."""

import folium
from folium import plugins

from letters_to_santa_ai.config import ConfigLoader
from letters_to_santa_ai.ui.route_map import RouteMapBuilder
from letters_to_santa_ai.ui.views import MapPointView, RouteView

TILES = "https://tiles.example/{z}/{x}/{y}.png"
ATTRIBUTION = "© Example"


def _view(
    *,
    is_car: bool,
    paths: tuple[tuple[tuple[float, float], ...], ...],
    base_point: MapPointView | None,
    stop_points: tuple[MapPointView, ...] = (),
) -> RouteView:
    """Build a route view carrying the map data under test."""
    return RouteView(
        heading="Santa's route",
        mode_label="Xmas Car" if is_car else "Sleigh Mode",
        note="Note",
        base_label="Base of Operations: Rovaniemi, Finland",
        stops=(),
        fallback_notice=None,
        is_car=is_car,
        base_point=base_point,
        stop_points=stop_points,
        paths=paths,
        tiles_url=TILES,
        attribution=ATTRIBUTION,
        map_unavailable="Santa's map is unavailable right now",
    )


def _layers(map_: folium.Map, kind: type) -> list:
    """Return the map layers of one kind in the order they were added."""
    return [layer for layer in map_._children.values() if isinstance(layer, kind)]


def _tooltips(markers: list) -> list[str]:
    """Return the tooltip text of every marker in order."""
    return [
        child.text
        for marker in markers
        for child in marker._children.values()
        if isinstance(child, folium.Tooltip)
    ]


def test_car_route_draws_one_animated_polyline_and_two_markers():
    """A car route draws its street polyline and a marker per point and stop."""
    config = ConfigLoader().load()
    view = _view(
        is_car=True,
        paths=(((66.5039, 25.7294), (66.497551, 25.7247793)),),
        base_point=MapPointView(66.5039, 25.7294, "Rovaniemi, Finland"),
        stop_points=(MapPointView(66.497551, 25.7247793, "Rovakatu 1"),),
    )

    map_ = RouteMapBuilder(config).build(view)

    paths = _layers(map_, plugins.AntPath)
    markers = _layers(map_, folium.Marker)
    assert len(paths) == 1
    assert paths[0].locations == [[66.5039, 25.7294], [66.497551, 25.7247793]]
    assert paths[0].options["color"] == config.ui.route_map_car_color
    assert paths[0].options["delay"] == config.ui.route_map_animation_delay
    assert len(markers) == 2
    assert _tooltips(markers) == ["Rovaniemi, Finland", "Rovakatu 1"]
    assert map_.location == [66.5007255, 25.72708965]


def test_sleigh_route_draws_one_polyline_per_densified_arc():
    """A sleigh route draws each densified arc segment as its own polyline."""
    config = ConfigLoader().load()
    view = _view(
        is_car=False,
        paths=(
            ((66.5039, 25.7294), (66.49, 25.72)),
            ((66.49, 25.72), (66.47, 25.70)),
        ),
        base_point=MapPointView(66.5039, 25.7294, "Rovaniemi, Finland"),
    )

    map_ = RouteMapBuilder(config).build(view)

    paths = _layers(map_, plugins.AntPath)
    assert len(paths) == 2
    assert paths[0].locations == [[66.5039, 25.7294], [66.49, 25.72]]
    assert paths[1].locations == [[66.49, 25.72], [66.47, 25.70]]
    assert paths[0].options["color"] == config.ui.route_map_sleigh_color


def test_map_uses_the_configured_tiles_and_zoom():
    """The map draws the configured tiles, attribution and zoom."""
    config = ConfigLoader().load()
    view = _view(
        is_car=False,
        paths=(),
        base_point=MapPointView(66.5039, 25.7294, "Rovaniemi, Finland"),
    )

    map_ = RouteMapBuilder(config).build(view)

    tile = _layers(map_, folium.TileLayer)[0]
    assert tile.tiles == TILES
    assert tile.options["attribution"] == ATTRIBUTION
    assert map_.options["zoom"] == config.ui.route_map_zoom_sleigh


def test_map_falls_back_to_the_default_base_without_any_points():
    """A route view without points centres the map on Santa's default base."""
    config = ConfigLoader().load()
    view = _view(is_car=True, paths=(), base_point=None)

    map_ = RouteMapBuilder(config).build(view)

    base = config.routing.default_base
    assert map_.location == [base.latitude, base.longitude]
    assert _layers(map_, plugins.AntPath) == []
    assert _layers(map_, folium.Marker) == []


def test_short_paths_with_a_single_point_are_not_drawn():
    """A path with fewer than two points cannot become a polyline."""
    config = ConfigLoader().load()
    view = _view(
        is_car=True,
        paths=(((66.5039, 25.7294),),),
        base_point=MapPointView(66.5039, 25.7294, "Rovaniemi, Finland"),
    )

    map_ = RouteMapBuilder(config).build(view)

    assert _layers(map_, plugins.AntPath) == []
