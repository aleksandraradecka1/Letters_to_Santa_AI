"""Assemble a submission result and fan out the no-address path."""

import logging
from collections.abc import Sequence
from dataclasses import dataclass

from letters_to_santa_ai.config import NoticesConfig
from letters_to_santa_ai.schemas import GeoCoord, LetterState
from letters_to_santa_ai.workflow.route import RouteNode, RouteResult

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class SubmissionResult:
    """Carry the assembled letters, base, route, and notices of a submission."""

    letters: tuple[LetterState, ...]
    base: GeoCoord
    route: RouteResult | None
    notices: tuple[str, ...]


class AssembleNode:
    """Assemble a submission and skip the route when no address was geocoded."""

    def __init__(self, route_node: RouteNode, notices: NoticesConfig) -> None:
        """Store the route node and the notice templates."""
        self._route_node = route_node
        self._notices = notices

    def __call__(
        self,
        letters: Sequence[LetterState],
        base: GeoCoord,
        notices: Sequence[str] = (),
    ) -> SubmissionResult:
        """Collect the geocoded stops, route them, and note a missing address."""
        collected = tuple(letters)
        stops = tuple(
            letter.geocoded_address
            for letter in collected
            if letter.geocoded_address is not None
        )
        route = self._route_node(base, stops) if stops else None
        result_notices = list(notices)
        if route is None:
            result_notices.append(self._notices.no_address)
        LOGGER.info(
            "Assembled a submission of %d letters, route mode: %s.",
            len(collected),
            route.mode.value if route else "none",
        )
        return SubmissionResult(
            letters=collected,
            base=base,
            route=route,
            notices=tuple(result_notices),
        )
