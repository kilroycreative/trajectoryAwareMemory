"""Relevance scoring: score or rank segments by relevance to trajectory and current message."""

from abc import ABC, abstractmethod
from typing import Sequence

from context_memory.store import Segment


# Opaque type from TrajectoryState.current()
TrajectoryRepresentation = object


class RelevanceScorer(ABC):
    """Scores or ranks segments by relevance to trajectory and current message."""

    @abstractmethod
    def score(
        self,
        segment: Segment,
        trajectory: TrajectoryRepresentation,
        current_message: str,
    ) -> float:
        """Return a relevance score (higher = more relevant)."""
        ...

    def rank(
        self,
        segments: Sequence[Segment],
        trajectory: TrajectoryRepresentation,
        current_message: str,
    ) -> Sequence[Segment]:
        """Return segments ordered by relevance (descending)."""
        scored = [
            (self.score(seg, trajectory, current_message), seg) for seg in segments
        ]
        scored.sort(key=lambda x: (-x[0], x[1].id))
        return [seg for _, seg in scored]


class KeywordRelevanceScorer(RelevanceScorer):
    """Relevance by keyword overlap with trajectory + current message."""

    def score(
        self,
        segment: Segment,
        trajectory: TrajectoryRepresentation,
        current_message: str,
    ) -> float:
        combined = f"{trajectory} {current_message}".lower()
        combined_words = set(w for w in combined.split() if len(w) > 1)
        seg_words = set(segment.text.lower().split())
        if not combined_words:
            return 0.0
        overlap = len(combined_words & seg_words) / len(combined_words)
        # Slight recency boost if segment has timestamp (not required)
        return min(1.0, overlap + 0.01) if overlap > 0 else 0.0
