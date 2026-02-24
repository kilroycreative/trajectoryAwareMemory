"""
OpenClaw adapter: glue between context-memory and an LLM client.

Use this module when integrating with OpenClaw (or any client) that needs
trajectory-aware context each turn. You supply: ID generation, LLM call, and
optional persistence. The adapter handles store, trajectory, and build_context.

Example:

    from integrations.openclaw.adapter import ContextMemoryAdapter

    def next_id():
        return str(uuid.uuid4())

    def call_llm(system_prompt: str, context: str, user_message: str) -> str:
        # Call Opus 4.6 or your model; return assistant text.
        ...

    adapter = ContextMemoryAdapter(
        get_next_id=next_id,
        call_llm=call_llm,
        budget_tokens=1_000_000 - 2048,
        use_graph=False,
    )
    response = adapter.handle_turn("What did we decide about the API?")
"""

from __future__ import annotations

from typing import Callable, Optional

from context_memory import (
    Segment,
    InMemorySegmentStore,
    GraphSegmentStore,
    LastKTrajectory,
    build_context,
)


# Type aliases for injectable functions
GetNextId = Callable[[], str]
CallLlm = Callable[[str, str, str], str]


class ContextMemoryAdapter:
    """
    Per-session adapter: holds store, trajectory, and config; exposes handle_turn.
    Implement get_next_id and call_llm; optionally persist/reload store and trajectory.
    """

    def __init__(
        self,
        *,
        get_next_id: GetNextId,
        call_llm: CallLlm,
        budget_tokens: int = 1_000_000 - 2048,
        system_prompt: str = "",
        use_graph: bool = False,
        use_query_retrieval: bool = True,
        trajectory_k: int = 5,
        store: Optional[InMemorySegmentStore | GraphSegmentStore] = None,
        trajectory: Optional[LastKTrajectory] = None,
    ) -> None:
        self.get_next_id = get_next_id
        self.call_llm = call_llm
        self.budget_tokens = budget_tokens
        self.system_prompt = system_prompt
        self.use_graph = use_graph
        self.use_query_retrieval = use_query_retrieval
        self.trajectory_k = trajectory_k
        self._store: InMemorySegmentStore | GraphSegmentStore = (
            store if store is not None
            else (GraphSegmentStore() if use_graph else InMemorySegmentStore())
        )
        self._trajectory = trajectory if trajectory is not None else LastKTrajectory(k=trajectory_k)

    @property
    def store(self) -> InMemorySegmentStore | GraphSegmentStore:
        return self._store

    @property
    def trajectory(self) -> LastKTrajectory:
        return self._trajectory

    def handle_turn(self, user_message: str) -> str:
        """
        Process one user turn: append message to store, build context, call LLM,
        append response to store, update trajectory. Returns assistant response.
        """
        # Append user message as segment
        user_id = self.get_next_id()
        self._store.add(Segment(id=user_id, text=user_message))

        # Build context for this turn
        result = build_context(
            self._store,
            self._trajectory,
            user_message,
            self.budget_tokens,
            use_query_retrieval=self.use_query_retrieval,
            use_graph=self.use_graph,
        )
        context_string = result.serialized_context()

        # Call LLM (system + context + user message)
        assistant_response = self.call_llm(
            self.system_prompt,
            context_string,
            user_message,
        )

        # Append assistant response and update trajectory
        assistant_id = self.get_next_id()
        self._store.add(Segment(id=assistant_id, text=assistant_response))
        self._trajectory.update(assistant_response)

        return assistant_response

    def load_state(
        self,
        segments: list[tuple[str, str]],
        trajectory_recent: list[str],
    ) -> None:
        """
        Load store and trajectory from persisted state (e.g. after restart).
        segments: list of (id, text). trajectory_recent: last K messages for trajectory.
        """
        for seg_id, text in segments:
            try:
                self._store.add(Segment(id=seg_id, text=text))
            except ValueError:
                pass  # id already exists
        for msg in trajectory_recent:
            self._trajectory.update(msg)

    def save_state(self) -> tuple[list[tuple[str, str]], list[str]]:
        """
        Return (segments, trajectory_recent) for persistence.
        segments: list of (id, text). trajectory_recent: last trajectory_k messages.
        """
        segments = [(s.id, s.text) for s in self._store.list()]
        # Trajectory representation is implementation-defined; LastKTrajectory
        # keeps internal buffer. Expose last k messages if your impl stores them.
        trajectory_recent: list[str] = []
        if hasattr(self._trajectory, "_buffer"):
            trajectory_recent = list(self._trajectory._buffer)[-self.trajectory_k:]
        return (segments, trajectory_recent)
