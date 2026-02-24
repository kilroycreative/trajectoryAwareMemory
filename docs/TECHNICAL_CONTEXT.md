# Technical Context: Trajectory-Aware Context Infrastructure

This document provides the full context behind the research and build plan for a **trajectory-aware, relevance-first context system** that operates within a fixed context window (e.g. 1M tokens). It is intended for anyone implementing, extending, or evaluating the system.

---

## 1. Problem Statement

### 1.1 The context-window and memory problem

Large language models (LLMs) have a fixed **context window**: a maximum number of input tokens they can process per request. They are **stateless** across requests—every new turn is a new forward pass with whatever context the client sends. There is no built-in “memory” beyond what is in the prompt.

A common pattern today:

- An agent runs until it approaches the context limit.
- It writes a “memory doc” summarizing the session.
- The agent is deactivated; a new agent starts with “amnesia.”
- The new agent must read all memory docs to continue.

This leads to:

- **Lossiness:** Summaries drop detail; the new agent never sees the full history.
- **Relevance blindness:** The same memory doc is used regardless of what the user is asking now (e.g. “focus on the API only” vs “remind me of the UI discussion”).
- **Poor scaling:** As conversations grow, we either truncate, compress, or hand off—all with information loss and no principled way to decide what to keep.

We are not trying to achieve infinite context or change the underlying model. We are trying to **use a fixed context window optimally**: only fill it with content that is **relevant to the current conversational trajectory**, and never drop relevant content in favor of irrelevant content.

### 1.2 What we are not solving

- **Infinite context:** We assume a hard cap (e.g. 1M tokens for a model like Opus 4.6) and do not change model compute or architecture.
- **Eliminating lossiness at all costs:** When the **relevant** subset of history itself exceeds the context budget, we accept compression/truncation **within that subset**. We do not sacrifice relevant content to avoid any loss.
- **Replacing the heavy model:** The “heavy” model (e.g. Opus 4.6) remains the reasoning engine; we only control **what context** it receives.

---

## 2. Assumptions

Two assumptions drive the design.

### 2.1 Redundancy (Assumption 1)

- **Humans** say more than is strictly necessary (filler, repetition, clarification).
- **LLMs** often add context and restatements to make outputs understandable.

So there is **redundancy** in both user and assistant turns. We can optionally present context in a **dense** form (redundancy reduced) or a **fluent** form (readability preserved). The system can support both modes within the same relevance and budget invariants.

### 2.2 Dynamic relevance (Assumption 2)

Relevance is **not** static. As the conversation flows:

- The user may narrow scope: “Let’s focus only on the API.”
- The user may switch topics: “Actually, what did we decide about the UI?”
- Earlier content that was “irrelevant” to the previous turn can become **relevant** again when the user asks about it.

So:

- Only a **subset** of prior tokens is relevant to the **current** turn.
- That subset **changes** over time (trajectory-dependent).
- We must never **delete** “irrelevant” content; we only **exclude** it from the current turn’s context. When the user asks about it later, we must be able to **retrieve** it.

These assumptions imply:

1. We need a **trajectory** representation (current focus, scope, recent decisions).
2. We need **relevance scoring** conditioned on trajectory and the current message.
3. We need a **persistent store** of all segments; selection is “what to send this turn,” not “what to keep forever.”
4. We need **query-driven retrieval** so that when the user asks about something from the past (e.g. “the security discussion”), we can pull that content into context even if it was not in the previous turn’s trajectory.

---

## 3. Constraints

- **Fixed context budget:** The model has a hard limit (e.g. 1M tokens). We do not assume we can increase it or change the model.
- **Fixed compute:** We do not assume changes to the heavy model’s architecture or cost profile.
- **Realistic deployment:** The system should be benchmarkable, open-sourceable, and integrable into real clients (e.g. OpenClaw, other agents or labs) as a library or service.

---

## 4. Target End Result

### 4.1 One-sentence goal

**The system always feeds the model exactly the set of prior tokens that are relevant to the current conversational trajectory and the current message, up to the context budget, and never drops relevant content in favor of irrelevant content.**

### 4.2 Scientific framing

- Let **H** = full conversation history (all segments).
- At each turn **t**, there is a **current trajectory** τ_t (user focus, scope, recent decisions).
- **Relevance:** A subset R_t ⊆ H is **relevant** if the conditional distribution of “ideal next response” given (R_t, current message) is effectively the same as given (H, current message). So R_t is a sufficient statistic for the current turn.
- **Redundancy:** R_t may contain redundant tokens; we can optionally work with a denser representation R_t^dense that preserves the same conditional distribution with fewer tokens.
- **Dynamic relevance:** R_t changes with t; trajectory shifts (e.g. “focus on API only”) change which parts of H are in R_t.

**Ideal behavior:**

- Send a set S_t ⊆ H (or its dense form) such that:
  - S_t is relevant to τ_t and the current message (we never prefer irrelevant over relevant).
  - We never drop tokens from R_t to include tokens outside R_t.
  - We only truncate or compress when |R_t| > budget; then we compress **within** R_t (e.g. oldest or least important within the relevant set), not by including irrelevant text.

So: **lossiness is applied only when the relevant subset itself exceeds the budget, and only to the least important part of that subset.**

### 4.3 Invariants (guarantees)

1. **Relevance ordering:** Context is ordered by relevance to the current trajectory and message. Inclusion is by relevance (and recency/importance within relevant), not by “oldest in, first out.”
2. **No irrelevant inclusion:** Tokens classified as irrelevant to τ_t and the current message are not included when relevant content could have been sent instead.
3. **Lossiness only when necessary and only over relevant content:** Truncation/compression happens only when the **relevant** subset exceeds the budget. The loss is applied inside the relevant set (e.g. oldest or lowest importance), not to make room for irrelevant content.
4. **Trajectory is explicit:** The system maintains an explicit or inferrable current trajectory τ_t and uses it to drive relevance.
5. **Density vs. fluency is a choice:** For a given relevant set, the system can present it in dense mode (fewer tokens, redundancy reduced) or fluent mode (more tokens, readability preserved).

---

## 5. The “Previously Irrelevant” Case

### 5.1 Scenario

We scope something, make a decision, plan, and build. Later the user asks: “What did we decide about the UI?” or “Remind me of the security discussion.” That content was **out of scope** for the recent trajectory, so it was not sent in prior turns. If we had **discarded** it, we could not answer.

### 5.2 Required behavior

We must **anticipate** that relevance is reversible: content that was “irrelevant” can become relevant again when the user asks about it.

**Design response:**

1. **Persistent segment store:** All conversation segments (or compressed versions) are kept. “Relevant” vs “irrelevant” only determines **what we send this turn**, not what we keep. We never delete content solely because it was irrelevant.
2. **Recompute relevance every turn over the full store:** Relevance is scored over the **entire** store using (trajectory + current message). When the user asks “what about the UI?”, that message **is** the new relevance signal; UI segments surface even if they were not sent last turn.
3. **Query-driven retrieval:** In addition to trajectory-based selection, we use the **current user message as a query** over the store (e.g. semantic or keyword search). When the user asks about the UI or security, we **retrieve** those segments and add them to this turn’s context. So we have:
   - **Primary:** trajectory-relevant segments.
   - **On-demand:** segments that match the user’s question (retrieval by current message), merged into context up to the budget.

So the system **anticipates** “user asks about previously irrelevant content” by: (1) never deleting it, (2) re-scoring over the full store each turn, and (3) explicitly retrieving by the user’s question so we can pull back in any segment or thread when asked.

---

## 6. Context Graphs (Additive Layer)

### 6.1 Role of context graphs

**Context graphs** are an **additive** layer on top of the segment store and relevance/retrieval logic. They are not a replacement for trajectory or relevance.

- **Nodes:** Segments (or utterances, topics, entities).
- **Edges:** Relations—e.g. temporal (reply_to, next), semantic (same_topic, mentions), or structural (part_of, follows_from).

### 6.2 How graphs improve the solution

1. **Structured retrieval:** Instead of retrieving isolated segments, we retrieve **subgraphs** (e.g. the full “UI thread” or “security discussion”). When the user asks “what did we decide about the UI?”, we return the connected subgraph for that topic, not a single fragment. This improves coherence of the context we send.
2. **Trajectory on the graph:** The current trajectory can be represented as a set of nodes or a subgraph (e.g. “we’re in the API thread”). When the user shifts to “what about the UI?”, we move to a different subgraph. The graph makes “previously irrelevant but now relevant” explicit.
3. **Query-driven recall:** For “user asks about X,” we find nodes matching X and **expand along edges** to get the full thread. So we get **structured recall**—the whole discussion, not just one segment.
4. **Same invariants:** We still have trajectory state, relevance scoring, context selection, and a store; the store is simply a **graph store** (nodes = segments, edges = relations). Relevance and retrieval operate over subgraphs instead of flat segments.

So: **context graphs are additive.** They give structure over the segment store and allow retrieval of coherent threads, which directly supports the “user asks about previously irrelevant content” case while preserving the same guarantees.

---

## 7. Infrastructure Components (Conceptual)

For **data flow, workflows, technical calculations, and edge cases**, see [SYSTEM_FLOW.md](SYSTEM_FLOW.md), which contains Mermaid diagrams and function tables.

The system is composed of the following logical components. Implementations may combine or split them, but the **contracts** should be clear.

| Component | Responsibility | Output |
|-----------|-----------------|--------|
| **Segment store** | Persist all segments; support add, get, list, and optional query (by embedding or keywords). | Store interface; optionally graph-backed (nodes + edges). |
| **Trajectory state** | Maintain current conversational trajectory (focus, scope, recent decisions). | Representation of τ_t used by relevance and selection. |
| **Relevance scorer** | Score (or rank) segments—or subgraphs—by relevance to trajectory and current message. | Ordering or scores over segments/subgraphs. |
| **Context selector** | Given store, trajectory, current message, and token budget: select which segments (or subgraphs) to include so that (1) we never exceed budget, (2) we never include lower-relevance content while excluding higher-relevance. | Ordered set of segments (and total token count). |
| **Query retrieval** | Given store and current user message: retrieve segments (or subgraphs) that match the message (e.g. “UI,” “security”). | Set of segments/subgraphs to merge into context. |
| **Optional densifier** | Given selected context, optionally reduce redundancy (dense vs. fluent mode). | Same content in fewer tokens (dense) or more readable form (fluent). |
| **Truncation/compression** | When selected (and optionally densified) relevant content still exceeds budget: compress or summarize only the **lowest-priority** part of the **relevant** set. | Final context string ≤ budget. |
| **Orchestrator** | Each turn: update trajectory → score relevance over full store → select context → optionally run query retrieval and merge → optionally densify → if over budget, truncate/compress within relevant set → return payload for the model. | Single context payload and updated trajectory. |

---

## 8. Out of Scope (By Design)

- **Infinite or expanded context:** We keep the hard limit and the same heavy model.
- **Avoiding the 1M limit at all costs:** When **relevant** context exceeds 1M we accept compression; we do not prioritize “never compress” over “never send irrelevant content.”
- **Generic summarization of everything:** Any summarization is applied **inside** the relevant set when it doesn’t fit, not to “all history” regardless of trajectory.

---

## 9. Relation to the Research and Build Plan

The **research and build plan** (see the plan file or `docs/` for the design spec) translates this context into:

- **Phase 0:** Research note and design spec (interfaces, invariants, data model).
- **Phase 1:** Repo scaffold and minimal implementations (store, trajectory, relevance, selector, query retrieval, orchestrator).
- **Phase 2:** Context graph layer (graph-backed store, subgraph-aware relevance and retrieval).
- **Phase 3:** Benchmarks and tuning (long-context evals, “trajectory shift” evals).
- **Phase 4:** OpenClaw integration and open-source readiness.

Anyone building the system should use this technical context as the source of truth for **why** the plan is structured this way and **what** the system is guaranteeing. The design spec and code then implement these goals and invariants.

---

## 10. References and Further Reading

- **Compression / KV cache:** CCM (Compressed Context Memory), ZSMerge, StreamingDialogue (conversational attention sinks), C-DIC (context-driven incremental compression).
- **Learned context encoding:** User-LLM (user embeddings), CPC (context-aware prompt compression).
- **Efficient attention:** HyperAttention, LongHeads, PolySketchFormer (linear/near-linear attention).
- **Graph-based long context:** GraphReader (4k window outperforming 128k via graph structure), Context Graph (arxiv 2406.11160).
- **Open source:** e.g. snu-mllab/Context-Memory, ZSMerge, Selective_Context.

(Exact citations and links can be added in the research note or design spec.)

---

*Document version: 1.0. Purpose: full context for implementers of the trajectory-aware context infrastructure.*
