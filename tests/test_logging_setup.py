"""Test one-time logging configuration."""

import logging
import sys
from collections.abc import Iterator

import pytest

from letters_to_santa_ai.config import LoggingConfig
from letters_to_santa_ai.logging_setup import LoggingConfigurator


@pytest.fixture
def restore_logging() -> Iterator[None]:
    """Restore the root logger state after each test."""
    root = logging.getLogger()
    original_level = root.level
    original_handlers = list(root.handlers)
    third_party_levels = {
        name: logging.getLogger(name).level
        for name in ("httpx", "httpcore", "urllib3")
    }
    yield
    root.handlers = original_handlers
    root.setLevel(original_level)
    for name, level in third_party_levels.items():
        logging.getLogger(name).setLevel(level)


def test_configure_sets_level_format_and_stdout_handler(
    restore_logging: None,
) -> None:
    """Apply configured level and format with a stdout handler."""
    config = LoggingConfig(
        level="DEBUG", format="%(levelname)s:%(message)s", quiet_loggers={}
    )
    LoggingConfigurator().configure(config)
    root = logging.getLogger()
    assert root.level == logging.DEBUG
    assert len(root.handlers) == 1
    assert root.handlers[0].stream is sys.stdout
    assert root.handlers[0].formatter
    assert root.handlers[0].formatter._fmt == "%(levelname)s:%(message)s"


def test_configure_is_idempotent(restore_logging: None) -> None:
    """Keep one application handler when configured repeatedly."""
    configurator = LoggingConfigurator()
    config = LoggingConfig(level="INFO", format="%(message)s", quiet_loggers={})
    configurator.configure(config)
    configurator.configure(config)
    assert len(logging.getLogger().handlers) == 1


def test_configure_applies_the_configured_third_party_levels(
    restore_logging: None,
) -> None:
    """Silence library request logs that could carry addresses or coordinates."""
    LoggingConfigurator().configure(
        LoggingConfig(
            level="DEBUG",
            format="%(message)s",
            quiet_loggers={"httpx": "ERROR", "urllib3": "WARNING"},
        )
    )
    assert logging.getLogger("httpx").level == logging.ERROR
    assert logging.getLogger("urllib3").level == logging.WARNING


def test_configure_rejects_unknown_level(restore_logging: None) -> None:
    """Raise when the configured level is unknown."""
    with pytest.raises(ValueError):
        LoggingConfigurator().configure(
            LoggingConfig(level="LOUD", format="%(message)s", quiet_loggers={})
        )
