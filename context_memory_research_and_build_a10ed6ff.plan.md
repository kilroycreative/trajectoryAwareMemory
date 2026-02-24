---
name: Context Memory Research and Build
overview: A phased plan to research, specify, and build trajectory-aware context infrastructure (segment store, relevance scoring, 1M selector, optional context graph) as a standalone library for benchmarking and open-source use, with OpenClaw as a primary integration target.
todos: []
isProject: false
---

# Research and Build Plan: Trajectory-Aware Context Infrastructure

## Target outcome (recap)

- **Standalone library/service**: benchmarkable, open-source, usable by OpenClaw and other clients (e.g. labs).
- **First deliverable**: Research + design spec + **minimal scaffold** (interfaces + 1–2 stubbed or partial modules) so the design is testable and we can grow into an MVP without overbuilding.

---

## Phase 0: Research and design spec (no code required)

**Goal:** Lock in definitions, risks, and interfaces so the scaffold and MVP have a single source of truth.

**1. Literature and prior art**

- **Relevance / trajectory:** How existing systems model “current focus” or “scope” (dialogue state, task trackers). No need to invent trajectory from zero.
- **Segment stores and retrieval:** RETRO, REALM, CCM, ZSMerge, C-DIC — what’s the minimal store API (write segment, query by embedding/keywords, get by id)? What’s already open-source (e.g. `snu-mllab/Context-Memory`, ZSMerge)?
- **Context graphs:** GraphReader, “Context Graph” (arxiv 2406.11160) — node/edge schema and how retrieval becomes “subgraph” instead of “top-k chunks.”
- **Benchmarks:** What exists for long-context dialogue or “recall of earlier irrelevant content” (e.g. LV-Eval, multi-turn QA, custom “trajectory shift” evals)? Document 1–2 we can run against.

**Deliverable:** Short **research note** (markdown): assumptions, 5–10 key citations, open questions, and a **design spec** section (see below).

**2. Design spec (in the same doc or separate)**

- **Data model:** Segment (id, text, timestamp, optional metadata). Graph extension: Node = segment or derived entity; Edge = reply_to, same_topic, etc. Optional schema for trajectory (e.g. “current_topic_ids”, “scope”).
- **Component contracts (interfaces only):**
  - **SegmentStore:** `add(segment)`, `get(id)`, `list()` or `iter()`, optional `query(embedding_or_keywords, limit)`.
  - **TrajectoryState:** `update(history_segment_or_message)` → new trajectory; `current()` → representation used by relevance.
  - **RelevanceScorer:** `score(segment, trajectory, current_message)` or `rank(segments, trajectory, current_message)`.
  - **ContextSelector:** `select(store, trajectory, current_message, budget_tokens)` → ordered list of segments (or subgraphs) and total token count.
  - **Retrieval (query-driven):** `retrieve(store, query_message, limit)` → segments (or subgraphs) to merge into context when user asks about “previous” content.
- **Invariants:** (1) Relevance ordering; (2) no irrelevant inclusion when relevant exists; (3) lossiness only when relevant content > 1M; (4) full history in store, never deleted for irrelevance.
- **1M budget:** How system prompt + trajectory + selected context + current message are counted and capped (e.g. reserve N tokens for system + message; budget_tokens = 1M - N).

**Deliverable:** Design spec as a section in the research note or a separate `docs/DESIGN.md`, with the above contracts and invariants.

---

## Phase 1: Repo scaffold and minimal implementations

**Goal:** A repo that (a) embodies the design spec and (b) can run a tiny end-to-end path (e.g. “add segments → set trajectory → select context”) so we can benchmark and extend.

**1. Repo layout (suggestion)**

- `docs/` — research note + design spec.
- `src/` (or `context_memory/`) — library code.
  - `store/` — SegmentStore (in-memory first; interface allows swap to DB or vector store later).
  - `trajectory/` — TrajectoryState (simple implementation: last N messages or keyword/topic extraction; interface allows richer later).
  - `relevance/` — RelevanceScorer (e.g. embedding similarity to “trajectory + current message” or keyword match; interface allows learned/graph-aware later).
  - `selection/` — ContextSelector (greedy by relevance score until budget_tokens; no graph yet).
  - `retrieval/` — QueryRetrieval (same store, query by current message; merge with selector output).
- `tests/` — unit tests for store, selector, and one integration test: add segments, set trajectory, select, assert ordering and budget.
- `benchmarks/` or `eval/` — placeholder for running LV-Eval or custom “trajectory shift” scenarios later.
- `README.md`, `pyproject.toml` or `requirements.txt` (if Python), and a minimal “usage” example that wires store → trajectory → relevance → selector.

**2. Implementations to scaffold (minimal)**

- **SegmentStore:** In-memory list/dict; optional `query` that does keyword or embedding search (embedding can be stub that returns random scores for now, or use a tiny model).
- **TrajectoryState:** Trivial: “current trajectory” = last user message or last K messages; API is `update(msg)`, `current()`.
- **RelevanceScorer:** Score segment by embedding similarity to `concat(trajectory, current_message)` or by keyword overlap; interface takes `(segment, trajectory, current_message)`.
- **ContextSelector:** Given store (or list of segments), trajectory, current_message, budget_tokens: call RelevanceScorer for each segment, sort by score, take from top until token count ≤ budget; return ordered list.
- **QueryRetrieval:** `retrieve(store, query_message, limit)` → top segments by similarity or keyword to query_message; used by orchestrator to add to context when “user asks about something past.”

**3. Orchestrator (thin)**

- One function or class: `build_context(store, trajectory, current_message, budget_tokens, use_query_retrieval=True)`.
  - Update trajectory from current_message (or from last turn).
  - Run ContextSelector(store, trajectory, current_message, budget_tokens).
  - If use_query_retrieval, run QueryRetrieval(store, current_message, k), merge with selected context (dedupe, still cap at budget_tokens).
  - Return final ordered list of segments and total tokens (and optionally trajectory for next turn).

**4. What to stub vs implement**

- **Implement:** SegmentStore (in-memory), TrajectoryState (last message or last K), RelevanceScorer (simple similarity or keywords), ContextSelector (greedy by score), QueryRetrieval (same store, query by message), orchestrator `build_context`.
- **Stub or minimal:** Token counting (use a simple tokenizer or char/4 heuristic); embedding can be a small open model or stub for benchmarks.

**Deliverable:** Repo with docs, interfaces, minimal implementations, one integration test, and a README that describes the design and how to run the example + tests.

---

## Phase 2: Context graph (additive)

**Goal:** Add a graph layer on top of the segment store without changing the external “build context” contract; retrieval and relevance become graph-aware.

**1. Graph data model**

- Nodes: segment id (and optionally topic/entity nodes if desired).
- Edges: `reply_to`, `next`, optional `same_topic` or `mentions` (from heuristics or a small classifier).
- Store: Either same SegmentStore with an optional `GraphStore` (nodes + edges) or a `GraphSegmentStore` that implements SegmentStore and adds `get_subgraph(node_ids)`, `query_subgraph(query_message, limit)` returning connected subgraphs.

**2. Relevance and retrieval on the graph**

- **RelevanceScorer:** Optionally score by “segment + neighborhood” (e.g. aggregate score of node + edges) so that pulling one segment pulls its thread.
- **ContextSelector:** When selecting, expand selected segment ids to their subgraphs (e.g. include all reply_to/next/same_topic within K hops), then apply budget; or retrieve “subgraphs” directly and rank subgraphs.
- **QueryRetrieval:** Return subgraphs matching the query (e.g. topic “UI” → entire UI thread), not just isolated segments.

**3. Backward compatibility**

- Keep the same public API: `build_context(store, trajectory, current_message, budget_tokens)`. The `store` can be a graph-backed store that implements the same SegmentStore interface plus subgraph methods. Callers that don’t use the graph get the same behavior as Phase 1.

**Deliverable:** Graph-backed store, subgraph-aware selection and retrieval, tests that compare “flat” vs “graph” retrieval on a small synthetic dialogue (e.g. two threads; ask about the other thread and check that the full thread is returned).

---

## Phase 3: Benchmarks and tuning

**Goal:** Run against 1–2 public benchmarks and (if needed) a small “trajectory shift” eval; document results and tune relevance/retrieval so we never drop relevant content in favor of irrelevant.

**1. Benchmarks**

- **Long-context / multi-turn:** e.g. LV-Eval or similar; measure accuracy when using our selector vs full context vs baseline (e.g. last 1M tokens).
- **Trajectory shift:** Custom scenario: long conversation with two threads (e.g. API and UI); user switches to “what did we decide about the UI?” — measure whether we retrieve the UI thread and model answers correctly.

**2. Tuning**

- Relevance threshold or ranking formula (so we don’t include low-relevance segments when we have high-relevance ones).
- Query retrieval: when to merge query results with trajectory-based selection (e.g. always merge up to budget, or only when query is “recall-like”).

**Deliverable:** `benchmarks/` (or `eval/`) with scripts and a short report: benchmark names, metrics, and “trajectory shift” result; README updated with how to reproduce.

---

## Phase 4: OpenClaw integration and open-source readiness

**Goal:** Make the library easy to plug into OpenClaw and ready for open source (clear API, docs, licensing).

**1. API surface**

- Single entry point for “build context for this turn” (e.g. `build_context(...)`) that returns the ordered segments (or serialized context string) and updated trajectory.
- Configuration: budget_tokens, whether to use graph, whether to run query retrieval, density vs fluent (if we add densifier in between).

**2. OpenClaw**

- Document how OpenClaw (or any client) should call the library: e.g. persist store and trajectory across turns; each turn: append new segment(s), call `build_context`, send result to Opus (or other model), then append model response as segment. No Cursor-specific logic in the library.

**3. Open-source**

- README: problem, design, usage, benchmarks, how to run tests and evals.
- License (e.g. MIT), CONTRIBUTING if needed, and clear separation of “core library” vs “OpenClaw adapter” (adapter can live in OpenClaw repo or in this repo under `integrations/`).

**Deliverable:** Stable public API, integration doc for OpenClaw, README and license; repo ready to open source.

---

## Dependency and risk summary

- **Dependencies:** Tokenizer or token-count utility; optional embedding model (small, or stub for tests); optional vector DB if we move store beyond in-memory.
- **Risks:** Relevance scorer quality (garbage in, garbage out); trajectory representation too weak (e.g. “last message” might miss scope). Mitigation: Phase 0 design spec locks contracts so we can swap implementations; Phase 3 benchmarks validate behavior.

---

## Recommended order of work

1. **Phase 0** — Research note + design spec (including interfaces and invariants).
2. **Phase 1** — Repo scaffold + minimal store, trajectory, relevance, selector, query retrieval, orchestrator; one integration test; README.
3. **Phase 2** — Add graph store and subgraph-aware relevance/retrieval; keep same API.
4. **Phase 3** — Add benchmark scripts and small “trajectory shift” eval; tune and document.
5. **Phase 4** — Public API polish, OpenClaw integration doc, open-source prep.

This gives you a research-led, design-first path with a concrete scaffold and a clear path to an MVP, graph layer, and benchmarks without overbuilding the first deliverable.