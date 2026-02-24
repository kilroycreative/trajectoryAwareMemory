"""Segment store interfaces and in-memory implementation."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Iterator, Optional, Sequence


@dataclass
class Segment:
    """A unit of conversation stored in the store."""

    id: str
    text: str
    timestamp: Optional[float] = None
    metadata: Optional[dict[str, Any]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.id:
            raise ValueError("Segment id must be non-empty")
        if not self.text:
            raise ValueError("Segment text must be non-empty")


class SegmentStore(ABC):
    """Persists all segments; never deletes for irrelevance."""

    @abstractmethod
    def add(self, segment: Segment) -> None:
        """Append a segment. Id must be unique."""
        ...

    @abstractmethod
    def get(self, id: str) -> Optional[Segment]:
        """Return segment by id, or None if missing."""
        ...

    @abstractmethod
    def list(self) -> Sequence[Segment]:
        """Return all segments in a defined order (e.g. by timestamp)."""
        ...

    def iter(self) -> Iterator[Segment]:
        """Iterator over all segments. Default uses list()."""
        yield from self.list()

    def query(
        self,
        query_text: str,
        limit: int = 10,
    ) -> Sequence[Segment]:
        """Return up to limit segments matching the query. Optional; default returns empty."""
        return ()


class InMemorySegmentStore(SegmentStore):
    """In-memory segment store with optional keyword-based query."""

    def __init__(self) -> None:
        self._segments: dict[str, Segment] = {}
        self._order: list[str] = []

    def add(self, segment: Segment) -> None:
        if segment.id in self._segments:
            raise ValueError(f"Segment id already exists: {segment.id}")
        self._segments[segment.id] = segment
        self._order.append(segment.id)

    def get(self, id: str) -> Optional[Segment]:
        return self._segments.get(id)

    def list(self) -> Sequence[Segment]:
        return [self._segments[oid] for oid in self._order if oid in self._segments]

    def query(self, query_text: str, limit: int = 10) -> Sequence[Segment]:
        """Return segments whose text overlaps with query words (case-insensitive)."""
        if not query_text.strip():
            return []
        query_words = set(query_text.lower().split())
        scored: list[tuple[int, Segment]] = []
        for seg in self.list():
            seg_words = set(seg.text.lower().split())
            overlap = len(query_words & seg_words)
            if overlap > 0:
                scored.append((overlap, seg))
        scored.sort(key=lambda x: (-x[0], x[1].timestamp or 0))
        return [s for _, s in scored[:limit]]


# Import graph store after base classes to avoid circular import
from context_memory.store.graph_store import GraphSegmentStore

__all__ = ["Segment", "SegmentStore", "InMemorySegmentStore", "GraphSegmentStore"]
