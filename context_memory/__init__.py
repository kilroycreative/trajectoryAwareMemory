"""Trajectory-aware context infrastructure for fixed-context-window LLMs."""

from context_memory.store import Segment, InMemorySegmentStore, GraphSegmentStore
from context_memory.trajectory import TrajectoryState, LastKTrajectory
from context_memory.relevance import RelevanceScorer, KeywordRelevanceScorer
from context_memory.selection import ContextSelector
from context_memory.retrieval import QueryRetrieval
from context_memory.orchestrator import build_context, BuildContextResult

__all__ = [
    "Segment",
    "InMemorySegmentStore",
    "GraphSegmentStore",
    "TrajectoryState",
    "LastKTrajectory",
    "RelevanceScorer",
    "KeywordRelevanceScorer",
    "ContextSelector",
    "QueryRetrieval",
    "build_context",
    "BuildContextResult",
]
