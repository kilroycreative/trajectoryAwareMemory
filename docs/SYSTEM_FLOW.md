# System Flow: Data, Workflows, and Edge Cases

This document contains Mermaid diagrams for the trajectory-aware context infrastructure. It complements [TECHNICAL_CONTEXT.md](TECHNICAL_CONTEXT.md).

---

## 1. Main data flow and workflow

```mermaid
flowchart TB
    subgraph inputs [Inputs per turn]
        UserMsg["Current user message"]
        PrevTrajectory["Previous trajectory state"]
        Budget["Context budget (e.g. 1M tokens)"]
    end

    subgraph store [Segment store]
        FullHistory["Full history: all segments"]
        StoreQuery["query(msg, limit)"]
        StoreQuery --> FullHistory
    end

    subgraph trajectory [Trajectory]
        UpdateTraj["update(prev_trajectory, history_segment)"]
        CurrentTraj["current(): trajectory representation"]
        UpdateTraj --> CurrentTraj
    end

    subgraph relevance [Relevance scoring]
        ScoreFn["score(segment, trajectory, message)"]
        RankAll["rank(store.segments, trajectory, message)"]
        ScoreFn --> RankAll
    end

    subgraph selection [Context selection]
        SelectFn["select(store, trajectory, message, budget)"]
        Invariant1["Invariant: relevance order, no irrelevant over relevant"]
        SelectFn --> Invariant1
    end

    subgraph retrieval [Query-driven retrieval]
        RetrieveFn["retrieve(store, message, k)"]
        MergeResults["Merge with selected, dedupe, cap at budget"]
        RetrieveFn --> MergeResults
    end

    subgraph budget_enforce [Budget enforcement]
        CountTokens["token_count(merged_context)"]
        OverBudget{"tokens > budget?"}
        Truncate["truncate_compress(lowest_priority_in_relevant)"]
        FinalContext["final_context"]
        OverBudget -->|Yes| Truncate
        OverBudget -->|No| FinalContext
        Truncate --> FinalContext
    end

    subgraph optional [Optional]
        Densifier["densify(merged) or fluent(merged)"]
    end

    subgraph model [Heavy model]
        ModelIn["Context payload"]
        ModelOut["Model response"]
        ModelIn --> ModelOut
    end

    subgraph persist [Persist for next turn]
        AppendStore["store.add(new_segment)"]
        UpdateTrajNext["trajectory.update(new_segment)"]
    end

    UserMsg --> UpdateTraj
    PrevTrajectory --> UpdateTraj
    FullHistory --> UpdateTraj
    UserMsg --> RankAll
    CurrentTraj --> RankAll
    FullHistory --> RankAll
    RankAll --> SelectFn
    CurrentTraj --> SelectFn
    UserMsg --> SelectFn
    Budget --> SelectFn
    SelectFn --> MergeResults
    UserMsg --> StoreQuery
    StoreQuery --> MergeResults
    MergeResults --> CountTokens
    Budget --> OverBudget
    CountTokens --> OverBudget
    FinalContext --> Densifier
    Densifier --> ModelIn
    ModelOut --> AppendStore
    ModelOut --> UpdateTrajNext
```

**Technical calculations and functions:**

| Step | Function / calculation | Purpose |
|------|-------------------------|--------|
| **Trajectory update** | `update(prev_trajectory, history_segment)` | Produce new trajectory (e.g. last K messages, or topic/scope from recent turns). |
| **Relevance score** | `score(segment, trajectory, message)` | Scalar or ordering: how relevant is segment to (trajectory, current message). May use embedding similarity, keyword overlap, or graph distance. |
| **Rank all** | `rank(segments, trajectory, message)` | Order segments by relevance (descending). Used by selector. |
| **Select** | `select(store, trajectory, message, budget)` | Greedy: take segments in relevance order until `sum(token_count(segment)) <= budget`. Ensures no irrelevant segment included when a relevant one could fit. |
| **Retrieve** | `retrieve(store, message, k)` | Query store by current message (embedding or keywords); return top-k segments (or subgraphs). Handles “user asks about X.” |
| **Merge** | Merge selected + retrieved; dedupe by segment id; cap total tokens at budget. | Combine trajectory-based and query-based context. |
| **Token count** | `token_count(text)` | Count tokens (e.g. tokenizer or 4 chars/token heuristic). |
| **Truncate/compress** | `truncate_compress(segments, budget)` | Apply only to **relevant** set: drop or summarize **lowest-priority** (e.g. oldest or lowest score) until within budget. |

---

## 2. Edge cases: flows and decisions

```mermaid
flowchart TB
    subgraph edge_case_1 [Edge case 1: User asks about previously irrelevant content]
        E1_User["User: What did we decide about the UI?"]
        E1_Traj["Trajectory was API-only; UI segments were not sent last turn"]
        E1_Query["retrieve(store, message, k) with message as query"]
        E1_Store["Store still holds all segments; nothing deleted"]
        E1_Merge["Query results (UI thread) merged into context this turn"]
        E1_User --> E1_Query
        E1_Traj --> E1_Query
        E1_Store --> E1_Query
        E1_Query --> E1_Merge
    end

    subgraph edge_case_2 [Edge case 2: Relevant content exceeds budget]
        E2_Select["select() returns more than budget_tokens of relevant segments"]
        E2_Over["merged_context tokens > budget"]
        E2_OnlyRelevant["Truncation applied ONLY within relevant set"]
        E2_LowestFirst["Drop or compress lowest-priority (e.g. oldest) first"]
        E2_NoIrrelevant["Never drop relevant to make room for irrelevant"]
        E2_Select --> E2_Over
        E2_Over --> E2_OnlyRelevant
        E2_OnlyRelevant --> E2_LowestFirst
        E2_LowestFirst --> E2_NoIrrelevant
    end

    subgraph edge_case_3 [Edge case 3: Trajectory shift mid-conversation]
        E3_User["User: Actually, what about the UI?"]
        E3_Recompute["Recompute relevance over FULL store this turn"]
        E3_NewTraj["Trajectory implicitly or explicitly shifts to include UI"]
        E3_NewSelect["Selection returns different segments (UI thread surfaces)"]
        E3_User --> E3_NewTraj
        E3_User --> E3_Recompute
        E3_NewTraj --> E3_Recompute
        E3_Recompute --> E3_NewSelect
    end

    subgraph edge_case_4 [Edge case 4: First turn or empty store]
        E4_Empty["store has no segments yet"]
        E4_SelectEmpty["select() returns empty or system prompt only"]
        E4_RetrieveEmpty["retrieve() returns empty"]
        E4_ContextMin["Context = system prompt + current message only"]
        E4_Empty --> E4_SelectEmpty
        E4_Empty --> E4_RetrieveEmpty
        E4_SelectEmpty --> E4_ContextMin
        E4_RetrieveEmpty --> E4_ContextMin
    end

    subgraph edge_case_5 [Edge case 5: Dense vs fluent mode]
        E5_Merged["merged_context"]
        E5_Choice["density_mode?"]
        E5_Dense["densify(merged): reduce redundancy, fewer tokens"]
        E5_Fluent["fluent(merged): keep readability, more tokens"]
        E5_Merged --> E5_Choice
        E5_Choice -->|dense| E5_Dense
        E5_Choice -->|fluent| E5_Fluent
    end
```

**Edge case summary:**

| Edge case | Trigger | System response | Invariant preserved |
|-----------|---------|------------------|---------------------|
| **1. Previously irrelevant** | User asks about content not in last turn’s context | Query retrieval over full store; merge results into this turn’s context | Full history in store; relevance recomputed every turn |
| **2. Relevant > budget** | Selected relevant set exceeds token budget | Truncate/compress only within relevant set; lowest priority first | No irrelevant included when relevant exists; lossiness only over relevant |
| **3. Trajectory shift** | User changes focus (e.g. “what about the UI?”) | Relevance recomputed over full store; new trajectory; different segments selected | Trajectory drives relevance; selection follows new trajectory |
| **4. Empty store** | First turn or no history | Select and retrieve return empty; context = system + current message | No crash; minimal valid context |
| **5. Dense vs fluent** | Config or user preference | Densifier reduces tokens (dense) or keeps readability (fluent) | Same relevance set; different token count for same content |

---

## 3. End-to-end turn sequence (simplified)

```mermaid
sequenceDiagram
    participant User
    participant Orchestrator
    participant Store
    participant Trajectory
    participant Scorer
    participant Selector
    participant Retrieval
    participant Budget
    participant Model

    User->>Orchestrator: current message
    Orchestrator->>Trajectory: update(prev, message)
    Trajectory-->>Orchestrator: current_trajectory
    Orchestrator->>Store: list segments (or query for graph)
    Store-->>Orchestrator: all segments
    Orchestrator->>Scorer: rank(segments, trajectory, message)
    Scorer-->>Orchestrator: relevance ordering
    Orchestrator->>Selector: select(store, trajectory, message, budget)
    Selector-->>Orchestrator: selected_context
    Orchestrator->>Retrieval: retrieve(store, message, k)
    Retrieval-->>Orchestrator: query_results
    Orchestrator->>Orchestrator: merge, dedupe, cap at budget
    alt tokens > budget
        Orchestrator->>Budget: truncate_compress(relevant_only)
    end
    Orchestrator->>Model: final_context
    Model-->>Orchestrator: response
    Orchestrator->>Store: add(response segment)
    Orchestrator->>Trajectory: update for next turn
    Orchestrator-->>User: response
```

---

## 4. Context graph layer (additive)

When the store is graph-backed, retrieval and selection operate on **subgraphs** instead of flat segments. Flow is unchanged; the following shows what changes inside the store and retrieval.

```mermaid
flowchart LR
    subgraph flat [Flat store]
        Segments["Segments list"]
        QueryFlat["query(message) -> top-k segments"]
        Segments --> QueryFlat
    end

    subgraph graph [Graph store additive]
        Nodes["Nodes = segments or topics"]
        Edges["Edges: reply_to, same_topic, next"]
        SubgraphQuery["query(message) -> matching subgraphs"]
        Expand["Expand to neighbors (full thread)"]
        Nodes --> Edges
        Nodes --> SubgraphQuery
        Edges --> Expand
        SubgraphQuery --> Expand
    end

    subgraph result [Result]
        FlatResult["Top-k segments"]
        GraphResult["One or more connected subgraphs (e.g. full UI thread)"]
    end

    QueryFlat --> FlatResult
    Expand --> GraphResult
```

**Graph-specific calculations:**

- **Node relevance:** `score(node, trajectory, message)` as before; optionally aggregate with neighbor scores.
- **Subgraph retrieval:** Find nodes matching message (e.g. “UI”); follow edges (reply_to, same_topic) to form connected subgraph(s); return subgraph(s) up to token budget.
- **Invariant:** Same as flat: no irrelevant node/subgraph included when a relevant one could fit; lossiness only when relevant subgraph set exceeds budget.

---

## 5. Mathematical formulas

The following diagram maps each step to the **actual formulas** used in the implementation (keyword scorer, token heuristic, greedy selection, merge, graph BFS).

```mermaid
flowchart TB
    subgraph token [Token count]
        T["T(s) = max(1, floor(|s.text| / 4))"]
        TNote["s = segment, |s.text| = character length"]
    end

    subgraph relevance [Relevance score]
        Q["Q = words(trajectory + message)"]
        S["S = words(segment.text)"]
        Score["score(seg) = |Q ∩ S| / |Q|"]
        ScoreNote["Keyword overlap ratio; 0 if Q empty"]
        Q --> Score
        S --> Score
        Score --> ScoreNote
    end

    subgraph rank [Ranking]
        Rank["rank = sort(segments by -score, then seg.id)"]
        RankNote["Descending relevance, stable tie-break"]
    end

    subgraph select [Selection]
        SelInit["selected = [], total = 0"]
        SelLoop["for seg in rank: if total + T(seg) ≤ B then append seg, total += T(seg)"]
        SelNote["B = budget_tokens; greedy, stops at first that exceeds"]
        SelInit --> SelLoop
        SelLoop --> SelNote
    end

    subgraph merge [Merge and cap]
        Merge["merged = selected ∪ retrieve(msg, k), dedupe by id"]
        Cap["while sum T(merged) > B: drop last segment"]
        MergeNote["Cap applied only to relevant set"]
        Merge --> Cap
        Cap --> MergeNote
    end

    subgraph graph [Graph subgraph]
        V0["V₀ = seed node_ids"]
        Vnext["V_{i+1} = V_i ∪ neighbors(V_i)"]
        Stop["until hop = max_hops"]
        Subgraph["subgraph = segments for union of V_i"]
        V0 --> Vnext
        Vnext --> Stop
        Stop --> Subgraph
    end

    T --> Rank
    Score --> Rank
    Rank --> SelInit
    SelLoop --> Merge
```

**Formula reference (inline):**

| Symbol / term | Meaning |
|---------------|--------|
| T(s) | Token count of segment s: T(s) = max(1, floor(\|s.text\|/4)). |
| Q | Set of words from trajectory + current message (lowercased, length > 1). |
| S | Set of words from segment text. |
| \|Q ∩ S\| / \|Q\| | Relevance score (keyword overlap ratio); 0 if Q is empty. |
| B | budget_tokens (context budget for history). |
| **Selection** | Greedy: take segments in rank order until adding the next would exceed B. |
| **Merge** | merged = selected ∪ retrieve(msg, k), dedupe by id; then drop from end until total tokens ≤ B. |
| **Graph** | V₀ = seed ids; V_{i+1} = V_i ∪ neighbors(V_i); subgraph = segments for union of V_i up to max_hops. |

---

*These diagrams are the canonical reference for data flow, workflows, technical functions, and edge cases. Implementations should align with these flows and preserve the stated invariants.*
