"""Check every committed demo renders its sections without any live call."""

from letters_to_santa_ai.config import ConfigLoader
from letters_to_santa_ai.services.demo_catalog import DemoCatalog
from letters_to_santa_ai.services.demo_runner import DemoRunner
from letters_to_santa_ai.ui.presenter import UiPresenter
from letters_to_santa_ai.ui.views import ResultView


def _view(demo_id: str) -> ResultView:
    """Run one committed demo through the presenter and return its result view."""
    config = ConfigLoader().load()
    catalog = DemoCatalog(config.paths.demos_dir, config.demos, config.notices)
    result = DemoRunner(config, catalog.load(demo_id)).run()
    return UiPresenter(config).result_view(result)


def test_sleigh_batch_shows_five_cards_and_a_sleigh_route() -> None:
    view = _view("sleigh-batch")
    assert len(view.wish_cards) == 5
    assert view.shopping is not None
    assert view.shopping.available is True
    assert view.route is not None
    assert view.route.mode_label == "Sleigh Mode"
    assert len(view.route.stops) == 5


def test_car_batch_shows_three_cards_and_a_car_route() -> None:
    view = _view("car-batch")
    assert len(view.wish_cards) == 3
    assert view.route is not None
    assert view.route.mode_label == "Xmas Car"
    assert view.route.base_label == "Base of Operations: Rovaniemi, Finland"


def test_car_single_shows_one_card_and_one_stop() -> None:
    view = _view("car-single")
    assert len(view.wish_cards) == 1
    assert view.route is not None
    assert len(view.route.stops) == 1


def test_no_address_keeps_the_shopping_list_without_a_route() -> None:
    view = _view("no-address")
    assert len(view.wish_cards) == 1
    assert view.shopping is not None
    assert view.route is None
    assert view.no_address_notice == ConfigLoader().load().notices.no_address


def test_heart_shows_the_magic_card_and_nothing_to_buy() -> None:
    view = _view("heart")
    assert view.wish_cards == ()
    assert view.magic_heading is not None
    assert view.magic_quote == ConfigLoader().load().notices.emotional_wish
    assert view.shopping is None
    assert view.route is None
    assert view.finale_heading is None


def test_every_demo_with_toys_finishes_with_the_workshop_finale() -> None:
    for demo_id in ("sleigh-batch", "car-batch", "car-single", "no-address"):
        view = _view(demo_id)
        assert view.finale_heading == "The elves have started work already!"


def test_batch_demos_group_the_shopping_list_by_child() -> None:
    """A batch demo groups its shopping list per child; a single demo stays flat."""
    sleigh = _view("sleigh-batch")
    assert sleigh.shopping is not None
    assert sleigh.shopping.grouped is True
    assert len(sleigh.shopping.groups) == len(sleigh.wish_cards)

    car = _view("car-batch")
    assert car.shopping is not None
    assert car.shopping.grouped is True
    assert len(car.shopping.groups) == len(car.wish_cards)

    single = _view("car-single")
    assert single.shopping is not None
    assert single.shopping.grouped is False
    assert len(single.shopping.groups) == 1
