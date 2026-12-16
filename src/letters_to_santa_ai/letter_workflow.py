"""LangGraph letter-processing workflow for Letters to Santa AI.

Handles:
- Santa-check rejection path (emotional wishes without physical toys)
- Multimodal extraction into Pydantic models
- Per-toy product search fan-out
- Geocoding and routing
- Result assembly and no-address fallback behaviour
"""

from __future__ import annotations

import logging
from typing import Optional

from pydantic import BaseModel, Field

LOGGER = logging.getLogger(__name__)


class ToyExtraction(BaseModel):
    """A toy extracted from a child's letter."""

    name: str = Field(description="Toy description as written by the child")
    quantity: Optional[int] = Field(
        default=None, description="Optional quantity mentioned"
    )


class GeoCoord(BaseModel):
    """Geocoded coordinates."""

    latitude: float = Field(description="Geocoded latitude")
    longitude: float = Field(description="Geocoded longitude")


class LetterState(BaseModel):
    """Typed state for the LangGraph letter-processing workflow."""

    raw_input: str = Field(
        description="Raw letter text or image description"
    )
    is_letter_to_santa: bool = Field(
        default=False,
        description="Whether the input is a letter to Santa Claus written by a child",
    )
    toys: list[ToyExtraction] = Field(
        default_factory=list,
        description="Extracted toy requests",
    )
    address: str | None = Field(
        default=None, description="Extracted delivery address"
    )
    rejection_message: str | None = Field(
        default=None,
        description="Message for emotional wishes without toys",
    )
    product_matches: list[dict] = Field(
        default_factory=list,
        description="Product matches for extracted toys",
    )
    geocoded_address: GeoCoord | None = Field(
        default=None, description="Resolved coordinates"
    )
    route_geometry: dict | None = Field(
        default=None, description="Route map geometry"
    )
    ui_progress: str = Field(
        default="", description="Progress status for UI streaming"
    )


LetterState.model_rebuild()  # noqa: E999


def _is_santa_greeting(text: str) -> bool:
    """Check if the letter text starts with a Santa greeting.

    Looks for common patterns like 'Dear Santa', 'Dear Father Christmas', etc.
    """
    lowered = text.lower().strip()
    santa_starts = [
        "dear santa",
        "dear father christmas",
        "hello santa",
        "hello father christmas",
    ]
    return any(lowered.startswith(pattern) for pattern in santa_starts)


def _extract_toys_and_address(
    raw: str,
) -> tuple[list[ToyExtraction], Optional[str]]:
    """Extract toy mentions and address from raw letter text.

    In a full implementation this would use multimodal AI (vision + LLM).
    For now returns empty results so the pipeline can be wired up.
    """
    # TODO: Replace with actual extraction logic (e.g. OpenRouter vision model)
    # For now, detect some common toy keywords as a minimal stub
    toys: list[ToyExtraction] = []
    raw_lower = raw.lower()
    toy_keywords = [
        "train", "ball", "doll", "car", "plane", "lego", "game",
        " teddy", "bear", "robot", "dollhouse", "puzzle",
    ]
    found = [kw for kw in toy_keywords if kw in raw_lower]
    if found:
        for name in found:
            toys.append(ToyExtraction(name=name))
    address: Optional[str] = None
    # Very naive address detection: look for common address patterns
    if any(word in raw_lower for word in ["street", "avenue", "road", " boulevard",
                                          "drive", "way", " lane"]):
        # Extract the sentence that looks like an address
        for line in raw.split("."):
            line = line.strip()
            if any(word in line.lower() for word in ["street", "avenue", "road"]):
                address = line
                break
    return toys, address


def rejection_path(state: LetterState) -> LetterState:
    """Determine if the letter is a rejection-worthy emotional wish.

    If the letter is to Santa Claus but contains no physical toy requests
    (only emotional wishes like 'I wish my parents were better'), set a
    friendly rejection message. Otherwise, proceed normally.

    Decision logic:
    - If no toys extracted AND letter has Santa greeting → rejection message
    - If no toys extracted AND letter has NO Santa greeting → halt with
      "Please provide a letter to Santa Clause"
    - If toys extracted → proceed normally regardless of emotional content
    """
    if not state.toys:
        if _is_santa_greeting(state.raw_input):
            # Letter is to Santa with no toys → emotional wish, set rejection
            LOGGER.info(
                "Letter identified as Santa greeting with no toys; setting rejection message"
            )
            state = state.model_copy(
                update={
                    "is_letter_to_santa": True,
                    "rejection_message": "Good luck! Santa Claus see you message and will do his magic",
                }
            )
        else:
            # Letter has no toys and no Santa greeting → halt processing
            LOGGER.info(
                "Letter has no toys and no Santa greeting; halting processing"
            )
            # Set a flag or raise to halt; for now set state indicating rejection
            state = state.model_copy(
                update={
                    "is_letter_to_santa": False,
                    "rejection_message": "Please provide a letter to Santa Clause",
                }
            )
    else:
        # Toys were extracted — proceed regardless of emotional content
        LOGGER.info(
            f"Toys extracted ({len(state.toys)}); proceeding without rejection"
        )
        state = state.model_copy(
            update={"is_letter_to_santa": True, "rejection_message": None}
        )
    return state


def no_address_fanout(state: LetterState) -> LetterState:
    """Handle the case where no delivery address was extracted.

    When no address is present, skip route computation and map output,
    but still render the shopping list with a friendly message.
    """
    if not state.address:
        LOGGER.info("No address extracted; skipping route computation")
        state = state.model_copy(
            update={
                "geocoded_address": None,
                "route_geometry": None,
                "ui_progress": "No address provided.",
            }
        )
    else:
        LOGGER.info(f"Address found: {state.address}; proceeding with geocoding")
    return state


def assemble_result(state: LetterState) -> dict:
    """Assemble the final result dict for UI rendering.

    Returns a dict with all the fields the Streamlit UI needs,
    including rejection messages and no-address notices.
    """
    # If rejection message is set, that's the display notice
    if state.rejection_message:
        display_notice = state.rejection_message
    elif state.is_letter_to_santa and not state.address:
        # Santa letter with no address → "Santa will know" message
        display_notice = "Santa Claus will know where you are, no worries, he will use his magic."
    elif not state.toys and not state.rejection_message:
        # No toys, no rejection → no special notice
        display_notice = None
    else:
        display_notice = None

    return {
        "is_letter_to_santa": state.is_letter_to_santa,
        "toys": state.toys,
        "address": state.address,
        "rejection_message": state.rejection_message,
        "product_matches": state.product_matches,
        "geocoded_address": state.geocoded_address,
        "route_geometry": state.route_geometry,
        "ui_progress": state.ui_progress,
        "display_notice": display_notice,
    }