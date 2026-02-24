"""Orchestrator: build_context entry point."""

from dataclasses import dataclass
from typing import Optional, Sequence

from context_memory.store import Segment, SegmentStore
from context_memory.trajectory import TrajectoryState
from context_memory.relevance import RelevanceScorer
from context_memory.selection import ContextSelector
from context_memory.retrieval import QueryRetrieval
from context_memory.selection import token_count, segment_tokens


@dataclass
class BuildContextResult:
    """Result of build_context: segments to send and total token count."""

    segments: Sequence[Segment]
    total_tokens: int
    trajectory: Optional[TrajectoryState] = None

    def serialized_context(self, sep: str = "\n\n") -> str:
        """Return context as a single string for the model."""
        return sep.join(seg.text for seg in self.segments)


def build_context(
    store: SegmentStore,
    trajectory: TrajectoryState,
    current_message: str,
    budget_tokens: int,
    *,
    use_query_retrieval: bool = True,
    use_graph: bool = False,
    scorer: Optional[RelevanceScorer] = None,
    query_retrieval_limit: int = 10,
    expand_subgraph_max_hops: int = 1,
) -> BuildContextResult:
    """
    Build context for this turn: trajectory-based selection + optional query retrieval, capped at budget.
    When use_graph=True and store supports get_subgraph/query_subgraph, selection and retrieval are graph-aware.
    """
    # Update trajectory from current message
    trajectory.update(current_message)
    traj_repr = trajectory.current()

    # Scorer and selector
    if scorer is None:
        from context_memory.relevance import KeywordRelevanceScorer
        scorer = KeywordRelevanceScorer()
    selector = ContextSelector(scorer)

    # Trajectory-based selection (optionally expand to subgraph)
    expand = use_graph and hasattr(store, "get_subgraph")
    selected, total_tokens = selector.select(
        store, traj_repr, current_message, budget_tokens,
        expand_subgraph=expand,
        max_hops=expand_subgraph_max_hops,
    )
    selected_ids = {s.id for s in selected}
    ordered: list[Segment] = list(selected)

    # Query-driven retrieval (optionally use query_subgraph for full threads)
    if use_query_retrieval and current_message.strip():
        retriever = QueryRetrieval(limit=query_retrieval_limit, use_subgraph=use_graph)
        retrieved = retriever.retrieve(store, current_message, limit=query_retrieval_limit)
        for seg in retrieved:
            if seg.id in selected_ids:
                continue
            n = segment_tokens(seg)
            if total_tokens + n <= budget_tokens:
                ordered.append(seg)
                selected_ids.add(seg.id)
                total_tokens += n

    # If over budget (shouldn't happen with greedy select + merge cap), truncate from end (lowest priority)
    while total_tokens > budget_tokens and ordered:
        last = ordered.pop()
        total_tokens -= segment_tokens(last)

    return BuildContextResult(
        segments=ordered,
        total_tokens=total_tokens,
        trajectory=trajectory,
    )
