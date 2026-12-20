"""Build the long-lived services the Streamlit layer reuses across runs."""

import logging
from dataclasses import dataclass

from letters_to_santa_ai.bootstrap import ApplicationContext
from letters_to_santa_ai.clients.extraction import (
    ExtractionClient,
    ExtractionFailed,
    ExtractionFailureReason,
    ExtractionOutcome,
)
from letters_to_santa_ai.clients.geocoding import GeocodingClient
from letters_to_santa_ai.clients.product_search import Channel3ProductSearchClient
from letters_to_santa_ai.clients.routing import OsrmRoutingClient
from letters_to_santa_ai.config import AppConfig
from letters_to_santa_ai.schemas import GeoCoord, LetterImage
from letters_to_santa_ai.secrets import Secrets
from letters_to_santa_ai.services.breaker import CircuitBreaker
from letters_to_santa_ai.services.demo_catalog import DemoCatalog
from letters_to_santa_ai.services.pipeline import LetterService
from letters_to_santa_ai.workflow.base_of_operations import BaseOfOperationsResolver
from letters_to_santa_ai.workflow.extract import ExtractionAdapter

LOGGER = logging.getLogger(__name__)


class UnavailableExtraction:
    """Refuse to read live letters when no OpenRouter key is configured."""

    def extract(self, letter_text: str, image: LetterImage | None) -> ExtractionOutcome:
        """Fail every live letter so the visitor sees the friendly notice."""
        raise ExtractionFailed(ExtractionFailureReason.RETRIES_EXHAUSTED)


@dataclass(frozen=True)
class UiServices:
    """Hold the configuration, the letter service, the demos and the base resolver."""

    config: AppConfig
    service: LetterService
    demos: DemoCatalog
    base_resolver: BaseOfOperationsResolver


class ServiceFactory:
    """Build the application's services from a bootstrapped context."""

    def __init__(self, context: ApplicationContext) -> None:
        """Keep the context whose configuration and secrets services are built from."""
        self._context = context

    def build(self) -> UiServices:
        """Create the letter service, the demo catalogue and the base resolver once."""
        config = self._context.config
        secrets = self._context.secrets
        breaker = CircuitBreaker(config.safety.breaker)
        geocoder = GeocodingClient.from_config(config)
        service = LetterService(
            config,
            self._extraction(config, secrets),
            Channel3ProductSearchClient.from_config(config, secrets.channel3_token),
            geocoder,
            OsrmRoutingClient.from_config(config),
            breaker,
        )
        default_base = config.routing.default_base
        base_resolver = BaseOfOperationsResolver(
            geocoder,
            GeoCoord(latitude=default_base.latitude, longitude=default_base.longitude),
            config.notices,
        )
        demos = DemoCatalog(config.paths.demos_dir, config.demos, config.notices)
        LOGGER.info("Prepared the live letter service and the demo catalogue.")
        return UiServices(
            config=config,
            service=service,
            demos=demos,
            base_resolver=base_resolver,
        )

    def _extraction(self, config: AppConfig, secrets: Secrets) -> ExtractionAdapter:
        """Build the extraction client, or a refusing stand-in without a key."""
        if secrets.openrouter_api_key is not None:
            return ExtractionClient.from_config(config, secrets.openrouter_api_key)
        LOGGER.warning("No OpenRouter key is configured; live letters cannot be read.")
        return UnavailableExtraction()
