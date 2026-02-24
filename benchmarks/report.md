# Benchmark Report: Context Memory

This report documents evals for the trajectory-aware context infrastructure: trajectory shift, long-context (needle-in-haystack and multi-turn recall), and notes on external benchmarks (LV-Eval) and tuning.

---

## 1. Trajectory shift evaluation

**Scenario:** Two-thread dialogue (API and UI). Trajectory is on API; user asks: "What did we decide about the UI?" We measure whether the system retrieves the UI thread (segments ui1, ui2).

**Metrics:**

| Store   | Retrieved UI count (max 2) | Retrieved both ui1 + ui2 | Notes        |
|---------|-----------------------------|---------------------------|--------------|
| Flat    | 1–2                         | Depends on ranking        | Query returns matching segments; may get both if both match "UI" |
| Graph   | 2                           | Yes                       | query_subgraph returns connected component; next edges link ui1→ui2 |

**Result:** With `use_graph=True`, the graph store retrieves the full UI thread (both segments) because `query_subgraph` expands the seed segment to its connected component. Flat store retrieves segments by keyword match and may include both ui1 and ui2 when they both match "UI".

**How to reproduce:**

```bash
# From repo root
pip install -e .
python -m benchmarks.run_evals
# Or directly:
python benchmarks/trajectory_shift_eval.py
```

---

## 2. Long-context evaluation (in-repo)

**Scenarios:** Synthetic evals that run without external datasets.

### 2.1 Needle in haystack

One segment ("needle") contains the answer (e.g. "The secret code for the vault is 42"); many filler segments surround it. User asks: "What is the secret code for the vault?" We measure whether the needle is in the selected context.

- **Metric:** `needle_in_context` (bool).
- **Expectation:** With `use_query_retrieval=True`, the current message is used as a query; the needle should be retrieved and included when it matches the question.

### 2.2 Multi-turn recall

An early turn (e.g. turn 2) contains the answer (e.g. "We decided the project deadline is March 15, 2026"); many later turns follow. User asks: "What deadline did we agree on?" We measure whether the early segment is in the selected context.

- **Metric:** `early_segment_in_context` (bool).
- **Expectation:** Query retrieval and relevance scoring over the full store should surface the matching segment.

**How to run:**

```bash
pip install -e .
python -m benchmarks.run_evals
# Or:
python benchmarks/long_context_eval.py
```

**Reported in `run_evals`:** Needle in haystack and multi-turn recall metrics are printed; both should show the target segment in context when query retrieval is enabled.

---

## 3. LV-Eval (external benchmark)

**LV-Eval** is a long-context benchmark with five length levels (16k–256k tokens), 11 bilingual datasets, and single-hop / multi-hop QA tasks. It uses keyword-recall-based metrics and techniques such as confusing-facts insertion. See:

- **Paper:** [LV-Eval: A Balanced Long-Context Benchmark with 5 Length Levels Up to 256K](https://arxiv.org/abs/2402.05136)
- **GitHub:** [infinigence/LVEval](https://github.com/infinigence/LVEval)
- **Hugging Face:** [Infinigence/LVEval](https://huggingface.co/datasets/Infinigence/LVEval)

**Integration (optional):** To run our context selector against LV-Eval:

1. Clone or depend on the LV-Eval repo and load their datasets (e.g. via Hugging Face `datasets`).
2. For each test instance: build a segment store from the long context (e.g. chunk into segments), set trajectory from the question or task description, call `build_context(store, trajectory, question, budget_tokens)`.
3. Send the selected context + question to your model; compute their metric (e.g. keyword recall) on the model output.
4. Compare: (a) our selector vs (b) full context vs (c) last-N-tokens baseline.

This integration is not included in the repo by default to avoid heavy dependencies; add a script under `benchmarks/` (e.g. `run_lveval.py`) when you need it and document reproduction in this report.

---

## 4. Tuning recommendations

- **Relevance ordering:** The selector uses the RelevanceScorer (e.g. keyword overlap) to rank segments; greedy fill up to `budget_tokens`. Ensure the scorer matches your domain (e.g. plug in an embedding-based scorer for less keyword-heavy dialogue).
- **Query retrieval merge:** With `use_query_retrieval=True`, segments from `retrieve(store, current_message, k)` are merged with trajectory-based selection and deduped. For “user asks about past content,” this is essential; keep it enabled unless you have a reason to rely only on trajectory.
- **Query retrieval limit:** `query_retrieval_limit` (default 10) caps how many segments are added from the query path. Increase for conversations with many relevant threads; decrease to reserve more budget for trajectory-ranked segments.
- **Graph vs flat:** Use `use_graph=True` with `GraphSegmentStore` when conversations have clear thread structure (reply_to, next). Graph retrieval returns connected subgraphs (e.g. full UI thread), which improves trajectory-shift and “recall earlier thread” behavior.
- **Trajectory window:** `LastKTrajectory(k=5)` uses the last K messages as trajectory. Larger k broadens relevance; smaller k sharpens focus. Tune per use case.
- **Budget:** Set `budget_tokens = context_window - reserved` (e.g. 1M − system − current message). The library never exceeds this; when relevant content exceeds budget, the lowest-priority segments are dropped first (invariant: no irrelevant over relevant).

---

*Report version: 1.1. Includes trajectory shift, long-context (needle + multi-turn recall), LV-Eval notes, and tuning.*
