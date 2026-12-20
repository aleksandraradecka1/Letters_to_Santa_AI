"""Check the deployment smoke criteria the verification ticket requires."""

import json
import socket
from pathlib import Path

import pytest

from letters_to_santa_ai.bootstrap import ApplicationContext
from letters_to_santa_ai.config import AppConfig, ConfigLoader
from letters_to_santa_ai.secrets import Secrets
from letters_to_santa_ai.services.demo_catalog import DemoCatalog
from letters_to_santa_ai.services.demo_runner import DemoRunner
from letters_to_santa_ai.services.pipeline import LetterService
from letters_to_santa_ai.ui.presenter import UiPresenter
from letters_to_santa_ai.ui.runtime import ServiceFactory, UiServices

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"
RECORDED_FIXTURES = (
    "openrouter_extraction.json",
    "channel3_search_fire_truck.json",
    "nominatim_rovaniemi.json",
    "osrm_route_rovaniemi.json",
    "osrm_trip_reordered.json",
)
DEMO_IDS = ("sleigh-batch", "car-batch", "car-single", "no-address", "heart")


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail any offline-path run that tries to open a network socket."""

    def _blocked(*args: object, **kwargs: object) -> None:
        raise AssertionError("the offline path must not touch the network")

    monkeypatch.setattr(socket.socket, "connect", _blocked)


def _config() -> AppConfig:
    """Load the repository configuration."""
    return ConfigLoader().load()


def _services_without_secrets() -> UiServices:
    """Build the real services with every secret missing."""
    config = _config()
    context = ApplicationContext(config, Secrets(None, None))
    return ServiceFactory(context).build()


def test_the_app_builds_with_every_secret_missing() -> None:
    """Build the real services with no keys and no network."""
    services = _services_without_secrets()
    assert isinstance(services.service, LetterService)
    assert {summary.id for summary in services.demos.list_demos()} == set(DEMO_IDS)


def test_the_offline_try_path_runs_every_demo_without_secrets() -> None:
    """Run each demo end to end with no keys and no network."""
    config = _config()
    services = _services_without_secrets()
    for demo_id in DEMO_IDS:
        result = DemoRunner(config, services.demos.load(demo_id)).run()
        assert result.letters


def test_the_zero_address_path_shows_the_shopping_list_without_a_map() -> None:
    """Render the address-less demo with a shopping list and no route."""
    config = _config()
    catalog = DemoCatalog(config.paths.demos_dir, config.demos, config.notices)
    result = DemoRunner(config, catalog.load("no-address")).run()
    view = UiPresenter(config).result_view(result)
    assert view.shopping is not None
    assert view.route is None
    assert view.no_address_notice == config.notices.no_address


@pytest.mark.parametrize("name", RECORDED_FIXTURES)
def test_recorded_contract_fixtures_are_committed(name: str) -> None:
    """Keep each recorded external-service fixture readable JSON."""
    payload = json.loads((FIXTURE_DIR / name).read_text(encoding="utf-8"))
    assert payload
