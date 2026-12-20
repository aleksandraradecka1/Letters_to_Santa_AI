"""Smoke-test the Streamlit flow through the real widget layer."""

from streamlit.testing.v1 import AppTest

from letters_to_santa_ai.schemas import GeoCoord

PRIVACY_NOTICE = (
    "Please don't include real names, addresses, school details, phone numbers, "
    "or other personal information. Santa's demo works fine with pretend "
    "details — and anything you type or upload may be sent to external AI and "
    "product-search services to work its magic."
)
COMMISSION_NOTE = (
    "Channel 3 enables a commission from the items bought using the provided links."
)
THEME_NAMES = {
    "Space enthusiast with friends",
    "Train lover next door with friends",
    "Bear hug seeker",
    "Wish from the heart",
    "Star gazer",
}


def _run_app() -> None:
    """Render the real application with an instant reading pause."""
    from letters_to_santa_ai.bootstrap import ApplicationBootstrapper
    from letters_to_santa_ai.ui.presenter import UiPresenter
    from letters_to_santa_ai.ui.runtime import ServiceFactory
    from letters_to_santa_ai.ui.streamlit_app import SantaApp

    def _instant(seconds: float) -> None:
        """Return immediately instead of pausing."""
        return None

    context = ApplicationBootstrapper().bootstrap()
    services = ServiceFactory(context).build()
    SantaApp(services, UiPresenter(context.config), sleeper=_instant).run()


def _run_fake_app() -> None:
    """Render the application against a faked service layer."""
    from collections.abc import Sequence

    from letters_to_santa_ai.config import ConfigLoader
    from letters_to_santa_ai.schemas import (
        GeoCoord,
        LetterDraft,
        LetterImage,
        LetterState,
        Offer,
        Price,
        ProductImage,
        ProductMatch,
        ToyExtraction,
    )
    from letters_to_santa_ai.services.demo_catalog import DemoCatalog
    from letters_to_santa_ai.ui.presenter import UiPresenter
    from letters_to_santa_ai.ui.streamlit_app import SantaApp
    from letters_to_santa_ai.workflow.assemble import SubmissionResult
    from letters_to_santa_ai.workflow.base_of_operations import BaseResolution
    from letters_to_santa_ai.workflow.route import RouteMode, RouteResult

    def _instant(seconds: float) -> None:
        """Return immediately instead of pausing."""
        return None

    config = ConfigLoader().load()
    stop = GeoCoord(latitude=66.497551, longitude=25.7247793)
    product = ProductMatch(
        id="p-1",
        title="Wooden train",
        images=[ProductImage(url="https://img.example/train.png")],
        offers=[
            Offer(
                url="https://buy.trychannel3.com/train",
                domain="shop.example",
                price=Price(price=92.48, currency="USD"),
                availability="InStock",
            )
        ],
    )
    letter = LetterState(
        raw_input=(
            "Dear Santa, my name is Aino. I live at Koskikatu 20. "
            "I would love a wooden train."
        ),
        is_letter_to_santa=True,
        child_name="Aino",
        toys=[ToyExtraction(name="Wooden train")],
        address="Koskikatu 20",
        product_matches=[product],
        geocoded_address=stop,
    )
    route = RouteResult(
        mode=RouteMode.XMAS_CAR,
        stops=(stop,),
        geometry={
            "type": "LineString",
            "coordinates": [[25.7247793, 66.497551]],
        },
        fallback_notice=None,
    )
    result = SubmissionResult(
        letters=(letter,),
        base=GeoCoord(latitude=66.5039, longitude=25.7294),
        route=route,
        notices=(),
    )
    photo_letter = LetterState(
        raw_input="",
        image=LetterImage(
            data=b"\xff\xd8\xff\xe0photo",
            media_type="image/jpeg",
            format="JPEG",
            width=40,
            height=20,
        ),
        is_letter_to_santa=True,
        child_name="Aino",
        toys=[ToyExtraction(name="Wooden train")],
        address="Koskikatu 20",
        product_matches=[product],
        geocoded_address=stop,
    )
    photo_result = SubmissionResult(
        letters=(photo_letter,),
        base=GeoCoord(latitude=66.5039, longitude=25.7294),
        route=route,
        notices=(),
    )

    class FakeService:
        """Return one scripted submission result."""

        def process(
            self, drafts: Sequence[LetterDraft], base: GeoCoord, *, live: bool = True
        ) -> SubmissionResult:
            """Return the photo result for a letter sent without any typed text."""
            if drafts and not drafts[0].text.strip():
                return photo_result
            return result

    class FakeBaseResolver:
        """Keep Santa's default base for any search."""

        def resolve(
            self, query: str, previous: GeoCoord | None = None
        ) -> BaseResolution:
            """Return the default base without any notice."""
            default = config.routing.default_base
            return BaseResolution(
                base=GeoCoord(latitude=default.latitude, longitude=default.longitude),
                notice=None,
            )

    class FakeServices:
        """Bundle the faked application services."""

        def __init__(self) -> None:
            """Wire the fake service, demos, resolver and config together."""
            self.config = config
            self.service = FakeService()
            self.demos = DemoCatalog(
                config.paths.demos_dir, config.demos, config.notices
            )
            self.base_resolver = FakeBaseResolver()

    SantaApp(FakeServices(), UiPresenter(config), sleeper=_instant).run()


def _run_fake_base_app() -> None:
    """Render the app with a base resolver that cannot find a searched base."""
    from collections.abc import Sequence

    from letters_to_santa_ai.config import ConfigLoader
    from letters_to_santa_ai.schemas import GeoCoord, LetterDraft
    from letters_to_santa_ai.services.demo_catalog import DemoArtifacts
    from letters_to_santa_ai.ui.presenter import UiPresenter
    from letters_to_santa_ai.ui.streamlit_app import SantaApp
    from letters_to_santa_ai.workflow.assemble import SubmissionResult
    from letters_to_santa_ai.workflow.base_of_operations import BaseResolution

    config = ConfigLoader().load()

    class FakeBaseResolver:
        """Always report that the searched base cannot be found."""

        def resolve(
            self, query: str, previous: GeoCoord | None = None
        ) -> BaseResolution:
            """Keep the default base and return the not-found notice."""
            default = config.routing.default_base
            return BaseResolution(
                base=GeoCoord(latitude=default.latitude, longitude=default.longitude),
                notice=config.notices.base_not_found,
            )

    class FakeService:
        """Refuse to run a live letter inside this test."""

        def process(
            self, drafts: Sequence[LetterDraft], base: GeoCoord, *, live: bool = True
        ) -> SubmissionResult:
            """Fail loudly if a letter is submitted."""
            raise AssertionError("the base search must not submit a letter")

    class FakeDemos:
        """Stand in for the demo catalogue."""

        def load(self, demo_id: str) -> DemoArtifacts:
            """Raise for an unknown demo id."""
            raise KeyError(demo_id)

    class FakeServices:
        """Bundle the faked application services."""

        def __init__(self) -> None:
            """Wire the fake service, demos, resolver and config together."""
            self.config = config
            self.service = FakeService()
            self.demos = FakeDemos()
            self.base_resolver = FakeBaseResolver()

    SantaApp(FakeServices(), UiPresenter(config)).run()


def _markdown(at: AppTest) -> str:
    """Join the visible text of every markdown element."""
    return " ".join(str(element.value) for element in at.markdown)


def _text(at: AppTest) -> str:
    """Join the visible text of the markdown, caption and info elements."""
    parts = [str(element.value) for element in at.markdown]
    for name in ("caption", "info"):
        parts.extend(str(element.value) for element in getattr(at, name, []))
    return " ".join(parts)


def test_landing_offers_exactly_three_choices() -> None:
    """Show only the three landing choices before anything else."""
    at = AppTest.from_function(_run_app).run(timeout=30)
    assert not at.exception
    assert at.session_state["stage"] == "landing"
    labels = {button.label for button in at.button}
    assert len(labels) == 3
    for title in ("Single letter", "Batch of letters", "Demo"):
        assert any(label.startswith(title) for label in labels)


def test_privacy_and_commission_notes_sit_in_the_footer() -> None:
    """Show the privacy notice and commission note in the footer on every page."""
    at = AppTest.from_function(_run_app).run(timeout=30)
    landing = _markdown(at)
    assert PRIVACY_NOTICE in landing
    assert COMMISSION_NOTE in landing
    at.button(key="choice-single").click()
    at.run()
    assert at.session_state["stage"] == "compose"
    markdown = _markdown(at)
    assert PRIVACY_NOTICE in markdown
    assert COMMISSION_NOTE in markdown


def test_batch_add_letter_adds_one_field_per_child() -> None:
    """Give every child a field and add one more on request."""
    at = AppTest.from_function(_run_app).run(timeout=30)
    at.button(key="choice-batch").click()
    at.run()
    assert len(at.text_area) == 1
    at.button(key="add-letter").click()
    at.run()
    assert len(at.text_area) == 2


def test_demo_picker_names_every_theme() -> None:
    """Offer exactly the five named demo themes and a start-over control."""
    at = AppTest.from_function(_run_app).run(timeout=30)
    at.button(key="choice-demo").click()
    at.run()
    labels = {button.label for button in at.button}
    assert THEME_NAMES.issubset(labels)
    assert "↺ Start over" in labels


def test_demo_flow_reveals_every_section_and_ends_with_the_finale() -> None:
    """Run a demo letter and reveal the letter, shopping list, route and finale."""
    at = AppTest.from_function(_run_app).run(timeout=30)
    at.button(key="choice-demo").click()
    at.run()
    at.button(key="demo-car-batch").click()
    at.run()
    assert not at.exception
    assert at.session_state["stage"] == "result"
    markdown = _markdown(at)
    assert "Letter with wishes" in markdown
    assert "Shopping list" in markdown
    assert "Xmas Car" in markdown
    assert "Base of Operations: Rovaniemi, Finland" in _text(at)
    assert "The elves have started work already!" in markdown
    assert len(at.link_button) >= 1
    assert "try-again" not in {button.key for button in at.button}


def test_fake_service_flow_reveals_wishes_shopping_and_finale() -> None:
    """Reveal the sections and exact microcopy from a faked service layer."""
    at = AppTest.from_function(_run_fake_app).run()
    at.button(key="choice-single").click()
    at.run()
    at.text_area(key="single-text").input(
        "Dear Santa, my name is Aino. I live at Koskikatu 20. "
        "I would love a wooden train."
    )
    at.button(key="send-single").click()
    at.run()
    assert not at.exception
    assert at.session_state["stage"] == "result"
    text = _text(at)
    assert "Letter with wishes" in text
    assert "Aino" in text
    assert "Koskikatu 20" in text
    assert "Wooden train" in text
    assert "Shopping list" in text
    assert "Xmas Car" in text
    assert "Base of Operations: Rovaniemi, Finland" in text
    assert "The elves have started work already!" in text
    assert len(at.link_button) >= 1


def test_base_search_keeps_rovaniemi_and_shows_the_friendly_notice() -> None:
    """A base that cannot be found keeps Rovaniemi and shows the exact notice."""
    at = AppTest.from_function(_run_fake_base_app).run()
    at.button(key="choice-single").click()
    at.run()
    at.text_input(key="base-query").input("Atlantis")
    at.button(key="set-base").click()
    at.run()
    assert not at.exception
    assert [
        element.value for element in at.warning
    ] == ["Santa couldn't find that base — he'll start from his home in Rovaniemi!"]
    assert "Base of Operations: Rovaniemi, Finland" in _text(at)


def test_sleigh_demo_renders_the_route_section_without_error() -> None:
    """Open a sleigh demo and draw its route section without raising."""
    at = AppTest.from_function(_run_app).run(timeout=30)
    at.button(key="choice-demo").click()
    at.run()
    at.button(key="demo-sleigh-batch").click()
    at.run()
    assert not at.exception
    assert "Sleigh Mode" in _markdown(at)


def test_demo_resets_a_searched_base_back_to_rovaniemi() -> None:
    """A demo always starts from Rovaniemi even after a searched base."""
    at = AppTest.from_function(_run_fake_app).run()
    at.session_state["base"] = GeoCoord(latitude=69.6492, longitude=18.9553)
    at.session_state["base-name"] = "Tromsø, Norway"
    at.button(key="choice-demo").click()
    at.run()
    at.button(key="demo-car-batch").click()
    at.run()
    assert not at.exception
    assert "Base of Operations: Rovaniemi, Finland" in _text(at)


def test_start_over_returns_the_compose_page_to_the_landing() -> None:
    """Offer a start-over control on the compose page that clears the session."""
    at = AppTest.from_function(_run_app).run(timeout=30)
    at.button(key="choice-single").click()
    at.run()
    assert at.session_state["stage"] == "compose"
    assert "start-over" in {button.key for button in at.button}
    at.button(key="start-over").click()
    at.run()
    assert at.session_state["stage"] == "landing"
    assert not at.session_state.get("result")


def test_photo_letter_card_shows_the_uploaded_photo() -> None:
    """A letter sent as a photo alone draws the photo instead of a blank card."""
    at = AppTest.from_function(_run_fake_app).run()
    at.button(key="choice-single").click()
    at.run()
    at.button(key="send-single").click()
    at.run()
    assert not at.exception
    assert at.session_state["stage"] == "result"
    markdown = _markdown(at)
    assert "wishphoto" in markdown
    assert "data:image/jpeg;base64," in markdown


def test_start_over_returns_the_result_page_to_the_landing() -> None:
    """Offer the start-over control on the result page as well."""
    at = AppTest.from_function(_run_fake_app).run()
    at.button(key="choice-single").click()
    at.run()
    at.text_area(key="single-text").input(
        "Dear Santa, my name is Aino. I live at Koskikatu 20. "
        "I would love a wooden train."
    )
    at.button(key="send-single").click()
    at.run()
    assert at.session_state["stage"] == "result"
    assert "start-over" in {button.key for button in at.button}
    at.button(key="start-over").click()
    at.run()
    assert at.session_state["stage"] == "landing"
