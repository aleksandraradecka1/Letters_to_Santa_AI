"""Tests for the pure UI presenter that turns results into visitor-facing views."""

from letters_to_santa_ai.config import ConfigLoader
from letters_to_santa_ai.schemas import (
    GeoCoord,
    LetterImage,
    LetterState,
    Offer,
    Price,
    ProductImage,
    ProductMatch,
    ToyExtraction,
)
from letters_to_santa_ai.ui.presenter import UiPresenter
from letters_to_santa_ai.ui.views import HighlightRole
from letters_to_santa_ai.workflow.assemble import SubmissionResult
from letters_to_santa_ai.workflow.route import RouteMode, RouteResult

BASE = GeoCoord(latitude=66.5039, longitude=25.7294)
STOP_A = GeoCoord(latitude=66.497551, longitude=25.7247793)
STOP_B = GeoCoord(latitude=66.5029176, longitude=25.7292955)

TITLE = "Letters to Santa AI"
TAGLINE = "Share your wishes with Santa!"
CHOICE_LABELS = ("Single letter", "Batch of letters", "Demo")
DEMO_NAMES = (
    "Space enthusiast with friends",
    "Train lover next door with friends",
    "Bear hug seeker",
    "Wish from the heart",
    "Star gazer",
)
STAMP = "Don't mess with the Santa"
MAGIC = "Good luck! Santa Claus will know where you are, no worries, he will use his magic."
NO_ADDRESS = "Santa Claus will know where you are, no worries, he will use his magic."
NOTICES = ConfigLoader().load().notices


def _presenter() -> UiPresenter:
    """Build a presenter over the repository configuration."""
    return UiPresenter(ConfigLoader().load())


def _letter(
    text: str = "Dear Santa, I would love a wooden train.",
    *,
    name: str = "Aino",
    toys: tuple[str, ...] = (),
    address: str | None = None,
    geocoded: GeoCoord | None = None,
    rejection: str | None = None,
    to_santa: bool = True,
) -> LetterState:
    """Build one letter state with the given outcome."""
    return LetterState(
        raw_input=text,
        is_letter_to_santa=to_santa,
        child_name=name,
        toys=[ToyExtraction(name=toy) for toy in toys],
        address=address,
        rejection_message=rejection,
        geocoded_address=geocoded,
    )


def _photo() -> LetterImage:
    """Build one small uploaded letter photo."""
    return LetterImage(
        data=b"\xff\xd8\xff\xe0photo",
        media_type="image/jpeg",
        format="JPEG",
        width=40,
        height=20,
    )


def _product(title: str = "Wooden train", price: float = 92.48) -> ProductMatch:
    """Build one matched product with a single offer."""
    return ProductMatch(
        id="p1",
        title=title,
        images=[ProductImage(url="https://img.example/train.png")],
        offers=[
            Offer(
                url="https://buy.trychannel3.com/train",
                domain="shop.example",
                price=Price(price=price, currency="USD"),
                availability="InStock",
            )
        ],
    )


def _result(
    letters: tuple[LetterState, ...],
    *,
    route: RouteResult | None = None,
    notices: tuple[str, ...] = (),
) -> SubmissionResult:
    """Build a submission result with the given letters, route and notices."""
    return SubmissionResult(letters=letters, base=BASE, route=route, notices=notices)


def test_landing_offers_the_three_choices():
    """Landing shows the big Santa hero with the title, tagline and three choices."""
    view = _presenter().landing()

    assert view.title == TITLE
    assert view.tagline == TAGLINE
    assert view.santa_mark
    assert tuple(choice.label for choice in view.choices) == CHOICE_LABELS
    assert tuple(choice.key for choice in view.choices) == ("single", "batch", "demo")


def test_compose_single_offers_write_and_photo_tabs():
    """Single compose shows the write/photo tabs for one letter."""
    view = _presenter().compose("single")

    assert view.mode == "single"
    assert view.tab_write
    assert view.tab_photo


def test_compose_batch_offers_one_field_per_child():
    """Batch compose shows the add-letter control and the batch hint."""
    view = _presenter().compose("batch")

    assert view.mode == "batch"
    assert view.add_letter == "＋ Add another letter"
    assert view.from_label == "From (optional)"
    assert view.hint == "One field per child — each letter can end at a different address."


def test_demo_picker_names_the_five_themes_in_order():
    """Demo picker lists the five theme names in spec order mapped to the demo ids."""
    view = _presenter().demo_picker()

    assert view.heading
    assert tuple(choice.name for choice in view.choices) == DEMO_NAMES
    assert tuple(choice.id for choice in view.choices) == (
        "sleigh-batch",
        "car-batch",
        "no-address",
        "heart",
        "car-single",
    )


def test_reading_plan_walks_all_five_steps_for_a_wish_letter():
    """A readable wish letter walks the five substeps and does not stop."""
    result = _result((_letter(toys=("wooden train",)),))

    plan = _presenter().reading_plan(result)

    assert plan.heading == "Santa is reading…"
    assert len(plan.steps) == 5
    assert plan.delay_seconds == 0.65


def test_reading_plan_stops_at_the_santa_check_for_a_non_letter():
    """A message that is not a letter to Santa stops at the Santa check step."""
    result = _result((_letter(to_santa=False),))

    plan = _presenter().reading_plan(result)

    assert len(plan.steps) == 2
    assert plan.steps[1] == "Hmm — is this really for Santa? 🤔"


def test_reading_plan_stops_early_when_a_letter_cannot_be_read():
    """An unreadable letter stops right after the envelope is opened."""
    result = _result((_letter(rejection="Santa's elves couldn't read this letter right now."),))

    plan = _presenter().reading_plan(result)

    assert len(plan.steps) == 1


def test_reading_plan_keeps_reading_when_only_one_batch_letter_is_off_topic():
    """A batch with one off-topic letter still walks the full reading steps."""
    result = _result((_letter(to_santa=False), _letter(toys=("wooden train",))))

    plan = _presenter().reading_plan(result)

    assert len(plan.steps) == 5


def test_result_view_marks_a_non_letter_with_the_stamp():
    """A message that is not for Santa shows the stamp and nothing else."""
    view = _presenter().result_view(_result((_letter(to_santa=False),)))

    assert view.stamp == STAMP
    assert view.stamp_reason
    assert view.try_again
    assert view.wish_cards == ()
    assert view.shopping is None
    assert view.route is None
    assert view.finale_heading is None


def test_result_view_shows_the_magic_card_for_emotional_wishes():
    """A heart-only letter shows the warm magic card with its exact text."""
    view = _presenter().result_view(
        _result((_letter(toys=(), rejection=NOTICES.emotional_wish),))
    )

    assert view.magic_heading == "Santa will work on it"
    assert view.magic_quote == MAGIC
    assert view.stamp is None
    assert view.finale_heading is None


def test_result_view_lists_wishes_shopping_and_route():
    """A deliverable letter shows the wish card, the shopping list and the route."""
    presenter = _presenter()
    first = _letter(
        "Dear Santa, Aino would love a wooden train.",
        name="Aino",
        toys=("wooden train",),
        address="Rovakatu 1",
        geocoded=STOP_A,
    )
    first = first.model_copy(update={"product_matches": [_product("Wooden train")]})
    second = _letter(
        "Dear Santa, Eetu would love some train tracks.",
        name="Eetu",
        toys=("train tracks",),
        address="Koskikatu 20",
        geocoded=STOP_B,
    )
    second = second.model_copy(update={"product_matches": [_product("Train tracks")]})
    route = RouteResult(
        mode=RouteMode.XMAS_CAR,
        stops=(STOP_B, STOP_A),
        geometry={"type": "LineString", "coordinates": []},
        fallback_notice=None,
    )

    view = presenter.result_view(_result((first, second), route=route))

    assert tuple(card.child_name for card in view.wish_cards) == ("Aino", "Eetu")
    assert view.shopping is not None
    assert view.shopping.available is True
    assert view.shopping.grouped is True
    assert tuple(group.child_name for group in view.shopping.groups) == ("Aino", "Eetu")
    assert tuple(
        row.title for group in view.shopping.groups for row in group.rows
    ) == ("Wooden train", "Train tracks")
    assert all(
        row.image == "https://img.example/train.png"
        for group in view.shopping.groups
        for row in group.rows
    )
    assert view.route is not None
    assert view.route.mode_label == "Xmas Car"
    assert view.route.note == "Close to home, so Santa is driving this year."
    assert view.route.base_label == "Base of Operations: Rovaniemi, Finland"
    assert view.route.stops == ("Koskikatu 20", "Rovakatu 1")
    assert view.finale_heading == "The elves have started work already!"


def test_result_view_keeps_the_shopping_list_without_an_address():
    """A letter without an address still shows its shopping list and no route."""
    view = _presenter().result_view(
        _result((_letter(toys=("teddy bear",)),), notices=(NO_ADDRESS,))
    )

    assert view.shopping is not None
    assert view.route is None
    assert view.no_address_notice == NO_ADDRESS


def test_result_view_uses_the_workshop_shelf_when_the_catalogue_is_down():
    """A down catalogue lists toys by name from the workshop shelf."""
    view = _presenter().result_view(
        _result((_letter(toys=("wooden train", "train tracks"),),), notices=(NOTICES.catalogue_unavailable,))
    )

    assert view.shopping is not None
    assert view.shopping.available is False
    assert view.shopping.grouped is False
    assert len(view.shopping.groups) == 1
    assert view.shopping.groups[0].rows == ()
    assert view.shopping.groups[0].shelf_names == ("wooden train", "train tracks")
    assert view.shopping.notice == NOTICES.catalogue_unavailable
    assert view.shopping.shelf_badge == "🏭 FROM THE WORKSHOP SHELF"


def test_route_view_carries_the_street_polyline_and_points_for_a_car_route():
    """A car route carries its street polyline, base and stop points for the map."""
    presenter = _presenter()
    config = ConfigLoader().load()
    letter = _letter(
        "Dear Santa, Aino would love a wooden train.",
        name="Aino",
        toys=("wooden train",),
        address="Rovakatu 1",
        geocoded=STOP_A,
    )
    route = RouteResult(
        mode=RouteMode.XMAS_CAR,
        stops=(STOP_A,),
        geometry={
            "type": "LineString",
            "coordinates": [[25.7294, 66.5039], [25.7247793, 66.497551]],
        },
        fallback_notice=None,
    )

    view = presenter.result_view(_result((letter,), route=route))

    assert view.route is not None
    assert view.route.is_car is True
    assert view.route.paths == (((66.5039, 25.7294), (66.497551, 25.7247793)),)
    assert view.route.base_point is not None
    assert (view.route.base_point.latitude, view.route.base_point.longitude) == (
        66.5039,
        25.7294,
    )
    assert view.route.base_point.label == "Rovaniemi, Finland"
    assert tuple(point.label for point in view.route.stop_points) == ("Rovakatu 1",)
    assert tuple(point.order for point in view.route.stop_points) == (None,)
    assert view.route.tiles_url == config.services.map.tiles_url
    assert view.route.attribution == config.services.map.attribution
    assert view.route.map_unavailable == config.ui.map_unavailable


def test_route_view_carries_one_polyline_per_sleigh_arc():
    """A sleigh route carries one polyline for each densified arc segment."""
    presenter = _presenter()
    route = RouteResult(
        mode=RouteMode.SLEIGH_MODE,
        stops=(STOP_A, STOP_B),
        geometry={
            "type": "MultiLineString",
            "coordinates": [
                [[25.7294, 66.5039], [25.72, 66.49]],
                [[25.72, 66.49], [25.70, 66.47]],
            ],
        },
        fallback_notice=None,
    )

    view = presenter.result_view(_result((), route=route))

    assert view.route is not None
    assert view.route.is_car is False
    assert view.route.paths == (
        ((66.5039, 25.7294), (66.49, 25.72)),
        ((66.49, 25.72), (66.47, 25.70)),
    )


def test_route_view_numbers_each_stop_when_a_batch_has_several():
    """A multi-stop batch numbers each stop point in visiting order."""
    presenter = _presenter()
    first = _letter(
        "Dear Santa, Aino would love a wooden train.",
        name="Aino",
        toys=("wooden train",),
        address="Rovakatu 1",
        geocoded=STOP_A,
    )
    second = _letter(
        "Dear Santa, Eetu would love some train tracks.",
        name="Eetu",
        toys=("train tracks",),
        address="Koskikatu 20",
        geocoded=STOP_B,
    )
    route = RouteResult(
        mode=RouteMode.SLEIGH_MODE,
        stops=(STOP_B, STOP_A),
        geometry={"type": "MultiLineString", "coordinates": []},
        fallback_notice=None,
    )

    view = presenter.result_view(_result((first, second), route=route))

    assert view.route is not None
    assert tuple(point.order for point in view.route.stop_points) == (1, 2)


def test_route_view_uses_a_searched_base_name_when_given():
    """A searched base shows its own name in the caption and the base point."""
    presenter = _presenter()
    route = RouteResult(
        mode=RouteMode.XMAS_CAR,
        stops=(),
        geometry={"type": "LineString", "coordinates": []},
        fallback_notice=None,
    )

    view = presenter.result_view(
        _result((), route=route), base_name="Rovaniemi, Finland"
    )

    assert view.route is not None
    assert view.route.base_label == "Base of Operations: Rovaniemi, Finland"
    assert view.route.base_point is not None
    assert view.route.base_point.label == "Rovaniemi, Finland"


def test_highlight_segments_rebuild_the_letter_text():
    """Highlighting returns segments whose text joins back to the letter."""
    text = "Dear Santa, Aino at Rovakatu 1 would love a wooden train."
    presenter = _presenter()

    segments = presenter.highlight(text, "Aino", "Rovakatu 1", ("wooden train",))

    assert "".join(segment.text for segment in segments) == text
    roles = {segment.role for segment in segments}
    assert HighlightRole.NAME in roles
    assert HighlightRole.ADDRESS in roles
    assert HighlightRole.WISH in roles


def test_highlight_keeps_a_rewritten_address_highlighted() -> None:
    """Highlight the letter's own words when the model rewrote the address."""
    text = (
        "Dear Santa, my name is Joonas. I would love a red fire truck. "
        "I live at Sarmacka street number 5 appartment 10 in Warsaw (Poland)."
    )
    presenter = _presenter()

    segments = presenter.highlight(
        text,
        "Joonas",
        "Sarmacka street number 5 appartment 10, Warsaw, Poland",
        ("a red fire truck",),
    )

    assert "".join(segment.text for segment in segments) == text
    highlighted = "".join(
        segment.text
        for segment in segments
        if segment.role is HighlightRole.ADDRESS
    )
    assert highlighted == "Sarmacka street number 5 appartment 10"


def test_highlight_keeps_a_rewritten_wish_highlighted() -> None:
    """Highlight the letter's own words when the model rewrote a wish."""
    text = "Dear Santa, I would really love the big lego spaceship please."
    presenter = _presenter()

    segments = presenter.highlight(text, "Santa's Fun", None, ("a big LEGO spaceship",))

    assert "".join(segment.text for segment in segments) == text
    highlighted = "".join(
        segment.text
        for segment in segments
        if segment.role is HighlightRole.WISH
    )
    assert highlighted == "big lego spaceship"


def test_highlight_keeps_an_exact_match_when_another_value_is_absent() -> None:
    """Highlight a value that matches exactly even when an earlier value falls back."""
    text = "Dear Santa, I would really like a puppy please."
    presenter = _presenter()

    segments = presenter.highlight(text, "", None, ("a bicycle", "a puppy"))

    assert "".join(segment.text for segment in segments) == text
    highlighted = "".join(
        segment.text
        for segment in segments
        if segment.role is HighlightRole.WISH
    )
    assert highlighted == "a puppy"


def test_highlight_leaves_a_lone_shared_word_unhighlighted() -> None:
    """Leave a value unhighlighted when only one shared word can be found."""
    text = "Dear Santa, I would really like a puppy please."
    presenter = _presenter()

    segments = presenter.highlight(text, "", None, ("a bicycle",))

    assert "".join(segment.text for segment in segments) == text
    assert all(segment.role is HighlightRole.PLAIN for segment in segments)


def test_wish_card_shows_the_photo_when_a_letter_has_no_text():
    """A letter sent as a photo alone carries its uploaded photo, not empty text."""
    letter = _letter("", toys=("wooden train",)).model_copy(
        update={"image": _photo()}
    )

    view = _presenter().result_view(_result((letter,)))

    card = view.wish_cards[0]
    assert card.photo is not None
    assert card.photo.startswith("data:image/jpeg;base64,")
    assert "".join(segment.text for segment in card.segments) == ""


def test_wish_card_keeps_the_text_when_the_letter_was_typed():
    """A typed letter draws its own words and never its uploaded photo."""
    letter = _letter(
        "Dear Santa, I would love a wooden train.", toys=("wooden train",)
    ).model_copy(update={"image": _photo()})

    view = _presenter().result_view(_result((letter,)))

    card = view.wish_cards[0]
    assert card.photo is None
    assert "".join(segment.text for segment in card.segments) == (
        "Dear Santa, I would love a wooden train."
    )
