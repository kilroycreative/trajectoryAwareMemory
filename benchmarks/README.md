# Benchmarks / Eval

Evaluations for the trajectory-aware context infrastructure.

## Evals included

| Eval | Description | Run |
|------|-------------|-----|
| **Trajectory shift** | Two threads (API + UI); user asks about the other thread. Measures full-thread retrieval (graph vs flat). | `python -m benchmarks.run_evals` or `python benchmarks/trajectory_shift_eval.py` |
| **Long-context** | Needle-in-haystack and multi-turn recall (synthetic). Measures whether relevant segments are in selected context. | `python -m benchmarks.run_evals` or `python benchmarks/long_context_eval.py` |

## Run all evals

From repo root:

```bash
pip install -e .
python -m benchmarks.run_evals
```

## Report and tuning

- **Metrics and reproduction:** [report.md](report.md)
- **External benchmark (LV-Eval):** See report for links and optional integration steps.
- **Tuning:** See the “Tuning recommendations” section in the report.

## Adding evals

Add new scripts under `benchmarks/` and report results in `report.md`. Follow the pattern of `trajectory_shift_eval.py` and `long_context_eval.py`: call `build_context` with a configured store and trajectory, then assert or record metrics (e.g. segment ids in context, token counts).
