# OpenClaw integration

This document describes how to integrate the **context-memory** library with OpenClaw (or any client that needs trajectory-aware context within a fixed context window).

## Overview

- **context-memory** is a standalone library. It does not depend on Cursor or OpenClaw.
- OpenClaw (or your client) persists the **segment store** and **trajectory state** across turns.
- Each turn: append the new user message (and optionally previous assistant turn) as segments, call `build_context`, send the result to your LLM (e.g. Opus 4.6), then append the model response as a segment and update trajectory.

## Per-turn flow

1. **Append new segment(s) to the store.**  
   For example, add a segment for the current user message (and optionally the previous assistant turn if you store them separately).

2. **Call `build_context`.**  
   Pass the store, trajectory, current user message, and token budget (e.g. `1_000_000 - reserved_for_system_and_message`).

3. **Send the result to the model.**  
   Use `result.serialized_context()` (or build your own prompt from `result.segments`) plus the current user message as the context for the LLM.

4. **Append the model response** as a new segment to the store.

5. **Update trajectory** with the new message (and optionally the response). The same `trajectory` object is updated by `build_context` via `trajectory.update(current_message)`; you can also call `trajectory.update(assistant_response)` after appending the segment.

6. **Repeat** for the next turn.

## Example (pseudocode)

```python
from context_memory import (
    Segment,
    InMemorySegmentStore,  # or GraphSegmentStore
    LastKTrajectory,
    build_context,
)

# One-time setup
store = InMemorySegmentStore()
trajectory = LastKTrajectory(k=5)
budget_tokens = 1_000_000 - 2048  # reserve for system + current message

# Each turn
def on_user_message(user_message: str) -> str:
    store.add(Segment(id=next_id(), text=user_message))
    result = build_context(
        store,
        trajectory,
        user_message,
        budget_tokens,
        use_query_retrieval=True,
        use_graph=False,  # or True if using GraphSegmentStore
    )
    context_string = result.serialized_context()
    model_response = call_llm(system_prompt + context_string + "\n\n" + user_message)
    store.add(Segment(id=next_id(), text=model_response))
    trajectory.update(model_response)
    return model_response
```

## Configuration

| Parameter | Default | Description |
|-----------|---------|-------------|
| `budget_tokens` | — | Token budget for selected context (e.g. 1M minus reserved). |
| `use_query_retrieval` | `True` | Merge query-driven retrieval (current message as query) with trajectory-based selection. |
| `use_graph` | `False` | Use graph-backed store’s `get_subgraph` / `query_subgraph` for threads. |
| `query_retrieval_limit` | `10` | Max segments (or subgraphs) from query retrieval. |
| `expand_subgraph_max_hops` | `1` | When `use_graph=True`, expand selected segments to neighbors within this many hops. |

## Persistence

- **Store:** Serialize segments (and optionally graph edges) to disk or a DB between runs; rehydrate on startup. The library does not persist for you.
- **Trajectory:** Can be recreated from recent history (e.g. last K messages) on startup, or persisted as a small blob (e.g. last user message + last assistant message).

## Adapter location

The **OpenClaw adapter** (OpenClaw-specific glue: where to call `build_context`, how to persist the store, how to pass context to Opus) lives in this repo under **integrations/openclaw/**: see [integrations/openclaw/README.md](../integrations/openclaw/README.md) and `ContextMemoryAdapter` in `integrations/openclaw/adapter.py`. The adapter holds store and trajectory, exposes `handle_turn(user_message)`, and requires you to implement `get_next_id` and `call_llm`. The core library stays Cursor- and OpenClaw-agnostic.

## See also

- [DESIGN.md](DESIGN.md) — contracts and invariants.
- [TECHNICAL_CONTEXT.md](TECHNICAL_CONTEXT.md) — problem and guarantees.
- [README.md](../README.md) — install and usage.
