"""Trajectory state: maintains current conversational trajectory."""

from abc import ABC, abstractmethod
from typing import Any, List


# Opaque representation used by RelevanceScorer
TrajectoryRepresentation = Any


class TrajectoryState(ABC):
    """Maintains current conversational trajectory (focus, scope, recent decisions)."""

    @abstractmethod
    def update(self, history_segment_or_message: str) -> None:
        """Update trajectory from a new segment or message."""
        ...

    @abstractmethod
    def current(self) -> TrajectoryRepresentation:
        """Return the representation used by RelevanceScorer."""
        ...


class LastKTrajectory(TrajectoryState):
    """Trajectory = last K messages (or single last message)."""

    def __init__(self, k: int = 5) -> None:
        self.k = k
        self._buffer: List[str] = []

    def update(self, history_segment_or_message: str) -> None:
        self._buffer.append(history_segment_or_message.strip())
        if len(self._buffer) > self.k:
            self._buffer.pop(0)

    def current(self) -> TrajectoryRepresentation:
        """Return concatenated last K messages for scoring."""
        return " ".join(self._buffer) if self._buffer else ""
