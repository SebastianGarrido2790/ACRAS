"""Documented placeholder entry point for ACRAS.

``main.py`` is retained for repository compatibility but does not orchestrate
the pipeline. Use the supported entry points instead:

- Tier 1 serving API: uv run uvicorn src.tier1_ml.app:app --host 0.0.0.0 --port 8000
- Dashboard + JSON API: uv run uvicorn src.dashboard.app:app --host 127.0.0.1 --port 8080
- Assessment CLI: uv run python -m src.assessment.cli --help
- Training: uv run python -m src.pipelines.training.train --output-csv reports/model_leaderboard.csv
- Promotion: uv run python -m src.pipelines.training.promote
- Data pipeline: uv run dvc repro
- Tests: uv run pytest

See reports/docs/runbooks/operations.md for procedures.
"""

from __future__ import annotations

if __name__ == "__main__":
    print((__doc__ or "").strip())
