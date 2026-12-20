"""Build the interactive folium map that draws Santa's route."""

import logging

import folium
from folium import plugins

from letters_to_santa_ai.config import AppConfig
from letters_to_santa_ai.ui.views import MapPointView, RouteView

LOGGER = logging.getLogger(__name__)


class RouteMapBuilder:
    """Draw Santa's route, base and delivery stops on a live background map."""

    def __init__(self, config: AppConfig) -> None:
        """Store the configuration whose map settings every map is built from."""
        self._config = config

    def build(self, view: RouteView) -> folium.Map:
        """Build the folium map for one route view."""
        ui = self._config.ui
        map_ = folium.Map(
            location=self._centre(self._all_points(view)),
            zoom_start=ui.route_map_zoom_car if view.is_car else ui.route_map_zoom_sleigh,
            tiles=view.tiles_url,
            attr=view.attribution,
        )
        for path in view.paths:
            if len(path) < 2:
                continue
            plugins.AntPath(
                locations=[list(point) for point in path],
                color=ui.route_map_car_color if view.is_car else ui.route_map_sleigh_color,
                weight=ui.route_map_path_weight,
                opacity=ui.route_map_path_opacity,
                delay=ui.route_map_animation_delay,
            ).add_to(map_)
        self._add_marker(map_, view.base_point, ui.route_map_base_mark)
        for point in view.stop_points:
            self._add_marker(map_, point, ui.route_map_stop_mark, point.order)
        return map_

    def _all_points(self, view: RouteView) -> list[tuple[float, float]]:
        """Collect every latitude and longitude pair the map should cover."""
        points = [point for path in view.paths for point in path]
        points.append((view.base_point.latitude, view.base_point.longitude))
        points.extend((point.latitude, point.longitude) for point in view.stop_points)
        return points

    def _centre(self, points: list[tuple[float, float]]) -> list[float]:
        """Return the middle latitude and longitude of the given points."""
        latitudes = [point[0] for point in points]
        longitudes = [point[1] for point in points]
        return [
            (min(latitudes) + max(latitudes)) / 2,
            (min(longitudes) + max(longitudes)) / 2,
        ]

    def _add_marker(
        self,
        map_: folium.Map,
        point: MapPointView,
        mark: str,
        order: int | None = None,
    ) -> None:
        """Add one labelled emoji marker, badged with its stop order when set."""
        folium.Marker(
            location=[point.latitude, point.longitude],
            tooltip=point.label,
            icon=folium.DivIcon(html=self._marker_html(mark, order)),
        ).add_to(map_)

    def _marker_html(self, mark: str, order: int | None) -> str:
        """Wrap a marker emoji in a numbered badge when a stop order is given."""
        if order is None:
            return mark
        ui = self._config.ui
        return (
            "<div style='position:relative;font-size:22px;line-height:1'>"
            f"{mark}"
            "<span style='position:absolute;top:-7px;right:-9px;"
            f"background:{ui.route_map_stop_number_background};"
            f"color:{ui.route_map_stop_number_color};border-radius:50%;"
            "font-size:11px;font-weight:700;min-width:16px;height:16px;"
            "line-height:16px;text-align:center;padding:1px 3px'>"
            f"{order}</span></div>"
        )
