"""Test the circuit breaker's rolling-window thresholds and boundaries."""

from letters_to_santa_ai.config import BreakerConfig, ConfigLoader
from letters_to_santa_ai.services.breaker import CircuitBreaker


class FakeClock:
    """Report a controllable monotonic time."""

    def __init__(self) -> None:
        """Start the clock at zero."""
        self._now = 0.0

    def __call__(self) -> float:
        """Return the current time."""
        return self._now

    def advance(self, seconds: float) -> None:
        """Move the clock forward."""
        self._now += seconds


def _breaker_config() -> BreakerConfig:
    """Load the repository breaker thresholds."""
    return ConfigLoader().load().safety.breaker


def _breaker(config: BreakerConfig) -> tuple[CircuitBreaker, FakeClock]:
    """Build a breaker with a controllable clock."""
    clock = FakeClock()
    return CircuitBreaker(config, clock), clock


def test_letters_are_allowed_up_to_the_hourly_limit() -> None:
    """Allow exactly the configured number of letters in a rolling hour."""
    config = _breaker_config()
    breaker, _ = _breaker(config)
    for _ in range(config.live_letters_per_hour - 1):
        assert breaker.allow_letter() is True
        breaker.record_letter()
    assert breaker.allow_letter() is True
    breaker.record_letter()
    assert breaker.allow_letter() is False


def test_letters_slide_out_of_the_hour_window() -> None:
    """Forget letters once a full hour has passed."""
    config = _breaker_config()
    breaker, clock = _breaker(config)
    for _ in range(config.live_letters_per_hour):
        breaker.record_letter()
    assert breaker.allow_letter() is False
    clock.advance(config.letter_window_seconds)
    assert breaker.allow_letter() is True


def test_spend_up_to_the_daily_ceiling_allows_letters() -> None:
    """Block letters once the day's spend reaches the ceiling."""
    config = _breaker_config()
    breaker, _ = _breaker(config)
    breaker.record_spend(config.spend_usd_per_day - 0.01)
    assert breaker.allow_letter() is True
    breaker.record_spend(0.01)
    assert breaker.allow_letter() is False


def test_spend_slides_out_of_the_day_window() -> None:
    """Forget spend once a full day has passed."""
    config = _breaker_config()
    breaker, clock = _breaker(config)
    breaker.record_spend(config.spend_usd_per_day)
    assert breaker.allow_letter() is False
    clock.advance(config.spend_window_seconds)
    assert breaker.allow_letter() is True


def test_searches_are_allowed_up_to_the_daily_limit() -> None:
    """Allow exactly the configured number of distinct searches in a rolling day."""
    config = _breaker_config()
    breaker, _ = _breaker(config)
    for _ in range(config.distinct_searches_per_day - 1):
        assert breaker.allow_search() is True
        breaker.record_search()
    assert breaker.allow_search() is True
    breaker.record_search()
    assert breaker.allow_search() is False


def test_searches_slide_out_of_the_day_window() -> None:
    """Forget searches once a full day has passed."""
    config = _breaker_config()
    breaker, clock = _breaker(config)
    for _ in range(config.distinct_searches_per_day):
        breaker.record_search()
    assert breaker.allow_search() is False
    clock.advance(config.search_window_seconds)
    assert breaker.allow_search() is True


def test_a_paused_letter_limit_does_not_pause_searches() -> None:
    """Keep searching the catalogue while new letters are paused."""
    config = _breaker_config()
    breaker, _ = _breaker(config)
    breaker.record_spend(config.spend_usd_per_day)
    assert breaker.allow_letter() is False
    assert breaker.allow_search() is True


def test_a_paused_search_limit_does_not_pause_letters() -> None:
    """Keep starting letters while product search is paused."""
    config = _breaker_config()
    breaker, _ = _breaker(config)
    for _ in range(config.distinct_searches_per_day):
        breaker.record_search()
    assert breaker.allow_search() is False
    assert breaker.allow_letter() is True
