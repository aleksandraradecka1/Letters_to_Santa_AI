"""Test the Santa check node's decisions and its exact reply copy."""

from letters_to_santa_ai.config import AppConfig, ConfigLoader
from letters_to_santa_ai.schemas import LetterState, ToyExtraction
from letters_to_santa_ai.workflow.santa_check import SantaCheckNode

CONFIG = ConfigLoader().load()


def _node() -> SantaCheckNode:
    """Build a Santa check node over the repository notices."""
    return SantaCheckNode(CONFIG.notices)


def test_toy_letter_proceeds_unchanged() -> None:
    """Keep a letter with toys on the normal path with no reply message."""
    state = LetterState(
        raw_input="Dear Santa, please bring me a bike.",
        is_letter_to_santa=True,
        toys=[ToyExtraction(name="a bike")],
    )
    result = _node()(state)
    assert result == state
    assert result.rejection_message is None


def test_toy_letter_with_emotional_content_still_proceeds() -> None:
    """Let a letter with toys proceed even when it carries emotional wishes."""
    state = LetterState(
        raw_input="Dear Santa, I miss my grandma, and I would love a train set.",
        is_letter_to_santa=True,
        toys=[ToyExtraction(name="a train set", quantity=1)],
    )
    result = _node()(state)
    assert result.is_letter_to_santa is True
    assert result.toys == [ToyExtraction(name="a train set", quantity=1)]
    assert result.rejection_message is None


def test_emotional_wish_gets_the_exact_magic_reply() -> None:
    """Send the exact warm magic reply for a letter with only emotional wishes."""
    state = LetterState(
        raw_input="Dear Santa, I just wish my family were happy.",
        is_letter_to_santa=True,
        toys=[],
    )
    result = _node()(state)
    assert result.is_letter_to_santa is True
    assert result.rejection_message == (
        "Good luck! Santa Claus will know where you are, no worries, he will "
        "use his magic."
    )
    assert result.toys == []


def test_non_letter_is_turned_away_without_a_reply_message() -> None:
    """Stop a non-letter at the Santa check and leave the stamp to the UI."""
    state = LetterState(
        raw_input="What is the capital of France?",
        is_letter_to_santa=False,
        toys=[],
    )
    result = _node()(state)
    assert result.is_letter_to_santa is False
    assert result.rejection_message is None


def test_already_rejected_letter_is_returned_untouched() -> None:
    """Leave a letter that an earlier stage set aside unchanged."""
    state = LetterState(raw_input="too long", rejection_message="rejected")
    result = _node()(state)
    assert result == state


def test_config_supplies_the_magic_reply() -> None:
    """Read the warm magic reply from the application notices."""
    config: AppConfig = CONFIG
    assert config.notices.emotional_wish == (
        "Good luck! Santa Claus will know where you are, no worries, he will "
        "use his magic."
    )
