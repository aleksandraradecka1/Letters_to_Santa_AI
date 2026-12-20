"""Fold toy descriptions into comparison keys for product searches."""

import logging

LOGGER = logging.getLogger(__name__)


def normalize_query(query: str) -> str:
    """Fold a toy description into a comparison key for deduplication."""
    return " ".join(query.split()).casefold()
