# OpenClaw integration

Thin adapter so OpenClaw (or any client) can use the context-memory library with minimal glue.

## What this is

- **ContextMemoryAdapter** — Holds the segment store and trajectory for a session; exposes `handle_turn(user_message)` which: appends the message, calls `build_context`, invokes your LLM, appends the response, updates trajectory.
- You implement: **get_next_id()** (segment IDs) and **call_llm(system_prompt, context, user_message)** (e.g. Opus 4.6). Optional: persist/reload via `save_state()` / `load_state()`.

## Usage

See [adapter.py](adapter.py) docstring and [docs/OPENCLAW_INTEGRATION.md](../../docs/OPENCLAW_INTEGRATION.md) for the full per-turn flow and configuration.

```python
from integrations.openclaw import ContextMemoryAdapter
import uuid

def next_id():
    return str(uuid.uuid4())

def call_llm(system_prompt: str, context: str, user_message: str) -> str:
    # Your LLM call here
    return "..."

adapter = ContextMemoryAdapter(
    get_next_id=next_id,
    call_llm=call_llm,
    budget_tokens=1_000_000 - 2048,
    use_graph=False,
)
response = adapter.handle_turn("What did we decide about the API?")
```

## Running from repo root

Ensure `context_memory` is installed (`pip install -e .` from repo root). Then run your OpenClaw (or other) process with the repo on `PYTHONPATH`, or install the repo as a dependency and import `integrations.openclaw`.

## Persistence

The core library does not persist the store or trajectory. Use `adapter.save_state()` to get `(segments, trajectory_recent)` and persist them (e.g. to disk or DB). On next session, create the adapter with a fresh store/trajectory and call `adapter.load_state(segments, trajectory_recent)`.
