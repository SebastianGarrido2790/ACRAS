"""Phase 8 B2 plumbing tests (ADR-037): profile resolution + audit stamps.

Governed by: named profiles resolve through the registry into an effective
config *copy*; the shared app config is never mutated; the effective
profile/preset/threshold are stamped additively into `VersionManifest`
(defaults keep pre-Phase-8 records parseable); unknown ids fail closed.
"""

from __future__ import annotations

import pytest

from src.assessment.audit_store import AuditStore
from src.assessment.models import AssessmentRequest
from src.assessment.orchestrator import _resolve_effective_config, run_assessment
from src.assessment.profiles import build_request, load_sample_profiles
from src.assessment.reconstruct import reconstruct_report
from tests.unit.conftest import BASE_TIME, PARAMS, FakeScorer, ScriptedGateway, _agreed


def _preset_request(**overrides: object) -> AssessmentRequest:
    profile = load_sample_profiles()["sme-manufacturing-stable"]
    request = build_request(profile, request_mode())  # type: ignore[arg-type]
    return request.model_copy(update=overrides) if overrides else request


def request_mode():  # noqa: ANN202 - tiny local helper for readability
    from src.assessment.models import ExecutionMode

    return ExecutionMode.OFFLINE_REPLAY


def _run(store: AuditStore, request: AssessmentRequest, run_id: str) -> str:
    return run_assessment(
        request,
        FakeScorer(),
        store,
        ScriptedGateway(_agreed()),
        PARAMS,
        run_id=run_id,
        created_at=BASE_TIME,
    )


def test_default_profile_stamps_standard_and_promoted(dashboard_store: AuditStore) -> None:
    run_id = _run(dashboard_store, _preset_request(), "b2-default")
    record = dashboard_store.get(run_id)
    assert record.versions.tier3.threshold_profile == "standard"
    assert record.versions.tier3.model_preset == "promoted_xgboost_isotonic"
    assert record.versions.tier3.divergence_threshold == 0.50
    assert reconstruct_report(record) is not None


def test_strict_profile_stamps_and_does_not_mutate_shared_config(
    dashboard_store: AuditStore,
) -> None:
    before = PARAMS.tier3.divergence_threshold
    request = _preset_request(threshold_profile="strict")
    effective, stamp = _resolve_effective_config(request, PARAMS)
    assert stamp == ("strict", "promoted_xgboost_isotonic")
    assert effective.tier3.divergence_threshold == 0.35
    assert PARAMS.tier3.divergence_threshold == before == 0.50

    run_id = _run(dashboard_store, request, "b2-strict")
    record = dashboard_store.get(run_id)
    assert record.versions.tier3.threshold_profile == "strict"
    assert record.versions.tier3.divergence_threshold == 0.35
    assert PARAMS.tier3.divergence_threshold == 0.50


def test_unknown_profile_id_fails_closed(dashboard_store: AuditStore) -> None:
    request = _preset_request(threshold_profile="nope")
    with pytest.raises(ValueError, match="Unknown threshold profile"):
        _resolve_effective_config(request, PARAMS)
    with pytest.raises(ValueError):
        _run(dashboard_store, request, "b2-unknown")


def test_legacy_record_without_stamps_verifies(dashboard_store: AuditStore) -> None:
    """Pre-B2 stored payloads (no stamp keys) must verify and reconstruct."""
    import json as _json

    from src.assessment.audit_store import canonical_record_json
    from src.assessment.models import AuditRecord
    from src.assessment.reconstruct import reconstruct_report

    run_id = _run(dashboard_store, _preset_request(), "b2-legacy")
    record = dashboard_store.get(run_id)
    raw = _json.loads(canonical_record_json(record))
    assert "threshold_profile" not in raw["versions"]["tier3"]
    assert "model_preset" not in raw["versions"]["tier3"]
    legacy = AuditRecord.model_validate(raw)
    assert legacy.versions.tier3.threshold_profile == "standard"
    assert reconstruct_report(legacy) is not None
    assert legacy.report_sha256 == record.report_sha256
