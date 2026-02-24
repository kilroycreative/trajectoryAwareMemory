# Design Spec: Trajectory-Aware Context Infrastructure

This document defines the data model, component contracts, invariants, and budget rules for the trajectory-aware context system. It is the single source of truth for implementation. See [TECHNICAL_CONTEXT.md](TECHNICAL_CONTEXT.md) for motivation and [RESEARCH_NOTE.md](RESEARCH_NOTE.md) for prior art.

---

## 1. Data model

### 1.1 Segment

A **segment** is a unit of conversation stored in the store.

| Field       | Type   | Required | Description                                |
|------------|--------|----------|--------------------------------------------|
| `id`       | string | yes      | Unique identifier (e.g. UUID or client-provided). |
| `text`     | string | yes      | Raw text of the segment.                   |
| `timestamp`| float or ISO8601 | optional | Creation or logical time for ordering.     |
| `metadata` | dict   | optional | Role (user/assistant/system), topic, etc.  |

Implementations may add fields (e.g. `token_count`, `embedding`); the minimum required for the contract is `id` and `text`.

### 1.2 Graph extension (Phase 2)

- **Node:** Corresponds to a segment (segment id) or optionally to a derived entity (topic, entity id). At least one node type is segment.
- **Edge:** Typed relation between nodes. Required types: `reply_to`, `next`. Optional: `same_topic`, `mentions`, or custom. Edges are directed; e.g. `(seg_2, reply_to, seg_1)`.
- **Trajectory (optional schema):** Representation of current focus. May include `current_topic_ids`, `scope` (e.g. set of segment ids or topic ids), or opaque blob (e.g. last K messages). Used by RelevanceScorer and ContextSelector.

---

## 2. Component contracts (interfaces)

The following are logical interfaces. Implementations may combine or split them; the **behavior** must satisfy the contracts.

### 2.1 SegmentStore

Persists all segments; never deletes for irrelevance.

| Method | Signature (conceptual) | Description |
|--------|------------------------|--------------|
| `add`  | `add(segment: Segment) -> None` | Append a segment. Id must be unique. |
| `get`  | `get(id: str) -> Segment \| None` | Return segment by id, or None if missing. |
| `list` | `list() -> Sequence[Segment]` or `iter() -> Iterator[Segment]` | Return all segments in a defined order (e.g. by timestamp). |
| `query`| `query(embedding_or_keywords, limit: int) -> Sequence[Segment]` | Optional. Return up to `limit` segments matching the query (e.g. by embedding similarity or keyword match). Order by relevance. |

**Invariant:** Content is only removed by explicit delete (e.g. client); never automatically dropped because it was "irrelevant" in a prior turn.

### 2.2 TrajectoryState

Maintains current conversational trajectory.

| Method   | Signature (conceptual) | Description |
|----------|------------------------|-------------|
| `update` | `update(history_segment_or_message) -> None` | Update trajectory from a new segment or message (e.g. append to sliding window, or update topic/scope). |
| `current`| `current() -> TrajectoryRepresentation` | Return the representation used by RelevanceScorer (e.g. last K messages, topic set, or opaque blob). |

Type `TrajectoryRepresentation` is implementation-defined (string, list of strings, dict, etc.).

### 2.3 RelevanceScorer

Scores or ranks segments by relevance to trajectory and current message.

| Method | Signature (conceptual) | Description |
|--------|------------------------|-------------|
| `score` | `score(segment: Segment, trajectory: TrajectoryRepresentation, current_message: str) -> float` | Return a relevance score (higher = more relevant). |
| `rank`  | `rank(segments: Sequence[Segment], trajectory: TrajectoryRepresentation, current_message: str) -> Sequence[Segment]` | Return segments ordered by relevance (descending). May be implemented as score + sort. |

Implementations may use embedding similarity, keyword overlap, or graph-aware aggregation (Phase 2).

### 2.4 ContextSelector

Selects which segments to include in context, respecting the budget and relevance ordering.

| Method | Signature (conceptual) | Description |
|--------|------------------------|-------------|
| `select` | `select(store: SegmentStore, trajectory: TrajectoryRepresentation, current_message: str, budget_tokens: int) -> Tuple[Sequence[Segment], int]` | Return (ordered list of segments, total token count). Selection must: (1) order by relevance (via RelevanceScorer), (2) take from top until `sum(token_count(s)) <= budget_tokens`, (3) never include a lower-relevance segment while excluding a higher-relevance one that would fit. |

Token count is implementation-defined (e.g. segment.text tokenized, or stored `token_count` on segment).

### 2.5 QueryRetrieval (query-driven retrieval)

Retrieves segments (or subgraphs) that match the current user message, for "user asks about previous content."

| Method | Signature (conceptual) | Description |
|--------|------------------------|-------------|
| `retrieve` | `retrieve(store: SegmentStore, query_message: str, limit: int) -> Sequence[Segment]` | Return up to `limit` segments that match `query_message` (e.g. by embedding or keyword). Order by relevance to query. In Phase 2, may return subgraphs (e.g. list of segments that form connected components). |

Used by the orchestrator to merge with trajectory-based selection so that when the user asks "what did we decide about the UI?", UI-related segments are included.

### 2.6 Orchestrator (build_context)

Single entry point for "build context for this turn."

| Function / method | Signature (conceptual) | Description |
|-------------------|------------------------|-------------|
| `build_context` | `build_context(store, trajectory, current_message, budget_tokens, use_query_retrieval=True, ...) -> BuildContextResult` | (1) Update trajectory from current_message (or from last turn). (2) Run ContextSelector(store, trajectory, current_message, budget_tokens). (3) If use_query_retrieval, run QueryRetrieval(store, current_message, k), merge with selected context (dedupe by segment id, cap total at budget_tokens). (4) If merged tokens > budget_tokens, truncate or compress only within the relevant set (lowest priority first). (5) Return final ordered segments, total tokens, and optionally updated trajectory. |

`BuildContextResult` at minimum: `(segments: Sequence[Segment], total_tokens: int)`; may include `trajectory` for next turn and `serialized_context: str` for the model.

---

## 3. Invariants

Implementations **must** preserve:

1. **Relevance ordering:** Context is ordered by relevance to the current trajectory and message. No segment with lower relevance is included when a higher-relevance segment could have been included within the budget.

2. **No irrelevant inclusion when relevant exists:** Tokens classified as irrelevant to the current trajectory and message are not included when relevant content could have been sent instead. (Relevance is defined by the RelevanceScorer; the selector uses it to order and cap.)

3. **Lossiness only when relevant content exceeds budget:** Truncation or compression is applied only when the selected (and merged) **relevant** set exceeds `budget_tokens`. The loss is applied **inside** that set (e.g. drop or compress lowest-priority segments first), not to make room for irrelevant content.

4. **Full history in store; never deleted for irrelevance:** The store retains all segments added. "Relevant" vs "irrelevant" only determines what is **sent** this turn, not what is kept.

---

## 4. Context budget (1M)

- **Total context window:** 1M tokens (or configurable; e.g. 1_000_000).
- **Reservation:** The client (or orchestrator) reserves tokens for:
  - System prompt (if any)
  - Current user message
  - Any fixed overhead (e.g. formatting)
- **Budget for history:** `budget_tokens = total_context_window - reserved_tokens`. The selector and merge step use `budget_tokens` as the cap for selected + retrieved segments.
- **Counting:** Every segment included in context is counted (e.g. by tokenizer or char/4). The sum of segment token counts (and optionally formatting tokens) must not exceed `budget_tokens` before sending to the model. If after merge the sum exceeds the budget, truncation/compression is applied only within the relevant set until within budget.

---

## 5. Phase 2 extensions (graph)

- **GraphSegmentStore:** Implements SegmentStore and adds:
  - `get_subgraph(node_ids: Sequence[str]) -> Sequence[Segment]` (or list of subgraphs)
  - `query_subgraph(query_message: str, limit: int) -> Sequence[Sequence[Segment]]` (return connected subgraphs matching the query)
- **RelevanceScorer** may score by "segment + neighborhood" (e.g. aggregate node + edge scores).
- **ContextSelector** may expand selected segment ids to their subgraphs (reply_to, next, same_topic within K hops) then apply budget.
- **QueryRetrieval** may return subgraphs (e.g. topic "UI" → entire UI thread).
- **Backward compatibility:** The public API `build_context(store, trajectory, current_message, budget_tokens)` is unchanged; the store may be graph-backed and implement the same SegmentStore interface plus subgraph methods.

---

*Design spec version: 1.0. Implementations must satisfy the contracts and invariants above.*
