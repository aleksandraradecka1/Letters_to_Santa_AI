"""Configure standard-library logging for the application."""

import logging
import sys

from letters_to_santa_ai.config import LoggingConfig

LOGGER = logging.getLogger(__name__)


class LoggingConfigurator:
    """Install the configured stdout handler on the root logger once."""

    def configure(self, config: LoggingConfig) -> None:
        """Apply the logging level, format, and stdout-only handler."""
        root_logger = logging.getLogger()
        root_logger.setLevel(config.level.upper())
        for handler in list(root_logger.handlers):
            root_logger.removeHandler(handler)
        handler = logging.StreamHandler(stream=sys.stdout)
        handler.setFormatter(logging.Formatter(config.format))
        root_logger.addHandler(handler)
        for name, level in config.quiet_loggers.items():
            logging.getLogger(name).setLevel(level.upper())
        LOGGER.debug("Logging configured at level %s", config.level.upper())
