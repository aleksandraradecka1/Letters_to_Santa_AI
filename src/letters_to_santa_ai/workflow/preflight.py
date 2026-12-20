"""Validate and normalise one letter before any external service is called."""

import logging

from letters_to_santa_ai.config import NoticesConfig, SafetyConfig
from letters_to_santa_ai.schemas import LetterDraft, LetterState
from letters_to_santa_ai.workflow.image_preflight import (
    ImageRejectionReason,
    LetterImageProcessor,
    LetterImageRejected,
)

LOGGER = logging.getLogger(__name__)


class InputPreflight:
    """Apply the input rules and build the starting state of one letter."""

    def __init__(self, safety: SafetyConfig, notices: NoticesConfig) -> None:
        """Keep the limits and notices that govern letter input."""
        self._safety = safety
        self._notices = notices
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
                rejection_message=self._notices.letter_too_long.format(
                    max_characters=self._safety.max_text_characters_per_letter
                ),
            )
        if len(draft.images) > self._safety.max_images_per_letter:
            LOGGER.warning(
                "Set aside a letter with %d images; the limit is %d.",
                len(draft.images),
                self._safety.max_images_per_letter,
            )
            return LetterState(
                raw_input=draft.text,
                rejection_message=self._notices.too_many_images,
            )
        if draft.images:
            try:
                image = self._image_processor.process(draft.images[0])
            except LetterImageRejected as rejection:
                return self._reject_image(draft.text, rejection.reason)
            return LetterState(raw_input=draft.text, image=image)
        return LetterState(raw_input=draft.text)

    def _reject_image(
        self, text: str, reason: ImageRejectionReason
    ) -> LetterState:
        """Build the rejected state for an unusable letter image."""
        reason_text = self._notices.image_reasons[reason.value]
        LOGGER.warning("Set aside a letter with an unusable image (%s).", reason_text)
        return LetterState(
            raw_input=text,
            rejection_message=self._notices.image_rejected.format(
                reason=reason_text
            ),
        )
