"""Graph-backed segment store: nodes = segments, edges = reply_to, next, same_topic."""

from collections import deque
from typing import Optional, Sequence

from context_memory.store import Segment, InMemorySegmentStore


class GraphSegmentStore(InMemorySegmentStore):
    """
    Segment store with a graph layer. Implements SegmentStore and adds
    get_subgraph(node_ids, max_hops) and query_subgraph(query_message, limit).
    """

    def __init__(self) -> None:
        super().__init__()
        # (from_id, edge_type, to_id)
        self._edges: list[tuple[str, str, str]] = []

    def add(self, segment: Segment) -> None:
        prev_id = self._order[-1] if self._order else None
        super().add(segment)
        if prev_id is not None:
            self._edges.append((prev_id, "next", segment.id))

    def add_edge(self, from_id: str, edge_type: str, to_id: str) -> None:
        """Add an explicit edge (e.g. reply_to, same_topic)."""
        if self.get(from_id) is None or self.get(to_id) is None:
            raise ValueError("Both endpoints must exist")
        self._edges.append((from_id, edge_type, to_id))

    def _neighbors(self, segment_id: str, direction: str = "both") -> list[str]:
        """Get neighbor ids: both directions by default."""
        out: list[str] = []
        for a, _, b in self._edges:
            if direction == "both":
                if a == segment_id:
                    out.append(b)
                if b == segment_id:
                    out.append(a)
            elif direction == "out":
                if a == segment_id:
                    out.append(b)
            elif direction == "in":
                if b == segment_id:
                    out.append(a)
        return out

    def get_subgraph(
        self,
        node_ids: Sequence[str],
        max_hops: int = 1,
    ) -> Sequence[Segment]:
        """Return segments for node_ids and their neighbors within max_hops (BFS)."""
        if not node_ids:
            return []
        seen: set[str] = set()
        queue: deque[tuple[str, int]] = deque((nid, 0) for nid in node_ids)
        while queue:
            nid, hop = queue.popleft()
            if nid in seen:
                continue
            seg = self.get(nid)
            if seg is None:
                continue
            seen.add(nid)
            if hop < max_hops:
                for neighbor in self._neighbors(nid):
                    if neighbor not in seen:
                        queue.append((neighbor, hop + 1))
        # Return in store order
        return [self._segments[oid] for oid in self._order if oid in seen]

    def get_connected_component(
        self,
        start_id: str,
        max_hops: int = 2,
    ) -> Sequence[Segment]:
        """BFS from start_id; return all segments in the connected component (up to max_hops)."""
        return self.get_subgraph([start_id], max_hops=max_hops)

    def query_subgraph(
        self,
        query_message: str,
        limit: int = 5,
        max_hops: int = 2,
    ) -> Sequence[Sequence[Segment]]:
        """
        Return connected subgraphs matching the query. Each subgraph is a list of segments
        (e.g. full thread). Uses query() for seeds, then expands each seed to its component.
        """
        seeds = self.query(query_message, limit=limit)
        if not seeds:
            return []
        seen: set[str] = set()
        subgraphs: list[Sequence[Segment]] = []
        for seg in seeds:
            if seg.id in seen:
                continue
            component = self.get_connected_component(seg.id, max_hops=max_hops)
            subgraphs.append(component)
            for s in component:
                seen.add(s.id)
        return subgraphs
