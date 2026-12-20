"""Smoke-test the Streamlit flow through the real widget layer."""

from streamlit.testing.v1 import AppTest

PRIVACY_NOTICE = (
    "Please don't include real names, addresses, school details, phone numbers, "
    "or other personal information. Santa's demo works fine with pretend details — "
    "and anything you type or upload may be sent to external AI and product-search "
    "services to work its magic."
)
THEME_NAMES = {
    "Space enthusiast",
    "Train lover next door",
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
        """Skip the reading pause so the smoke test runs instantly."""
        return None

    context = ApplicationBootstrapper().bootstrap()
    services = ServiceFactory(context).build()
    SantaApp(services, UiPresenter(context.config), sleeper=_instant).run()


def _markdown(at: AppTest) -> str:
    """Join every rendered markdown block into one searchable string."""
    return " ".join(element.value for element in at.markdown)


def test_landing_offers_exactly_three_choices() -> None:
    at = AppTest.from_function(_run_app).run()
    assert not at.exception
    assert at.session_state["stage"] == "landing"
    assert {button.label for button in at.button} == {
        "Single letter",
        "Batch of letters",
        "Demo",
    }


def test_single_compose_shows_the_privacy_and_commission_notes() -> None:
    at = AppTest.from_function(_run_app).run()
    at.button(key="choice-single").click().run()
    assert not at.exception
    assert at.session_state["stage"] == "compose"
    text = _markdown(at)
    assert PRIVACY_NOTICE in text
    assert (
        "Channel 3 enables a commission from the items bought using the provided links."
        in text
    )


def test_batch_add_letter_adds_one_field_per_child() -> None:
    at = AppTest.from_function(_run_app).run()
    at.button(key="choice-batch").click().run()
    assert len(at.text_area) == 1
    at.button(key="add-letter").click().run()
    assert not at.exception
    assert len(at.text_area) == 2


def test_demo_picker_names_every_theme() -> None:
    at = AppTest.from_function(_run_app).run()
    at.button(key="choice-demo").click().run()
    assert not at.exception
    assert {button.label for button in at.button} == THEME_NAMES


def test_demo_flow_reveals_every_section_and_ends_with_the_finale() -> None:
    at = AppTest.from_function(_run_app).run()
    at.button(key="choice-demo").click().run()
    at.button(key="demo-car-batch").click().run()
    assert not at.exception
    assert at.session_state["stage"] == "result"
    text = _markdown(at)
    assert "Letter with wishes" in text
    assert "Shopping list" in text
    assert "Xmas Car" in text
    assert "The elves have started work already!" in text
    assert len(at.link_button) >= 1
    assert at.button(key="restart")
