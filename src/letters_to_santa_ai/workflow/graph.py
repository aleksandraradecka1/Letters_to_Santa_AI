"""Run the per-letter workflow as one compiled LangGraph graph."""

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from langgraph.graph import END, START, StateGraph

from letters_to_santa_ai.schemas import LetterState

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class StageSpec:
    """Name one per-letter stage and the notice to show when it fails."""

    name: str
    run: Callable[[LetterState], LetterState]
    fallback_notice: str | None = None


class GuardedStage:
    """Run one stage and keep its earlier results when it fails unexpectedly."""

    def __init__(self, spec: StageSpec) -> None:
        """Store the stage specification."""
        self._spec = spec

    def __call__(self, state: LetterState) -> dict[str, object]:
        """Run the stage, guarding a failure, and dump the resulting state."""
        try:
            advanced = self._spec.run(state)
        except Exception:
            LOGGER.exception(
                "The %s step of a letter failed unexpectedly; keeping earlier results.",
                self._spec.name,
            )
            advanced = self._keep_earlier_results(state)
        return advanced.model_dump()

    def _keep_earlier_results(self, state: LetterState) -> LetterState:
        """Keep the letter, stamping the stage's notice when it is not already rejected."""
        notice = self._spec.fallback_notice
        if notice is not None and state.rejection_message is None:
            return state.model_copy(update={"rejection_message": notice})
        return state


class LetterGraph:
    """Compile the per-letter stages into a graph over the typed letter state."""

    def __init__(self, stages: Sequence[StageSpec]) -> None:
        """Wire the stages in order and compile the graph."""
        ordered = tuple(stages)
        builder = StateGraph(LetterState)
        for spec in ordered:
            builder.add_node(spec.name, GuardedStage(spec))
        builder.add_edge(START, ordered[0].name)
        for current, following in zip(ordered, ordered[1:]):
            builder.add_edge(current.name, following.name)
        builder.add_edge(ordered[-1].name, END)
        self._graph = builder.compile()

    def invoke(self, state: LetterState) -> LetterState:
        """Run one letter through every stage and return its final state."""
        final = self._graph.invoke(state.model_dump())
        return LetterState.model_validate(final)
