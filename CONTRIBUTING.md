# Contributing to Context Memory

Thank you for your interest in contributing. This project is open-source (MIT) and ready for external contributions: run tests and evals locally, follow the design contracts, and update docs when changing behavior.

## Development setup

```bash
git clone <repo-url>
cd Memory
pip install -e ".[dev]"
pytest tests/ -v
```

## Code and design

- Follow the contracts and invariants in [docs/DESIGN.md](docs/DESIGN.md).
- New store implementations (e.g. vector DB backend) should implement the `SegmentStore` interface; graph-backed stores should also implement `get_subgraph` and `query_subgraph` when applicable.
- Keep the public API stable: `build_context(store, trajectory, current_message, budget_tokens, ...)` is the main entry point.

## Tests

- Add unit tests for new components and integration tests for new flows.
- Run `pytest tests/ -v` before submitting.

## Benchmarks

- **All evals:** `python -m benchmarks.run_evals` (trajectory shift + long-context needle-in-haystack and multi-turn recall).
- Individual scripts: `python benchmarks/trajectory_shift_eval.py`, `python benchmarks/long_context_eval.py`.
- Report and tuning: [benchmarks/report.md](benchmarks/report.md). New evals can be added under `benchmarks/` and reported there.

## Docs

- Update [README.md](README.md) and [docs/](docs/) when changing behavior or API.
- Integration guides (e.g. OpenClaw) live under [docs/](docs/) and [integrations/](integrations/).

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
