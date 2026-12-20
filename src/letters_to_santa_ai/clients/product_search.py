"""Search the Channel 3 catalogue for toy descriptions, with reuse and caps."""

import logging
import time
from collections.abc import Callable
from enum import Enum
from typing import Protocol

import httpx
from pydantic import ValidationError

from letters_to_santa_ai.clients.product_search_utils import normalize_query
from letters_to_santa_ai.config import (
    AppConfig,
    Channel3ServiceConfig,
    SafetyConfig,
)
from letters_to_santa_ai.schemas import Channel3SearchResponse, ProductMatch

LOGGER = logging.getLogger(__name__)

type Sleeper = Callable[[float], None]


class ProductSearchFailureReason(str, Enum):
    """Name why the toy catalogue could not answer a search."""

    NOT_CONFIGURED = "not_configured"
    TRANSPORT = "transport"
    INVALID_RESPONSE = "invalid_response"
    REQUEST_REFUSED = "request_refused"
    RETRIES_EXHAUSTED = "retries_exhausted"
    BREAKER_PAUSED = "breaker_paused"


class ProductSearchTransportError(Exception):
    """Signal one failed catalogue call before retries are considered."""

    def __init__(
        self,
        status_code: int | None = None,
        invalid_response: bool = False,
    ) -> None:
        """Store the HTTP status and whether the reply was unreadable."""
        self.status_code = status_code
        self.invalid_response = invalid_response
        message = (
            f"HTTP {status_code}" if status_code is not None else "no response"
        )
        super().__init__(message)


class ProductSearchUnavailable(Exception):
    """Signal that the toy catalogue is unavailable for this submission."""

    def __init__(
        self,
        reason: ProductSearchFailureReason,
        status_code: int | None = None,
    ) -> None:
        """Store the failure reason and optional HTTP status."""
        self.reason = reason
        self.status_code = status_code
        super().__init__(reason.value)


class ProductSearchAdapter(Protocol):
    """Search the catalogue for one toy description."""

    def search(self, query: str) -> Channel3SearchResponse:
        """Return the search envelope or raise an unavailability error."""
        ...


class Channel3ProductSearchClient:
    """Call the Channel 3 search endpoint with one bounded retry."""

    def __init__(
        self,
        channel3: Channel3ServiceConfig,
        safety: SafetyConfig,
        token: str | None,
        http_client: httpx.Client | None = None,
        sleeper: Sleeper | None = None,
    ) -> None:
        """Store the endpoint, guardrails, token, and injected collaborators."""
        self._channel3 = channel3
        self._safety = safety
        self._token = token
        self._http_client = (
            http_client
            if http_client is not None
            else httpx.Client(timeout=safety.channel3_timeout_seconds)
        )
        self._sleeper = sleeper if sleeper is not None else time.sleep

    @classmethod
    def from_config(
        cls,
        config: AppConfig,
        token: str | None,
        http_client: httpx.Client | None = None,
        sleeper: Sleeper | None = None,
    ) -> "Channel3ProductSearchClient":
        """Build a client wired to the Channel 3 service settings."""
        return cls(
            config.services.channel3,
            config.safety,
            token,
            http_client,
            sleeper,
        )

    def search(self, query: str) -> Channel3SearchResponse:
        """Search for one toy description within the retry policy."""
        if self._token is None:
            LOGGER.warning("The toy catalogue is not configured; skipping its search.")
            raise ProductSearchUnavailable(ProductSearchFailureReason.NOT_CONFIGURED)
        retries_used = 0
        while True:
            try:
                return self._send(query)
            except ProductSearchTransportError as error:
                if (
                    self._is_retryable(error.status_code)
                    and retries_used < self._safety.channel3_max_retries
                ):
                    retries_used += 1
                    delay = self._safety.retry_backoff_seconds[0]
                    LOGGER.warning(
                        "The toy catalogue is busy; retrying in %.1f seconds.",
                        delay,
                    )
                    self._sleeper(delay)
                    continue
                reason = self._classify(error)
                LOGGER.warning(
                    "The toy catalogue did not answer (%s).", reason.value
                )
                raise ProductSearchUnavailable(
                    reason, error.status_code
                ) from error

    def _send(self, query: str) -> Channel3SearchResponse:
        """Send one catalogue request and parse its response envelope."""
        try:
            response = self._http_client.post(
                self._channel3.endpoint,
                headers={self._channel3.auth_header: self._token},
                json={"query": query},
            )
        except httpx.TransportError as error:
            raise ProductSearchTransportError() from error
        if not response.is_success:
            raise ProductSearchTransportError(status_code=response.status_code)
        try:
            payload = response.json()
        except ValueError as error:
            raise ProductSearchTransportError(invalid_response=True) from error
        try:
            return Channel3SearchResponse.model_validate(payload)
        except ValidationError as error:
            raise ProductSearchTransportError(
                status_code=response.status_code,
                invalid_response=True,
            ) from error

    def _is_retryable(self, status_code: int | None) -> bool:
        """Check whether an HTTP status deserves the single retry."""
        if status_code is None:
            return False
        if status_code in self._safety.retryable_status_codes:
            return True
        return (
            self._safety.retryable_status_min
            <= status_code
            <= self._safety.retryable_status_max
        )

    def _classify(
        self, error: ProductSearchTransportError
    ) -> ProductSearchFailureReason:
        """Map one failed call to a catalogue failure reason."""
        if error.invalid_response:
            return ProductSearchFailureReason.INVALID_RESPONSE
        if error.status_code is None:
            return ProductSearchFailureReason.TRANSPORT
        if self._is_retryable(error.status_code):
            return ProductSearchFailureReason.RETRIES_EXHAUSTED
        return ProductSearchFailureReason.REQUEST_REFUSED


class ProductSearchSession:
    """Reuse distinct toy searches and hold the per-submission search cap."""

    def __init__(self, adapter: ProductSearchAdapter, max_searches: int) -> None:
        """Keep the catalogue adapter, the search cap, and an empty cache."""
        self._adapter = adapter
        self._max_searches = max_searches
        self._cache: dict[str, ProductMatch | None] = {}
        self._available = True
        self._searches_used = 0

    @property
    def available(self) -> bool:
        """Report whether the catalogue is still answering searches."""
        return self._available

    @property
    def searches_used(self) -> int:
        """Report how many distinct searches this submission has used."""
        return self._searches_used

    def search(self, query: str) -> ProductMatch | None:
        """Return the first product for one toy, reusing identical searches."""
        key = normalize_query(query)
        if not key:
            return None
        if key in self._cache:
            return self._cache[key]
        if not self._available or self._searches_used >= self._max_searches:
            return None
        self._searches_used += 1
        try:
            response = self._adapter.search(query.strip())
        except ProductSearchUnavailable:
            self._available = False
            self._cache[key] = None
            return None
        match = response.products[0] if response.products else None
        self._cache[key] = match
        return match
