"""Test the extract node's state mapping and failure fallback."""

from letters_to_santa_ai.clients.extraction import (
    ExtractionFailed,
    ExtractionFailureReason,
    ExtractionOutcome,
)
from letters_to_santa_ai.config import AppConfig, ConfigLoader
from letters_to_santa_ai.schemas import (
    ExtractionResult,
    LetterImage,
    LetterState,
    ToyExtraction,
)
from letters_to_santa_ai.workflow.extract import ExtractNode


class FakeClient:
    """Return one scripted outcome or raise one scripted failure."""

    def __init__(
        self,
        outcome: ExtractionOutcome | None = None,
        failure: ExtractionFailed | None = None,
    ) -> None:
        """Store the scripted outcome or failure and an empty call log."""
        self._outcome = outcome
        self._failure = failure
        self.calls: list[tuple[str, LetterImage | None]] = []

    def extract(
        self, letter_text: str, image: LetterImage | None
    ) -> ExtractionOutcome:
        """Record the call and return the outcome or raise the failure."""
        self.calls.append((letter_text, image))
        if self._failure is not None:
            raise self._failure
        assert self._outcome is not None
        return self._outcome


def _config() -> AppConfig:
    """Load the repository configuration once per test."""
    return ConfigLoader().load()


def _outcome(result: ExtractionResult) -> ExtractionOutcome:
    """Wrap an extraction result in an outcome for the fake client."""
    return ExtractionOutcome(result=result, model="openai/gpt-6-luna", spent_usd=0.001)


def _node(
    client: FakeClient, config: AppConfig
) -> ExtractNode:
    """Build an extract node over a fake client and the real notices."""
    return ExtractNode(client, config.notices)


def test_rejected_letter_is_returned_untouched() -> None:
    """Leave a previously rejected letter unchanged and skip extraction."""
    config = _config()
    client = FakeClient(
        outcome=_outcome(
            ExtractionResult(
                is_letter_to_santa=True, child_name="", toys=[], address=None
            )
        )
    )
    state = LetterState(raw_input="too long", rejection_message="rejected")
    result = _node(client, config)(state)
    assert result == state
    assert client.calls == []


def test_successful_extraction_fills_state() -> None:
    """Map a validated extraction onto the letter state."""
    config = _config()
    extraction = ExtractionResult(
        is_letter_to_santa=True,
        child_name="Joonas",
        toys=[ToyExtraction(name="a storybook", quantity=2)],
        address="Kluuvisi, Rovaniemi, Finland",
    )
    result = _node(FakeClient(outcome=_outcome(extraction)), config)(
        LetterState(raw_input="a letter")
    )
    assert result.is_letter_to_santa is True
    assert result.child_name == "Joonas"
    assert result.toys == [ToyExtraction(name="a storybook", quantity=2)]
    assert result.address == "Kluuvisi, Rovaniemi, Finland"
    assert result.rejection_message is None


def test_blank_child_name_keeps_the_default() -> None:
    """Keep the state's default name when extraction returns a blank one."""
    config = _config()
    extraction = ExtractionResult(
        is_letter_to_santa=True, child_name="   ", toys=[], address=None
    )
    result = _node(FakeClient(outcome=_outcome(extraction)), config)(
        LetterState(raw_input="a letter")
    )
    assert result.child_name == "Santa's Fun"


def test_blank_address_becomes_none() -> None:
    """Treat a blank extracted address as no address."""
    config = _config()
    extraction = ExtractionResult(
        is_letter_to_santa=True, child_name="Joonas", toys=[], address="   "
    )
    result = _node(FakeClient(outcome=_outcome(extraction)), config)(
        LetterState(raw_input="a letter")
    )
    assert result.address is None


def test_maps_the_geocoding_address() -> None:
    """Keep the verbatim address and map the map-search address separately."""
    config = _config()
    extraction = ExtractionResult(
        is_letter_to_santa=True,
        child_name="Joonas",
        toys=[],
        address="I live at Rovakatu 1 in Rovaniemi, Finland",
        geocoding_address="Rovakatu 1, Rovaniemi, Finland",
    )
    result = _node(FakeClient(outcome=_outcome(extraction)), config)(
        LetterState(raw_input="a letter")
    )
    assert result.address == "I live at Rovakatu 1 in Rovaniemi, Finland"
    assert result.geocoding_address == "Rovakatu 1, Rovaniemi, Finland"


def test_blank_geocoding_address_becomes_none() -> None:
    """Treat a blank map-search address as no geocoding address."""
    config = _config()
    extraction = ExtractionResult(
        is_letter_to_santa=True,
        child_name="Joonas",
        toys=[],
        address="Rovaniemi, Finland",
        geocoding_address="   ",
    )
    result = _node(FakeClient(outcome=_outcome(extraction)), config)(
        LetterState(raw_input="a letter")
    )
    assert result.geocoding_address is None


def test_failure_sets_the_fallback_notice_without_fabricating() -> None:
    """Show the fallback notice and leave toys and address empty on failure."""
    config = _config()
    failure = ExtractionFailed(ExtractionFailureReason.VALIDATION_FAILURE)
    result = _node(FakeClient(failure=failure), config)(
        LetterState(raw_input="a secret letter")
    )
    assert result.rejection_message == config.notices.extraction_failed
    assert result.toys == []
    assert result.address is None
