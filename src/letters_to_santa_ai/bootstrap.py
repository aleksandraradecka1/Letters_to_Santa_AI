"""Bootstrap the application configuration, logging, and secrets."""

import logging
from dataclasses import dataclass
from pathlib import Path

from letters_to_santa_ai.config import AppConfig, ConfigLoader
from letters_to_santa_ai.logging_setup import LoggingConfigurator
from letters_to_santa_ai.secrets import Secrets, SecretsLoader

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class ApplicationContext:
    """Hold runtime configuration and resolved secrets for the application."""

    config: AppConfig
    secrets: Secrets


class ApplicationBootstrapper:
    """Load configuration, configure logging, and resolve secrets once."""

    def __init__(self, config_path: Path | None = None) -> None:
        """Remember the optional configuration file path."""
        self._config_path = config_path

    def bootstrap(self) -> ApplicationContext:
        """Load config, configure logging, and load service secrets."""
        config = ConfigLoader().load(self._config_path)
        LoggingConfigurator().configure(config.logging)
        secrets = SecretsLoader().load(config.services.secrets)
        LOGGER.info("Letters to Santa AI is ready.")
        return ApplicationContext(config=config, secrets=secrets)
