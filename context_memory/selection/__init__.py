"""Context selection: choose segments up to token budget by relevance."""

from typing import TYPE_CHECKING, Sequence, Tuple

from context_memory.store import Segment

if TYPE_CHECKING:
    from context_memory.store import SegmentStore
    from context_memory.relevance import RelevanceScorer


def token_count(text: str) -> int:
    """Heuristic token count: chars / 4. Replace with real tokenizer if needed."""
    return max(1, len(text) // 4)


def segment_tokens(segment: Segment) -> int:
    """Token count for a segment."""
    return token_count(segment.text)


class ContextSelector:
    """Selects segments for context: relevance-ordered, capped at budget_tokens."""

    def __init__(self, scorer: "RelevanceScorer") -> None:
        self.scorer = scorer

    def select(
        self,
        store: "SegmentStore",
        trajectory: object,
        current_message: str,
        budget_tokens: int,
        *,
        expand_subgraph: bool = False,
        max_hops: int = 1,
    ) -> Tuple[Sequence[Segment], int]:
        """Return (ordered segments, total_tokens). If expand_subgraph and store has get_subgraph, expand each selected segment to its thread."""
        segments = list(store.list())
        if not segments:
            return (), 0
        ranked = self.scorer.rank(segments, trajectory, current_message)
        if expand_subgraph and hasattr(store, "get_subgraph") and callable(getattr(store, "get_subgraph")):
            # Expand each ranked segment to its subgraph; union by order of first appearance (seed order)
            selected: list[Segment] = []
            seen: set[str] = set()
            for seg in ranked:
                component = store.get_subgraph([seg.id], max_hops=max_hops)
                for s in component:
                    if s.id not in seen:
                        seen.add(s.id)
                        selected.append(s)
            # Apply budget: take from front
            total = 0
            result: list[Segment] = []
            for seg in selected:
                n = segment_tokens(seg)
                if total + n <= budget_tokens:
                    result.append(seg)
                    total += n
                else:
                    break
            return (result, total)
        selected = []
        total = 0
        for seg in ranked:
            n = segment_tokens(seg)
            if total + n <= budget_tokens:
                selected.append(seg)
                total += n
            else:
                break
        return (selected, total)
