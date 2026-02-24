# Research Note: Trajectory-Aware Context Infrastructure

This note summarizes assumptions, prior art, key citations, and open questions for the trajectory-aware context system. See [TECHNICAL_CONTEXT.md](TECHNICAL_CONTEXT.md) for full problem framing and [DESIGN.md](DESIGN.md) for the design spec.

---

## Assumptions

1. **Redundancy:** Humans and LLMs produce redundant tokens (filler, repetition, restatements). We can optionally present context in a dense form (fewer tokens) or fluent form (readability preserved).

2. **Dynamic relevance:** Only a subset of prior tokens is relevant to the current turn. That subset changes with conversational trajectory (e.g. "focus on API only," "what about the UI?"). We never delete "irrelevant" content; we only exclude it from the current turn and retrieve it when the user asks.

3. **Fixed context budget:** The heavy model (e.g. Opus 4.6) has a hard limit (e.g. 1M tokens). We do not change the model or its compute.

4. **Goal:** Use the budget optimally—fill it with trajectory-relevant content and never drop relevant content in favor of irrelevant. Lossiness is applied only when the relevant subset itself exceeds the budget.

---

## Prior Art and Key Citations

### Relevance / trajectory / dialogue state

- **Dialogue state tracking (DST):** Task-oriented dialogue systems maintain state (slots, intents) that narrows "current focus." We treat trajectory as a lightweight, non-slot analogue for open-ended conversation.
- **Task / scope narrowing:** Multi-task agents (e.g. task trackers, plan-and-execute) often restrict "current scope" to the active task; trajectory is the same idea for free-form turns.

### Segment stores and retrieval

- **RETRO** (Borgeaud et al.): Retrieve from external memory by similarity; model conditions on retrieved chunks. We use the same "store + query" pattern; our store holds conversation segments and supports trajectory-based selection plus query retrieval.
- **REALM** (Guu et al.): Retrieval-augmented LMs; retrieve then attend. We retrieve to fill context instead of to augment a single forward; same principle of "retrieve what's needed."
- **Compressed Context Memory (CCM)** — arXiv:2312.03414. Continuously compresses KV/context during inference; 5× smaller context, full-context performance. Open source: snu-mllab/Context-Memory. Informs: minimal store API (add, get, query) and the value of compression *within* the relevant set.
- **ZSMerge** (e.g. arXiv:2503.10714): Zero-shot KV cache compression; high compression ratio. Confirms that context can be reduced without full re-read when we have a good representation.
- **C-DIC** (OpenReview: "Finding the Thread: Context-Driven Incremental Compression for Multi-Turn Dialogue"): Context-driven incremental compression; retrieve–revise–write-back for multi-turn dialogue. Directly relevant: trajectory-like "threads" and correcting stale memories.

### Context graphs

- **GraphReader** — arXiv:2406.14550. Long docs as graphs; agent explores nodes and neighbors. With 4k context, outperforms GPT-4-128k on 16k–256k in reported evals. Informs: graph as primary store, subgraph retrieval, and that structure can beat raw length.
- **Context Graph** — arXiv:2406.11160. Extends knowledge graphs with context (temporal, geographic, provenance). Informs: node/edge schema (reply_to, same_topic, etc.) for conversation.

### Benchmarks

- **LV-Eval:** Long-context evaluation; used in GraphReader and others. We can measure accuracy when using our selector vs full context vs "last 1M" baseline.
- **Multi-turn QA / dialogue:** Standard benchmarks (e.g. MultiDocQA, dialogue benchmarks) for long-form multi-turn. Custom **trajectory shift** eval: two threads (API vs UI), user asks "what did we decide about the UI?" — measure retrieval of UI thread and model answer quality.

### Efficient attention (context only; we do not change the model)

- **HyperAttention** (ICLR 2024), **LongHeads**, **PolySketchFormer:** Linear/near-linear attention. Relevant for "what if we could read everything cheaply"; we assume fixed model and optimize what we send instead.

---

## Open Questions

1. **Trajectory representation:** Is "last K messages" or "last user message" sufficient for early MVP, or do we need explicit topic/scope extraction (e.g. keywords, small classifier) from the first phase?

2. **Relevance scorer:** How much does quality depend on embedding model vs simple keyword overlap? Should we support pluggable scorers (embedding, keyword, hybrid) from day one?

3. **Query retrieval vs trajectory selection merge policy:** Always merge query results with trajectory selection up to budget, or only when the current message looks "recall-like" (e.g. "what did we…", "remind me…")? Need benchmarks to decide.

4. **Graph construction:** For Phase 2, how do we get edges (reply_to, next, same_topic)? Heuristics (adjacency, keyword overlap) vs small classifier vs user/agent annotations?

5. **Token counting:** Char/4 heuristic vs real tokenizer (e.g. tiktoken) for budget enforcement—accuracy vs dependency tradeoff.

6. **Densifier:** Phase 1 can omit it; when we add it, do we use a separate small model or prompt the main model for "summarize this for next turn"?

---

## Design Spec

The design spec (data model, component contracts, invariants, budget) is in [DESIGN.md](DESIGN.md). It is the single source of truth for the scaffold and MVP.
