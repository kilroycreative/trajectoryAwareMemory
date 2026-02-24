"""Minimal usage example: store -> trajectory -> build_context."""

from context_memory import (
    Segment,
    InMemorySegmentStore,
    LastKTrajectory,
    build_context,
)

def main() -> None:
    store = InMemorySegmentStore()
    store.add(Segment(id="1", text="We decided to use the API for authentication."))
    store.add(Segment(id="2", text="The UI will have a login button and dashboard."))
    store.add(Segment(id="3", text="API rate limit is 100 requests per minute."))

    trajectory = LastKTrajectory(k=5)
    trajectory.update("user: let's focus on the API")

    result = build_context(
        store,
        trajectory,
        "What did we decide about the API?",
        budget_tokens=10_000,
        use_query_retrieval=True,
    )

    print("Total tokens:", result.total_tokens)
    print("Segments included:", [s.id for s in result.segments])
    print("Context (excerpt):", result.serialized_context()[:200], "...")


if __name__ == "__main__":
    main()
