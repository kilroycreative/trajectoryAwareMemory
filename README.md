# Context Memory

Trajectory-aware context infrastructure for fixed-context-window LLMs: only place segments in the context window that are semantically relevant to the active conversation flow, and avoid dropping useful information in favor of unrelated content. The library tracks semantic focus over time and selects by relevance to that focus, so the model receives only what matters for the current turn.

**Status:** Alpha. Core API stable. Benchmarks (trajectory shift, long-context), design docs, and OpenClaw integration guide included. MIT licensed; see [CONTRIBUTING.md](CONTRIBUTING.md) to run tests and evals.

## Problem

LLMs are stateless; every turn gets whatever context the client sends. Common patterns (e.g. "memory doc" before handoff) are lossy and relevance-blind. This library provides:

- **Segment store** — persist all conversation segments; never delete for irrelevance.
- **Trajectory state** — current focus/scope (e.g. last K messages).
- **Relevance scoring** — score segments by relevance to trajectory + current message.
- **Context selection** — choose segments up to a token budget, ordered by relevance.
- **Query-driven retrieval** — when the user asks about something from the past (e.g. "what did we decide about the UI?"), retrieve those segments and merge into context.
- **Orchestrator** — single entry point `build_context(store, trajectory, current_message, budget_tokens)`.

See [docs/TECHNICAL_CONTEXT.md](docs/TECHNICAL_CONTEXT.md) for full motivation and [docs/DESIGN.md](docs/DESIGN.md) for the design spec.

## Public API

- **Entry point:** `build_context(store, trajectory, current_message, budget_tokens, **options)` → `BuildContextResult` (`.segments`, `.total_tokens`, `.serialized_context()`, `.trajectory`).
- **Options:** `use_query_retrieval`, `use_graph`, `scorer`, `query_retrieval_limit`, `expand_subgraph_max_hops`. See [docs/OPENCLAW_INTEGRATION.md](docs/OPENCLAW_INTEGRATION.md) for integration and configuration.

## Install

From the repo root:

```bash
pip install -e .
# or with dev deps: pip install -e ".[dev]"
```

## Usage

```python
from context_memory import (
    Segment,
    InMemorySegmentStore,
    LastKTrajectory,
    build_context,
)

store = InMemorySegmentStore()
store.add(Segment(id="1", text="We decided to use the API for auth"))
store.add(Segment(id="2", text="The UI will have a login button"))

trajectory = LastKTrajectory(k=5)
trajectory.update("user: focus on API")

result = build_context(
    store,
    trajectory,
    "What did we decide about the API?",
    budget_tokens=100_000,
    use_query_retrieval=True,
)

print(result.total_tokens)           # <= budget_tokens
print(result.serialized_context())  # string to send to the model
# Append model response as new segment next:
# store.add(Segment(id="3", text=model_response))
# trajectory.update(model_response)
```

## Design

- **Data model:** [docs/DESIGN.md](docs/DESIGN.md) — Segment (id, text, timestamp?, metadata?), optional graph extension.
- **Contracts:** SegmentStore (add, get, list, query?), TrajectoryState (update, current), RelevanceScorer (score, rank), ContextSelector (select), QueryRetrieval (retrieve), `build_context`.
- **Invariants:** Relevance ordering; no irrelevant inclusion when relevant exists; lossiness only when relevant content exceeds budget; full history in store.

## Tests

```bash
pytest tests/ -v
```

## Benchmarks / eval

[benchmarks/](benchmarks/) includes:

- **Trajectory shift** — Two threads (API + UI); user asks about the other thread; measures full-thread retrieval (graph vs flat).
- **Long-context** — Needle-in-haystack and multi-turn recall (synthetic); measures whether relevant segments are in selected context.

Optional external benchmark: [LV-Eval](https://github.com/infinigence/LVEval); see [benchmarks/report.md](benchmarks/report.md) for integration notes.

```bash
pip install -e .
python -m benchmarks.run_evals
```

See [benchmarks/report.md](benchmarks/report.md) for metrics, reproduction, and tuning.

## Docs

| Doc | Description |
|-----|-------------|
| [docs/TECHNICAL_CONTEXT.md](docs/TECHNICAL_CONTEXT.md) | Full problem, assumptions, invariants, edge cases |
| [docs/DESIGN.md](docs/DESIGN.md) | Data model, component contracts, 1M budget |
| [docs/OPENCLAW_INTEGRATION.md](docs/OPENCLAW_INTEGRATION.md) | How to integrate with OpenClaw (or any client) |
| [docs/RESEARCH_NOTE.md](docs/RESEARCH_NOTE.md) | Prior art, citations, open questions |
| [docs/SYSTEM_FLOW.md](docs/SYSTEM_FLOW.md) | Data flow and edge-case diagrams (Mermaid) |

## License

MIT. See [LICENSE](LICENSE).
