"""Fold addresses into comparison keys for geocoding lookups."""

import logging

LOGGER = logging.getLogger(__name__)


def normalize_address(query: str) -> str:
    """Collapse whitespace and case so equal addresses share a cache key."""
    return " ".join(query.split()).casefold()
