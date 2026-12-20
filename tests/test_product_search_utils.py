"""Test toy description normalization for distinct product searches."""

from letters_to_santa_ai.clients.product_search_utils import normalize_query


def test_trims_and_collapses_whitespace() -> None:
    """Fold runs of whitespace and the outer edges into single spaces."""
    assert normalize_query("  a red   fire truck ") == "a red fire truck"


def test_case_folds_the_description() -> None:
    """Fold case so differently cased toys compare as identical."""
    assert normalize_query("A Red Fire Truck") == "a red fire truck"


def test_whitespace_only_text_folds_to_an_empty_key() -> None:
    """Fold blank text into an empty key."""
    assert normalize_query("   ") == ""
