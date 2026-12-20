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
    yield
    root.handlers = original_handlers
    root.setLevel(original_level)


def test_configure_sets_level_format_and_stdout_handler(
    restore_logging: None,
) -> None:
    """Apply configured level and format with a stdout handler."""
    config = LoggingConfig(level="DEBUG", format="%(levelname)s:%(message)s")
    LoggingConfigurator().configure(config)
    root = logging.getLogger()
    handlers = [
        handler
        for handler in root.handlers
        if getattr(handler, "_letters_to_santa_handler", False)
    ]
    assert root.level == logging.DEBUG
    assert len(handlers) == 1
    assert handlers[0].stream is sys.stdout
    assert handlers[0].formatter
    assert handlers[0].formatter._fmt == "%(levelname)s:%(message)s"


def test_configure_is_idempotent(restore_logging: None) -> None:
    """Keep one application handler when configured repeatedly."""
    configurator = LoggingConfigurator()
    config = LoggingConfig(level="INFO", format="%(message)s")
    configurator.configure(config)
    configurator.configure(config)
    handlers = [
        handler
        for handler in logging.getLogger().handlers
        if getattr(handler, "_letters_to_santa_handler", False)
    ]
    assert len(handlers) == 1


def test_configure_rejects_unknown_level(restore_logging: None) -> None:
    """Raise when the configured level is unknown."""
    with pytest.raises(ValueError):
        LoggingConfigurator().configure(
            LoggingConfig(level="LOUD", format="%(message)s")
        )
