"""Frozen view models the Streamlit layer renders for each flow stage."""

import logging
from dataclasses import dataclass
from enum import Enum

LOGGER = logging.getLogger(__name__)


class HighlightRole(str, Enum):
    """Role of a text segment inside a highlighted letter."""

    PLAIN = "plain"
    NAME = "name"
    ADDRESS = "address"
    WISH = "wish"


@dataclass(frozen=True)
class SegmentView:
    """One piece of a letter carrying the colour role it is drawn with."""

    text: str
    role: HighlightRole


@dataclass(frozen=True)
class ChoiceView:
    """One landing choice with its key, label and one-line detail."""

    key: str
    label: str
    detail: str


@dataclass(frozen=True)
class LandingView:
    """The hero landing screen with the title, tagline and the three choices."""

    santa_mark: str
    title: str
    tagline: str
    subtitle: str
    choices: tuple[ChoiceView, ...]


@dataclass(frozen=True)
class ComposeView:
    """The letter-writing screen for single or batch mode."""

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
    privacy_notice: str
    commission_note: str


@dataclass(frozen=True)
class DemoChoiceView:
    """One demo envelope the visitor can open."""

    id: str
    name: str


@dataclass(frozen=True)
class DemoPickerView:
    """The demo picker listing the theme names of the available letters."""

    heading: str
    hint: str
    choices: tuple[DemoChoiceView, ...]


@dataclass(frozen=True)
class ReadingPlan:
    """The substeps shown while Santa reads a submission."""

    heading: str
    steps: tuple[str, ...]
    delay_seconds: float
    stopped: bool


@dataclass(frozen=True)
class WishCardView:
    """One letter drawn as a paper card with its highlights and toys."""

    child_name: str
    address: str | None
    segments: tuple[SegmentView, ...]
    toys: tuple[str, ...]
    toy_cap_notice: str | None


@dataclass(frozen=True)
class ProductRowView:
    """One matched product drawn as a row on the shopping list."""

    title: str
    buy_url: str | None
    domain: str | None
    price: str | None
    compare_at_price: str | None
    image_url: str | None
    view_label: str


@dataclass(frozen=True)
class ShoppingView:
    """The shopping list, either from the catalogue or the workshop shelf."""

    heading: str
    hint: str
    available: bool
    rows: tuple[ProductRowView, ...]
    shelf_names: tuple[str, ...]
    shelf_badge: str
    shelf_explanation: str
    disclosure: str
    view_label: str


@dataclass(frozen=True)
class RouteView:
    """Santa's route as an ordered list of stops with its mode and note."""

    heading: str
    mode: str
    mode_label: str
    note: str
    base_label: str
    stops: tuple[str, ...]
    fallback_notice: str | None


@dataclass(frozen=True)
class ResultView:
    """Every section of a submission result, revealed only when it has news."""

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
