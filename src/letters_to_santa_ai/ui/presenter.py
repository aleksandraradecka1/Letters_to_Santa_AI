"""Turn configuration and submission results into visitor-facing views."""

import base64
import logging
import re
from collections.abc import Sequence

from letters_to_santa_ai.config import AppConfig
from letters_to_santa_ai.schemas import GeoCoord, LetterImage, LetterState, ProductMatch
from letters_to_santa_ai.ui.views import (
    ChoiceView,
    ComposeView,
    DemoChoiceView,
    DemoPickerView,
    HighlightRole,
    LandingView,
    MapPointView,
    ProductRowView,
    ReadingPlan,
    ResultView,
    RouteView,
    SegmentView,
    ShoppingGroupView,
    ShoppingView,
    WishCardView,
)
from letters_to_santa_ai.workflow.assemble import SubmissionResult
from letters_to_santa_ai.workflow.route import RouteMode, RouteResult

LOGGER = logging.getLogger(__name__)


class UiPresenter:
    """Build every visitor-facing view from configuration and a submission result."""

    def __init__(self, config: AppConfig) -> None:
        """Store the configuration whose UI copy every view is built from."""
        self._config = config

    def landing(self) -> LandingView:
        """Build the landing hero with the three starting choices."""
        ui = self._config.ui
        choices = (
            ChoiceView("single", ui.choice_single_label, ui.choice_single_detail),
            ChoiceView("batch", ui.choice_batch_label, ui.choice_batch_detail),
            ChoiceView("demo", ui.choice_demo_label, ui.choice_demo_detail),
        )
        return LandingView(
            santa_mark=ui.santa_mark,
            title=ui.title,
            tagline=ui.tagline,
            subtitle=ui.hero_subtitle,
            choices=choices,
        )

    def compose(self, mode: str) -> ComposeView:
        """Build the letter-writing screen for single or batch mode."""
        ui = self._config.ui
        batch = mode == "batch"
        return ComposeView(
            mode="batch" if batch else "single",
            heading=ui.compose_batch_heading if batch else ui.compose_heading,
            hint=ui.compose_hint_batch if batch else ui.compose_hint_single,
            tab_write=ui.tab_write,
            tab_photo=ui.tab_photo,
            letter_placeholder=ui.letter_placeholder,
            from_label=ui.from_label,
            add_letter=ui.add_letter,
            send_button=ui.send_button,
            photo_prompt=ui.photo_prompt,
            photo_browse=ui.photo_browse,
        )

    def demo_picker(self) -> DemoPickerView:
        """Build the demo picker naming each theme for one child or a group of friends."""
        ui = self._config.ui
        choices = tuple(
            DemoChoiceView(
                id=choice.id,
                name=(
                    f"{choice.name}{ui.demo_friends_suffix}"
                    if choice.with_friends
                    else choice.name
                ),
            )
            for choice in ui.demo_choices
        )
        return DemoPickerView(heading=ui.demo_heading, hint=ui.demo_hint, choices=choices)

    def reading_plan(self, result: SubmissionResult) -> ReadingPlan:
        """Build the reading substeps, stopping early on the rejected paths."""
        ui = self._config.ui
        steps = ui.reading_steps
        letters = result.letters
        if not letters or all(self._unreadable(letter) for letter in letters):
            return ReadingPlan(
                heading=ui.reading_heading,
                steps=steps[:1],
                delay_seconds=ui.reading_step_delay_seconds,
            )
        if all(self._rejected(letter) for letter in letters):
            return ReadingPlan(
                heading=ui.reading_heading,
                steps=(steps[0], ui.reading_step_stopped),
                delay_seconds=ui.reading_step_delay_seconds,
            )
        return ReadingPlan(
            heading=ui.reading_heading,
            steps=steps,
            delay_seconds=ui.reading_step_delay_seconds,
        )

    def result_view(
        self, result: SubmissionResult, base_name: str | None = None
    ) -> ResultView:
        """Build every result section, revealing only the sections that carry news."""
        ui = self._config.ui
        notices = self._config.notices
        letters = result.letters
        not_letters = [letter for letter in letters if self._not_a_letter(letter)]
        emotional = [letter for letter in letters if self._emotional(letter)]
        wishes = [letter for letter in letters if self._is_wish(letter)]
        has_toys = any(letter.toys for letter in letters)
        catalogue_available = notices.catalogue_unavailable not in result.notices
        wish_cards = tuple(self._wish_card(letter) for letter in wishes)
        shopping = self._shopping(letters, catalogue_available) if has_toys else None
        route = (
            self._route(result.route, letters, self._named_base(result.base, base_name))
            if result.route is not None
            else None
        )
        no_address_notice = (
            notices.no_address if result.route is None and has_toys else None
        )
        banners = tuple(
            notice
            for notice in result.notices
            if notice not in (notices.no_address, notices.catalogue_unavailable)
        )
        return ResultView(
            banners=banners,
            letter_heading=ui.letter_heading,
            letter_hint=ui.letter_hint,
            wish_cards=wish_cards,
            stamp=ui.stamp if not_letters else None,
            stamp_reason=ui.stamp_reason if not_letters else None,
            try_again=ui.try_again if not_letters else None,
            magic_heading=ui.magic_heading if emotional else None,
            magic_copy=ui.magic_copy if emotional else None,
            magic_quote=notices.emotional_wish if emotional else None,
            shopping=shopping,
            route=route,
            no_address_notice=no_address_notice,
            finale_heading=ui.finale_heading if has_toys else None,
            finale_copy=ui.finale_copy if has_toys else None,
        )

    def highlight(
        self,
        text: str,
        name: str,
        address: str | None,
        toys: tuple[str, ...],
    ) -> tuple[SegmentView, ...]:
        """Split a letter into coloured segments for the name, address and wishes."""
        candidates = (
            (name, HighlightRole.NAME),
            (address, HighlightRole.ADDRESS),
            *((toy, HighlightRole.WISH) for toy in toys),
        )
        located = self._locate_spans(text, candidates)
        if not located:
            return (SegmentView(text, HighlightRole.PLAIN),)
        segments: list[SegmentView] = []
        cursor = 0
        for start, end, role in located:
            if start > cursor:
                segments.append(SegmentView(text[cursor:start], HighlightRole.PLAIN))
            segments.append(SegmentView(text[start:end], role))
            cursor = end
        if cursor < len(text):
            segments.append(SegmentView(text[cursor:], HighlightRole.PLAIN))
        return tuple(segments)

    def _locate_spans(
        self,
        text: str,
        candidates: tuple[tuple[str | None, HighlightRole], ...],
    ) -> tuple[tuple[int, int, HighlightRole], ...]:
        """Find the first non-overlapping span of every candidate value."""
        lowered = text.lower()
        taken: list[tuple[int, int]] = []
        located: list[tuple[int, int, HighlightRole]] = []
        unplaced: list[tuple[str, HighlightRole]] = []
        for value, role in candidates:
            if not value:
                continue
            span = self._exact_span(lowered, value)
            if span is None:
                unplaced.append((value, role))
                continue
            self._claim(span, role, taken, located)
        for value, role in unplaced:
            span = self._shared_span(text, value)
            if span is not None:
                self._claim(span, role, taken, located)
        located.sort(key=lambda span: span[0])
        return tuple(located)

    def _claim(
        self,
        span: tuple[int, int],
        role: HighlightRole,
        taken: list[tuple[int, int]],
        located: list[tuple[int, int, HighlightRole]],
    ) -> None:
        """Record a span for a role unless it overlaps one already taken."""
        start, end = span
        if any(
            start < taken_end and taken_start < end
            for taken_start, taken_end in taken
        ):
            return
        taken.append((start, end))
        located.append((start, end, role))

    def _exact_span(self, lowered_text: str, value: str) -> tuple[int, int] | None:
        """Find a candidate as a substring of the already-lowered letter."""
        start = lowered_text.find(value.lower())
        if start < 0:
            return None
        return start, start + len(value)

    def _shared_span(self, text: str, value: str) -> tuple[int, int] | None:
        """Find the letter's longest run of consecutive words shared with a candidate."""
        words = self._tokens(text)
        value_words = [word for word, _, _ in self._tokens(value)]
        best_length = 0
        best_start = 0
        for text_index in range(len(words)):
            for value_index in range(len(value_words)):
                length = 0
                while (
                    text_index + length < len(words)
                    and value_index + length < len(value_words)
                    and words[text_index + length][0]
                    == value_words[value_index + length]
                ):
                    length += 1
                if length > best_length:
                    best_length = length
                    best_start = text_index
        if best_length <= 1:
            return None
        return words[best_start][1], words[best_start + best_length - 1][2]

    def _tokens(self, text: str) -> list[tuple[str, int, int]]:
        """Split text into lowercase words with their character spans."""
        pattern = re.compile(r"\w+")
        return [
            (match.group().lower(), match.start(), match.end())
            for match in pattern.finditer(text)
        ]

    def _is_wish(self, letter: LetterState) -> bool:
        """Tell whether the letter is a genuine Santa letter carrying toys."""
        return (
            letter.is_letter_to_santa
            and letter.rejection_message is None
            and bool(letter.toys)
        )

    def _not_a_letter(self, letter: LetterState) -> bool:
        """Tell whether the letter is not addressed to Santa at all."""
        return letter.rejection_message is None and not letter.is_letter_to_santa

    def _rejected(self, letter: LetterState) -> bool:
        """Tell whether the letter was rejected as not-for-Santa or unreadable."""
        return self._not_a_letter(letter) or self._unreadable(letter)

    def _emotional(self, letter: LetterState) -> bool:
        """Tell whether the letter carries only emotional wishes."""
        return letter.rejection_message == self._config.notices.emotional_wish

    def _unreadable(self, letter: LetterState) -> bool:
        """Tell whether the letter could not be read or was rejected on input."""
        return letter.rejection_message is not None and not self._emotional(letter)

    def _wish_card(self, letter: LetterState) -> WishCardView:
        """Build one paper letter card with its colours, toys and cap notice."""
        ui = self._config.ui
        toys = tuple(toy.name for toy in letter.toys)
        maximum = self._config.safety.max_toys_per_letter
        cap_notice = (
            ui.toy_cap_notice.format(max_toys=maximum)
            if len(letter.toys) > maximum
            else None
        )
        return WishCardView(
            child_name=letter.child_name,
            address=letter.address,
            segments=self.highlight(
                letter.raw_input, letter.child_name, letter.address, toys
            ),
            toys=toys,
            toy_cap_notice=cap_notice,
            photo=self._letter_photo(letter),
        )

    def _letter_photo(self, letter: LetterState) -> str | None:
        """Show the uploaded photo when the letter carries no typed text."""
        if letter.image is None or letter.raw_input.strip():
            return None
        return self._photo_data_uri(letter.image)

    def _photo_data_uri(self, image: LetterImage) -> str:
        """Encode a letter photo as a data URI the card can display inline."""
        payload = base64.b64encode(image.data).decode("ascii")
        return self._config.ui.image_data_uri.format(
            media_type=image.media_type, payload=payload
        )

    def _shopping(self, letters: tuple[LetterState, ...], available: bool) -> ShoppingView:
        """Build the shopping list grouped by child from the catalogue or the shelf."""
        ui = self._config.ui
        wish_letters = [letter for letter in letters if letter.toys]
        groups = tuple(
            ShoppingGroupView(
                child_name=letter.child_name,
                rows=(
                    tuple(
                        self._product_row(product)
                        for product in letter.product_matches
                    )
                    if available
                    else ()
                ),
                shelf_names=(
                    () if available else tuple(toy.name for toy in letter.toys)
                ),
            )
            for letter in wish_letters
        )
        return ShoppingView(
            heading=ui.shopping_heading,
            hint=ui.shopping_hint,
            available=available,
            notice=None if available else self._config.notices.catalogue_unavailable,
            groups=groups,
            shelf_badge=ui.shelf_badge,
            shelf_explanation=ui.shelf_explanation,
            disclosure=ui.disclosure,
            view_label=ui.view_toy,
        )

    def _product_row(self, product: ProductMatch) -> ProductRowView:
        """Build one shopping row from a matched product."""
        ui = self._config.ui
        offer = product.offers[0] if product.offers else None
        return ProductRowView(
            title=product.title,
            buy_url=offer.url if offer is not None else None,
            domain=offer.domain if offer is not None else None,
            price=(
                self._format_price(offer.price.price, offer.price.currency)
                if offer is not None
                else None
            ),
            compare_at_price=(
                self._format_price(
                    offer.price.compare_at_price, offer.price.currency
                )
                if offer is not None and offer.price.compare_at_price is not None
                else None
            ),
            view_label=ui.view_toy,
            image=self._main_image(product),
        )

    def _main_image(self, product: ProductMatch) -> str | None:
        """Pick the flagged main product image, falling back to the first image."""
        images = product.images
        if not images:
            return None
        for image in images:
            if image.is_main_image:
                return image.url
        return images[0].url

    def _named_base(self, base: GeoCoord, base_name: str | None) -> MapPointView:
        """Label Santa's base with the searched name or the configured default."""
        return MapPointView(
            base.latitude,
            base.longitude,
            base_name or self._config.routing.default_base.name,
        )

    def _route(
        self,
        route: RouteResult,
        letters: tuple[LetterState, ...],
        base_point: MapPointView,
    ) -> RouteView:
        """Build the route section with its map paths, points, mode and stop list."""
        ui = self._config.ui
        is_car = route.mode is RouteMode.XMAS_CAR
        addresses = self._address_lookup(letters)
        located = [
            (stop, address)
            for stop in route.stops
            if (address := addresses.get(self._coord_key(stop))) is not None
        ]
        numbered = len(located) > 1
        stop_points = tuple(
            MapPointView(
                stop.latitude,
                stop.longitude,
                address,
                index + 1 if numbered else None,
            )
            for index, (stop, address) in enumerate(located)
        )
        return RouteView(
            heading=ui.route_heading,
            mode_label=ui.route_mode_car if is_car else ui.route_mode_sleigh,
            note=ui.route_note_car if is_car else ui.route_note_sleigh,
            base_label=f"{ui.route_base_prefix}{base_point.label}",
            stops=tuple(address for _stop, address in located),
            fallback_notice=route.fallback_notice,
            is_car=is_car,
            base_point=base_point,
            stop_points=stop_points,
            paths=self._route_paths(route.geometry),
            tiles_url=self._config.services.map.tiles_url,
            attribution=self._config.services.map.attribution,
            map_unavailable=ui.map_unavailable,
        )

    def _route_paths(
        self, geometry: dict[str, object]
    ) -> tuple[tuple[tuple[float, float], ...], ...]:
        """Turn route geometry into map polylines of latitude and longitude pairs."""
        kind = geometry.get("type")
        coordinates = geometry.get("coordinates")
        if not isinstance(coordinates, Sequence):
            return ()
        if kind == "LineString":
            return (self._polyline(coordinates),)
        if kind == "MultiLineString":
            return tuple(
                self._polyline(segment)
                for segment in coordinates
                if isinstance(segment, Sequence)
            )
        return ()

    def _polyline(self, coordinates: Sequence[object]) -> tuple[tuple[float, float], ...]:
        """Turn one list of longitude/latitude pairs into latitude/longitude pairs."""
        points: list[tuple[float, float]] = []
        for point in coordinates:
            if not isinstance(point, Sequence) or len(point) < 2:
                continue
            longitude, latitude = point[0], point[1]
            if isinstance(longitude, (int, float)) and isinstance(latitude, (int, float)):
                points.append((float(latitude), float(longitude)))
        return tuple(points)

    def _address_lookup(
        self, letters: tuple[LetterState, ...]
    ) -> dict[tuple[float, float], str]:
        """Map rounded coordinates back to the addresses of the letters."""
        lookup: dict[tuple[float, float], str] = {}
        for letter in letters:
            key = self._coord_key(letter.geocoded_address)
            if key is not None and letter.address is not None:
                lookup.setdefault(key, letter.address)
        return lookup

    def _format_price(self, amount: float, currency: str) -> str:
        """Format a price as its currency code and amount."""
        return f"{currency} {amount:.2f}"

    def _coord_key(self, coord: GeoCoord | None) -> tuple[float, float] | None:
        """Round a coordinate so stops can be matched back to their letters."""
        if coord is None:
            return None
        return (round(coord.latitude, 6), round(coord.longitude, 6))
