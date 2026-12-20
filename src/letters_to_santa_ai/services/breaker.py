"""Enforce the process-wide live-activity circuit breaker."""

import logging
import time
from collections import deque
from typing import Callable

from letters_to_santa_ai.config import BreakerConfig

LOGGER = logging.getLogger(__name__)

type Clock = Callable[[], float]


class CircuitBreaker:
    """Track live activity and pause it when a rolling threshold is reached."""

    def __init__(self, config: BreakerConfig, clock: Clock | None = None) -> None:
        """Store the thresholds and the time source."""
        self._config = config
        self._clock = clock or time.monotonic
        self._letters: deque[float] = deque()
        self._spend: deque[tuple[float, float]] = deque()
        self._searches: deque[float] = deque()

    def allow_letter(self) -> bool:
        """Report whether a new live letter may start."""
        letters_ok = self._recent_letters() < self._config.live_letters_per_hour
        spend_ok = self._recent_spend() < self._config.spend_usd_per_day
        return letters_ok and spend_ok

    def allow_search(self) -> bool:
        """Report whether a live product search may run."""
        return self._recent_searches() < self._config.distinct_searches_per_day

    def record_letter(self) -> None:
        """Count one started live letter."""
        self._letters.append(self._clock())

    def record_spend(self, usd: float) -> None:
        """Add one letter's actual LLM spend to the rolling day."""
        self._spend.append((self._clock(), usd))

    def record_search(self) -> None:
        """Count one distinct live product search."""
        self._searches.append(self._clock())

    def _recent_letters(self) -> int:
        """Count letters started within the rolling hour."""
        self._prune(self._letters, self._config.letter_window_seconds)
        return len(self._letters)

    def _recent_spend(self) -> float:
        """Sum the LLM spend charged within the rolling day."""
        self._prune_spend(self._config.spend_window_seconds)
        return sum(amount for _, amount in self._spend)

    def _recent_searches(self) -> int:
        """Count distinct searches taken within the rolling day."""
        self._prune(self._searches, self._config.search_window_seconds)
        return len(self._searches)

    def _prune(self, timestamps: deque[float], window_seconds: int) -> None:
        """Drop timestamps that have left the rolling window."""
        cutoff = self._clock() - window_seconds
        while timestamps and timestamps[0] <= cutoff:
            timestamps.popleft()

    def _prune_spend(self, window_seconds: int) -> None:
        """Drop spend records that have left the rolling window."""
        cutoff = self._clock() - window_seconds
        while self._spend and self._spend[0][0] <= cutoff:
            self._spend.popleft()
