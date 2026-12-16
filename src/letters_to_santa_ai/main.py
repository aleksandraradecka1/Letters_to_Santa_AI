"""Start the letters-to-santa-ai application."""

import logging

from letters_to_santa_ai.letter_workflow import (
    LetterState,
    rejection_path,
    no_address_fanout,
    assemble_result,
    _extract_toys_and_address,
)

LOGGER = logging.getLogger(__name__)


def main() -> None:
    """Announce that the application is ready."""
    LOGGER.info("Letters to Santa AI is ready.")


def process_letter(raw_input: str) -> dict | None:
    """Process a child's letter through the LangGraph workflow.

    Steps:
    1. Extract toys and address from the raw input
    2. Run the Santa-check rejection path
    3. Handle no-address fan-out
    4. Assemble the result for UI rendering

    Returns a dict ready for Streamlit UI display, or None if input is invalid.
    """
    LOGGER.info("Processing letter: %s...", raw_input[:60])

    # Step 1: Extract toys and address
    toys, address = _extract_toys_and_address(raw_input)

    # Build initial state
    state = LetterState(
        raw_input=raw_input,
        toys=toys,
        address=address,
    )

    # Step 2: Run rejection path (Santa-check)
    state = rejection_path(state)

    # Check if we should halt processing (invalid input)
    if state.rejection_message == "Please provide a letter to Santa Clause":
        LOGGER.info("Input halted: %s", state.rejection_message)
        return {
            "halt": True,
            "message": state.rejection_message,
            "is_letter_to_santa": state.is_letter_to_santa,
        }

    # Step 3: Handle no-address fan-out
    state = no_address_fanout(state)

    # Step 4: Assemble result for UI
    result = assemble_result(state)

    return result