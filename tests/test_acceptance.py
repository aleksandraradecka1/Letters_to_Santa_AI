"""Check the deployment smoke criteria the verification ticket requires."""

import socket

import pytest
from streamlit.testing.v1 import AppTest

from letters_to_santa_ai.bootstrap import ApplicationContext
from letters_to_santa_ai.config import AppConfig, ConfigLoader
from letters_to_santa_ai.schemas import GeoCoord, LetterDraft
from letters_to_santa_ai.secrets import Secrets
from letters_to_santa_ai.services.demo_runner import DemoRunner
from letters_to_santa_ai.services.pipeline import LetterService
from letters_to_santa_ai.ui.runtime import ServiceFactory, UiServices

DEMO_IDS = ("sleigh-batch", "car-batch", "car-single", "no-address", "heart")


@pytest.fixture
def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail an offline-path run that tries to open a network socket."""

    def _blocked(*args: object, **kwargs: object) -> None:
        raise AssertionError("the offline path must not touch the network")

    monkeypatch.setattr(socket.socket, "connect", _blocked)


def _run_app() -> None:
    """Render the real application with an instant reading pause."""
    from letters_to_santa_ai.bootstrap import ApplicationBootstrapper
    from letters_to_santa_ai.ui.presenter import UiPresenter
    from letters_to_santa_ai.ui.runtime import ServiceFactory as Services
    from letters_to_santa_ai.ui.streamlit_app import SantaApp

    def _instant(seconds: float) -> None:
        """Return immediately instead of pausing."""
        return None

    context = ApplicationBootstrapper().bootstrap()
    services = Services(context).build()
    SantaApp(services, UiPresenter(context.config), sleeper=_instant).run()


def _config() -> AppConfig:
    """Load the repository configuration."""
    return ConfigLoader().load()


def _base(config: AppConfig) -> GeoCoord:
    """Return the configured base of operations."""
    default = config.routing.default_base
    return GeoCoord(latitude=default.latitude, longitude=default.longitude)


def _services_without_secrets() -> UiServices:
    """Build the real services with every secret missing."""
    config = _config()
    context = ApplicationContext(
        config, Secrets(openrouter_api_key=None, channel3_token=None)
    )
    return ServiceFactory(context).build()


def _markdown(at: AppTest) -> str:
    """Join the visible text of every markdown element."""
    return " ".join(str(element.value) for element in at.markdown)


def test_the_app_builds_with_every_secret_missing(_no_network: None) -> None:
    """Build the real services with no keys and no network."""
    services = _services_without_secrets()
    assert isinstance(services.service, LetterService)
    assert {summary.id for summary in services.demos.list_demos()} == set(DEMO_IDS)


def test_the_offline_try_path_runs_every_demo_without_secrets(
    _no_network: None,
) -> None:
    """Run each demo end to end with no keys and no network."""
    config = _config()
    services = _services_without_secrets()
    for demo_id in DEMO_IDS:
        outcome = DemoRunner(config, services.demos.load(demo_id)).run()
        assert outcome.letters


def test_a_live_submission_degrades_when_every_provider_is_down(
    _no_network: None,
) -> None:
    """Run a live letter with no keys and no network and keep it labelled."""
    config = _config()
    services = _services_without_secrets()
    draft = LetterDraft(text="Dear Santa, I would love a red fire truck.")
    result = services.service.process([draft], _base(config))
    assert len(result.letters) == 1
    assert result.letters[0].rejection_message == config.notices.extraction_failed
    assert result.route is None


def test_the_zero_address_path_renders_the_shopping_list_without_a_map() -> None:
    """Render the address-less demo with a shopping list and no route."""
    config = _config()
    at = AppTest.from_function(_run_app).run(timeout=30)
    at.button(key="choice-demo").click()
    at.run()
    at.button(key="demo-no-address").click()
    at.run()
    assert not at.exception
    markdown = _markdown(at)
    assert "Shopping list" in markdown
    assert "Xmas Car" not in markdown
    assert "Sleigh Mode" not in markdown
    assert config.notices.no_address in markdown
