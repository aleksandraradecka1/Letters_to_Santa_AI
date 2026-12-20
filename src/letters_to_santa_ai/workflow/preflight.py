"""Validate and normalise one letter before any external service is called."""

import logging
from dataclasses import dataclass

from letters_to_santa_ai.config import MessagesConfig, SafetyConfig
from letters_to_santa_ai.schemas import LetterState
from letters_to_santa_ai.workflow.image_preflight import (
    ImageRejection,
    LetterImageProcessor,
    LetterImageRejected,
)

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class LetterDraft:
    """Hold one letter exactly as the visitor entered it."""

    text: str = ""
    images: tuple[bytes, ...] = ()


class InputPreflight:
    """Apply the input rules and build the starting state of one letter."""

    def __init__(self, safety: SafetyConfig, messages: MessagesConfig) -> None:
        """Keep the limits and notices that govern letter input."""
        self._safety = safety
        self._messages = messages
        self._image_processor = LetterImageProcessor(safety)

    def prepare(self, draft: LetterDraft) -> LetterState:
        """Return the starting state, or a rejection when a rule is broken."""
        if len(draft.text) > self._safety.max_text_characters_per_letter:
            LOGGER.warning(
                "Set aside a letter with %d characters; the limit is %d.",
                len(draft.text),
                self._safety.max_text_characters_per_letter,
            )
            return LetterState(
                raw_input=draft.text,
                rejection_message=self._messages.letter_too_long.format(
                    max_characters=self._safety.max_text_characters_per_letter
                ),
            )
        if len(draft.images) > 1:
            LOGGER.warning(
                "Set aside a letter with %d images; only one is allowed.",
                len(draft.images),
            )
            return LetterState(
                raw_input=draft.text,
                rejection_message=self._messages.too_many_images,
            )
        if draft.images:
            try:
                image = self._image_processor.process(draft.images[0])
            except LetterImageRejected as rejection:
                return self._reject_image(draft.text, rejection.reason)
            return LetterState(raw_input=draft.text, image=image)
        return LetterState(raw_input=draft.text)

    def _reject_image(self, text: str, reason: ImageRejection) -> LetterState:
        """Build the rejected state for an unusable letter image."""
        reason_text = self._messages.image_reasons[reason.value]
        LOGGER.warning(
            "Set aside a letter with an unusable image (%s).", reason.value
        )
        return LetterState(
            raw_input=text,
            rejection_message=self._messages.image_rejected.format(
                reason=reason_text
            ),
        )
