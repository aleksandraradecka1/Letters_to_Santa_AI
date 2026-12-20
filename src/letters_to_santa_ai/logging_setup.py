"""Configure standard-library logging for the application."""

import logging
import sys

from letters_to_santa_ai.config import LoggingConfig

LOGGER = logging.getLogger(__name__)


class LoggingConfigurator:
    """Install the configured stdout handler on the root logger once."""

    def configure(self, config: LoggingConfig) -> None:
        """Apply the logging level, format, and stdout handler."""
        levels = logging.getLevelNamesMapping()
        level = levels.get(config.level.upper())
        if level is None:
            raise ValueError(f"Unknown logging level: {config.level}")
        formatter = logging.Formatter(config.format)
        root_logger = logging.getLogger()
        root_logger.setLevel(level)
        for handler in list(root_logger.handlers):
            if getattr(handler, "_letters_to_santa_handler", False):
                root_logger.removeHandler(handler)
        handler = logging.StreamHandler(stream=sys.stdout)
        setattr(handler, "_letters_to_santa_handler", True)
        handler.setFormatter(formatter)
        root_logger.addHandler(handler)
        LOGGER.debug("Logging configured at level %s", config.level.upper())
