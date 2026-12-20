"""Test that a demo runs entirely from its committed artifacts."""

import socket

import pytest

from letters_to_santa_ai.config import AppConfig, ConfigLoader
from letters_to_santa_ai.services.demo_catalog import DemoArtifacts, DemoCatalog
from letters_to_santa_ai.services.demo_runner import DemoRunner
from letters_to_santa_ai.workflow.assemble import SubmissionResult
from letters_to_santa_ai.workflow.route import RouteMode


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail a demo run that tries to open a network socket."""

    def _blocked(*args: object, **kwargs: object) -> None:
        raise AssertionError("a demo run must not touch the network")

    monkeypatch.setattr(socket.socket, "connect", _blocked)


def _config() -> AppConfig:
    """Load the repository configuration."""
    return ConfigLoader().load()


def _run(demo_id: str) -> SubmissionResult:
    """Run one committed demo with no live calls."""
    config = _config()
    catalog = DemoCatalog(config.paths.demos_dir, config.demos, config.notices)
    artifacts: DemoArtifacts = catalog.load(demo_id)
    return DemoRunner(config, artifacts).run()


def test_sleigh_batch_flees_by_sleigh() -> None:
    """Run the far-flung batch as a Sleigh Mode route with every stop."""
    result = _run("sleigh-batch")
    assert len(result.letters) == 5
    assert result.route is not None
    assert result.route.mode is RouteMode.SLEIGH_MODE
    assert len(result.route.stops) == 5
    assert all(letter.geocoded_address is not None for letter in result.letters)
    assert all(letter.product_matches for letter in result.letters)
    assert not result.notices


def test_car_batch_drives_the_christmas_car() -> None:
    """Run the nearby batch as an Xmas Car route in travel order."""
    result = _run("car-batch")
    assert len(result.letters) == 3
    assert result.route is not None
    assert result.route.mode is RouteMode.XMAS_CAR
    assert result.route.geometry["type"] == "LineString"
    assert all(letter.geocoded_address is not None for letter in result.letters)
    assert all(letter.product_matches for letter in result.letters)
    assert not result.notices


def test_car_single_drives_the_christmas_car() -> None:
    """Run the single nearby letter as an Xmas Car route."""
    result = _run("car-single")
    assert len(result.letters) == 1
    assert result.route is not None
    assert result.route.mode is RouteMode.XMAS_CAR
    assert result.notices == ()


def test_no_address_batch_has_no_route_and_a_notice() -> None:
    """Run the address-less batch without a route and with the no-address notice."""
    config = _config()
    result = _run("no-address")
    assert len(result.letters) == 1
    assert result.route is None
    assert result.letters[0].geocoded_address is None
    assert result.letters[0].product_matches
    assert result.notices == (config.notices.no_address,)


def test_wish_from_the_heart_gets_the_magic_reply() -> None:
    """Run the emotional letter with no route, no notice, and the magic reply."""
    config = _config()
    result = _run("heart")
    assert len(result.letters) == 1
    assert result.route is None
    assert result.notices == ()
    assert result.letters[0].product_matches == []
    assert result.letters[0].rejection_message == config.notices.emotional_wish


def test_letters_keep_their_child_names() -> None:
    """Keep each demo letter's extracted child name."""
    result = _run("car-batch")
    assert [letter.child_name for letter in result.letters] == [
        "Aino",
        "Eetu",
        "Inkeri",
    ]
