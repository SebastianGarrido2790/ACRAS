"""Phase 8 B4 falsification & acceptance tests (ADR-037).

Governed falsifications:
- Differential: identical evidence/verdicts under Standard vs Strict ->
  identical divergence; escalation differs only at the threshold boundary;
  both records reconstruct and stamp truthfully.
- Negative: unknown profile/preset ids -> 422 (never execution).
- Unregistered bundles are unselectable via API and executor.
- Non-default profile in offline replay fails closed (422) — replay
  exactness is preserved.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.assessment.audit_store import AuditStore
from src.assessment.models import AssessmentRequest, ExecutionMode
from src.assessment.orchestrator import run_assessment
from src.assessment.profiles import build_request, load_sample_profiles
from src.assessment.reconstruct import reconstruct_report
from src.dashboard.dependencies import AssessmentExecutor, UnknownProfileError
from tests.unit.conftest import (
    BASE_TIME,
    PARAMS,
    FakeScorer,
    ScriptedGateway,
    _verdict,
)


def _request(**overrides: object) -> AssessmentRequest:
    profile = load_sample_profiles()["sme-manufacturing-stable"]
    request = build_request(profile, ExecutionMode.LIVE_GATEWAY)
    return request.model_copy(update=overrides) if overrides else request


def _boundary_replies() -> dict[str, object]:
    # Leans 0.4 / 0.0 / -0.4 -> divergence strictly between strict (0.35)
    # and standard (0.50) boundaries under the deterministic divergence fn.
    return {
        "cro": _verdict("cro", recommendation="approve", lean=0.4),
        "growth": _verdict("growth", recommendation="conditional", lean=0.0),
        "capital": _verdict("capital", recommendation="reject", lean=-0.4),
    }


def _run(store: AuditStore, request: AssessmentRequest, run_id: str) -> str:
    return run_assessment(
        request,
        FakeScorer(),
        store,
        ScriptedGateway(_boundary_replies()),  # type: ignore[arg-type]
        PARAMS,
        run_id=run_id,
        created_at=BASE_TIME,
    )


def test_differential_standard_vs_strict_boundary(dashboard_store: AuditStore) -> None:
    standard_id = _run(dashboard_store, _request(), "b4-standard")
    strict_id = _run(
        dashboard_store, _request(threshold_profile="strict"), "b4-strict"
    )
    standard = dashboard_store.get(standard_id)
    strict = dashboard_store.get(strict_id)

    # Identical divergence (deterministic over verdicts, profile-independent).
    assert standard.trace.divergence == strict.trace.divergence
    divergence = float(standard.trace.divergence or 0.0)
    assert 0.35 < divergence < 0.50  # boundary case by construction
    # Escalation differs exactly at the threshold; stamps are truthful.
    assert str(standard.trace.status) == "success"
    assert str(strict.trace.status) == "escalate"
    assert standard.versions.tier3.threshold_profile == "standard"
    assert strict.versions.tier3.threshold_profile == "strict"
    assert strict.versions.tier3.divergence_threshold == 0.35
    # Both reconstruct; shared config untouched.
    assert reconstruct_report(standard) is not None
    assert reconstruct_report(strict) is not None
    assert PARAMS.tier3.divergence_threshold == 0.50


def test_unknown_profile_ids_rejected_before_execution(
    build_app, dashboard_store: AuditStore
) -> None:
    # Executor-level: unknown ids raise before any scoring/gateway work.
    executor = AssessmentExecutor(
        scorer=FakeScorer(),
        store=dashboard_store,
        config=PARAMS,
        gateway_factory=lambda: ScriptedGateway(_boundary_replies()),  # type: ignore[arg-type]
        replay=None,  # type: ignore[arg-type]
    )
    with pytest.raises(UnknownProfileError):
        executor(_request(threshold_profile="nope"))
    with pytest.raises(UnknownProfileError):
        executor(_request(model_preset="unpromoted-bundle"))


def test_unknown_profile_api_returns_422(build_app) -> None:
    base = _request().model_dump(mode="json")
    base["threshold_profile"] = "nope"
    with TestClient(build_app()) as client:
        response = client.post("/api/v1/assessments", json=base)
    assert response.status_code == 422
    assert response.json()["category"] == "unknown_execution_profile"


def test_replay_with_nondefault_profile_fails_closed(
    build_app, dashboard_store: AuditStore
) -> None:
    # Drive through the production executor (not the scripted test runner):
    # replay exactness is enforced by ReplayLibrary itself.
    from src.dashboard.dependencies import AssessmentExecutor
    from src.dashboard.replay import ReplayLibrary
    from tests.unit.conftest import FakeScorer as _FakeScorer

    profile = load_sample_profiles()["sme-manufacturing-stable"]
    body = dict(profile.profile)  # type: ignore[attr-defined]
    body["execution_mode"] = "offline_replay"
    body["threshold_profile"] = "strict"
    request = AssessmentRequest.model_validate(body)

    executor = AssessmentExecutor(
        scorer=_FakeScorer(),
        store=dashboard_store,
        config=PARAMS,
        gateway_factory=lambda: ScriptedGateway(_boundary_replies()),  # type: ignore[arg-type]
        replay=ReplayLibrary.from_defaults({profile.preset_id: profile}),  # type: ignore[attr-defined]
    )
    with pytest.raises(Exception) as excinfo:  # ReplayProfileError
        executor(request)
    assert "unmodified checked-in sample presets" in str(excinfo.value)
    # NOTE: the build_app fixture injects a scripted runner that bypasses
    # the executor, so the API-level replay rejection is asserted here at
    # the executor/ReplayLibrary boundary (the production wiring).
