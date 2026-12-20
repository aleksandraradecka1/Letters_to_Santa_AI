"""Define frozen view models the Streamlit layer renders for each flow stage."""

import logging
from dataclasses import dataclass
from enum import Enum

LOGGER = logging.getLogger(__name__)


class HighlightRole(str, Enum):
    """Label the role a text segment plays inside a highlighted letter."""

    PLAIN = "plain"
    NAME = "name"
    ADDRESS = "address"
    WISH = "wish"


@dataclass(frozen=True)
class SegmentView:
    """Represent one piece of a letter with the colour role it is drawn in."""

    text: str
    role: HighlightRole


@dataclass(frozen=True)
class ChoiceView:
    """Represent one landing choice with its key, label and one-line detail."""

    key: str
    label: str
    detail: str


@dataclass(frozen=True)
class LandingView:
    """Represent the hero landing screen with title, tagline and choices."""

    santa_mark: str
    title: str
    tagline: str
    subtitle: str
    choices: tuple[ChoiceView, ...]


@dataclass(frozen=True)
class ComposeView:
    """Represent the letter-writing screen for single or batch mode."""

    mode: str
    heading: str
    hint: str
    tab_write: str
    tab_photo: str
    letter_placeholder: str
    from_label: str
    add_letter: str
    send_button: str
    photo_prompt: str
    photo_browse: str


@dataclass(frozen=True)
class DemoChoiceView:
    """Represent one demo envelope the visitor can open."""

    id: str
    name: str


@dataclass(frozen=True)
class DemoPickerView:
    """Represent the demo picker listing the theme names of the letters."""

    heading: str
    hint: str
    choices: tuple[DemoChoiceView, ...]


@dataclass(frozen=True)
class ReadingPlan:
    """Represent the substeps shown while Santa reads a submission."""

    heading: str
    steps: tuple[str, ...]
    delay_seconds: float


@dataclass(frozen=True)
class WishCardView:
    """Represent one letter drawn as a paper card with highlights, toys and photo."""

    child_name: str
    address: str | None
    segments: tuple[SegmentView, ...]
    toys: tuple[str, ...]
    toy_cap_notice: str | None
    photo: str | None = None


@dataclass(frozen=True)
class ProductRowView:
    """Represent one matched product drawn as a row on the shopping list."""

    title: str
    buy_url: str | None
    domain: str | None
    price: str | None
    compare_at_price: str | None
    view_label: str
    image: str | None


@dataclass(frozen=True)
class ShoppingGroupView:
    """Represent one child's slice of the shopping list."""

    child_name: str
    rows: tuple[ProductRowView, ...]
    shelf_names: tuple[str, ...]


@dataclass(frozen=True)
class ShoppingView:
    """Represent the shopping list from the catalogue or the workshop shelf."""

    heading: str
    hint: str
    available: bool
    notice: str | None
    groups: tuple[ShoppingGroupView, ...]
    shelf_badge: str
    shelf_explanation: str
    disclosure: str
    view_label: str

    @property
    def grouped(self) -> bool:
        """Report whether the shopping list is split into more than one child group."""
        return len(self.groups) > 1


@dataclass(frozen=True)
class MapPointView:
    """Represent one labelled point drawn on Santa's route map."""

    latitude: float
    longitude: float
    label: str
    order: int | None = None


@dataclass(frozen=True)
class RouteView:
    """Represent Santa's route as a map, an ordered stop list, mode and note."""

    heading: str
    mode_label: str
    note: str
    base_label: str
    stops: tuple[str, ...]
    fallback_notice: str | None
    is_car: bool
    base_point: MapPointView
    stop_points: tuple[MapPointView, ...]
    paths: tuple[tuple[tuple[float, float], ...], ...]
    tiles_url: str
    attribution: str
    map_unavailable: str


@dataclass(frozen=True)
class ResultView:
    """Represent every result section, revealed only when it carries news."""

    banners: tuple[str, ...]
    letter_heading: str
    letter_hint: str
    wish_cards: tuple[WishCardView, ...]
    stamp: str | None
    stamp_reason: str | None
    try_again: str | None
    magic_heading: str | None
    magic_copy: str | None
    magic_quote: str | None
    shopping: ShoppingView | None
    route: RouteView | None
    no_address_notice: str | None
    finale_heading: str | None
    finale_copy: str | None
