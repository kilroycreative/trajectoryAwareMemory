"""
Run evaluation scripts and print metrics.
Use: python -m benchmarks.run_evals
"""

import sys
from pathlib import Path

# Add project root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from benchmarks.trajectory_shift_eval import run_trajectory_shift_eval
from benchmarks.long_context_eval import run_needle_in_haystack, run_multi_turn_recall


def main() -> None:
    print("=== Trajectory shift evaluation ===\n")
    flat = run_trajectory_shift_eval(use_graph=False)
    graph = run_trajectory_shift_eval(use_graph=True)
    print("Flat store:")
    print(f"  Retrieved UI segments: {flat['retrieved_ui_count']}/2")
    print(f"  Retrieved both (ui1 + ui2): {flat['retrieved_both_ui']}")
    print(f"  Segment IDs: {flat['segment_ids']}")
    print(f"  Total tokens: {flat['total_tokens']}\n")
    print("Graph store:")
    print(f"  Retrieved UI segments: {graph['retrieved_ui_count']}/2")
    print(f"  Retrieved both (ui1 + ui2): {graph['retrieved_both_ui']}")
    print(f"  Segment IDs: {graph['segment_ids']}")
    print(f"  Total tokens: {graph['total_tokens']}\n")

    print("=== Long-context evaluation ===\n")
    needle = run_needle_in_haystack()
    recall = run_multi_turn_recall()
    print("Needle in haystack:")
    print(f"  Needle in context: {needle['needle_in_context']}")
    print(f"  Segments: {needle['segment_count']}, tokens: {needle['total_tokens']}/{needle['budget_tokens']}\n")
    print("Multi-turn recall:")
    print(f"  Early segment in context: {recall['early_segment_in_context']}")
    print(f"  Segments: {recall['segment_count']}, tokens: {recall['total_tokens']}/{recall['budget_tokens']}\n")

    print("Report: see benchmarks/report.md")


if __name__ == "__main__":
    main()

