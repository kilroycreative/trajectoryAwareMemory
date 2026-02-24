"""Query-driven retrieval: retrieve segments matching current user message."""

from typing import Sequence

from context_memory.store import Segment, SegmentStore


class QueryRetrieval:
    """Retrieves segments that match the query message (e.g. 'what did we decide about the UI?')."""

    def __init__(self, limit: int = 10, use_subgraph: bool = True) -> None:
        self.limit = limit
        self.use_subgraph = use_subgraph

    def retrieve(
        self,
        store: SegmentStore,
        query_message: str,
        limit: int | None = None,
    ) -> Sequence[Segment]:
        """Return segments matching query_message. If store has query_subgraph and use_subgraph, returns flattened subgraphs (full threads)."""
        k = limit if limit is not None else self.limit
        if (
            self.use_subgraph
            and hasattr(store, "query_subgraph")
            and callable(getattr(store, "query_subgraph"))
        ):
            subgraphs = store.query_subgraph(query_message, limit=k)
            out: list[Segment] = []
            seen: set[str] = set()
            for sub in subgraphs:
                for seg in sub:
                    if seg.id not in seen:
                        seen.add(seg.id)
                        out.append(seg)
            return out
        if hasattr(store, "query") and callable(store.query):
            return store.query(query_message, limit=k)
        return ()
