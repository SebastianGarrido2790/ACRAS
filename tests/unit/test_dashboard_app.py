"""Stage 5 tests: app factory, dashboard dependency group, and `/health`.

Governed by:
    P6-02-FR-05, P6-02-FR-15, P6-02-FR-17 (`002-risk-dashboard-api/spec.md`).
    D6-04: the dashboard is a separate presentation layer; the lean Tier 1
        container installs with `--no-default-groups`.

All tests run hermetically with `TestClient`, a `tmp_path` SQLite store, and
deterministic doubles. No model bundle, provider keys, network, or DVC data.
"""

from __future__ import annotations

import tomllib
from collections.abc import Mapping
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.assessment.audit_store import AuditStore
from src.assessment.tier1_client import Tier1Meta, Tier1Scorer
from src.config.loader import load_params
from src.dashboard.app import create_app
from src.dashboard.dependencies import LazyTier1Scorer

PARAMS = load_params("params.yaml")


class FakeScorer:
    """Tier 1 double: health defaults to ready without touching a bundle."""

    def score(
        self, company_id: str, raw_features: Mapping[str, float | int]
    ) -> tuple[float, str, Tier1Meta]:
        raise AssertionError("Stage 5 health must not score")


class BrokenStore(AuditStore):
    """Store whose readiness probe fails closed."""

    def __init__(self) -> None:  # no database file is created
        super().__init__(Path("unused-audit.db"))

    def initialize(self) -> None:
        """Skip schema creation so the probe below is the only failure point."""

    def count_runs(self) -> int:
        raise RuntimeError("database is unavailable")


def _failing_factory() -> Tier1Scorer:
    raise FileNotFoundError("promoted bundle absent")


def test_create_app_builds_with_injected_fakes(tmp_path: Path) -> None:
    store = AuditStore(tmp_path / "audit.db")
    app = create_app(audit_store=store, scorer=FakeScorer(), settings=PARAMS)

    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"ready", "audit_store", "scorer", "run_count", "governance"}
    assert body["ready"] is True
    assert body["audit_store"] == {"ready": True, "detail": None}
    assert body["scorer"] == {"ready": True, "detail": None}
    assert body["run_count"] == 0


def test_health_reports_governance_without_secrets(tmp_path: Path) -> None:
    store = AuditStore(tmp_path / "audit.db")
    app = create_app(audit_store=store, scorer=FakeScorer(), settings=PARAMS)

    with TestClient(app) as client:
        response = client.get("/health")

    governance = response.json()["governance"]
    assert governance["tier1_cv_brier"] == 0.022884
    assert governance["tier1_test_brier"] == 0.020766
    assert "selection-optimistic" in governance["tier1_cv_brier_caveat"].lower()
    assert governance["tier3_calibration"] == "provisional-phase5"
    assert governance["gate4_status"] == "not passed"
    assert governance["gate4_label"] == "Gate 4 not passed"
    assert governance["decision_support_only"] is True
    assert "does not approve loans" in governance["inv10_notice"]

    text = response.text.lower()
    for secret_marker in ("api_key", "apikey", "secret", "password", "bearer"):
        assert secret_marker not in text


def test_health_returns_503_when_store_unavailable() -> None:
    app = create_app(audit_store=BrokenStore(), scorer=FakeScorer(), settings=PARAMS)

    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 503
    body = response.json()
    assert body["ready"] is False
    assert body["audit_store"] == {"ready": False, "detail": "RuntimeError"}
    assert body["run_count"] is None
    assert body["scorer"]["ready"] is True


def test_health_returns_503_when_scorer_cannot_load(tmp_path: Path) -> None:
    store = AuditStore(tmp_path / "audit.db")
    app = create_app(
        audit_store=store,
        scorer=LazyTier1Scorer(_failing_factory),
        settings=PARAMS,
    )

    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 503
    body = response.json()
    assert body["ready"] is False
    assert body["scorer"] == {"ready": False, "detail": "FileNotFoundError"}
    assert body["audit_store"]["ready"] is True


def test_create_app_does_not_require_a_bundle_until_first_use() -> None:
    """Building the default app must not load the promoted Tier 1 bundle."""
    app = create_app(settings=PARAMS)

    assert app.state.dependencies.scorer is not None
    assert app.state.dependencies.config is PARAMS


def test_dashboard_dependency_group_is_excluded_from_lean_install() -> None:
    payload = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    dashboard_group = " ".join(payload["dependency-groups"]["dashboard"])
    runtime = " ".join(payload["project"]["dependencies"])

    assert "jinja2" in dashboard_group
    assert "jinja2" not in runtime
    assert "dashboard" in payload["tool"]["uv"]["default-groups"]

    dockerfile = Path("Dockerfile").read_text(encoding="utf-8")
    assert "--no-default-groups" in dockerfile


def test_governance_context_is_available_to_templates() -> None:
    app = create_app(settings=PARAMS)
    templates = app.state.templates

    assert templates.env.globals["governance"].tier1_cv_brier == pytest.approx(
        0.022884
    )
    assert templates.env.globals["governance"].tier3_calibration == "provisional-phase5"
