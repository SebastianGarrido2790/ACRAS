"""Stage 2 tests: audit envelope, version pins, and deterministic reconstruction.

Governed by:
    D6-02 (Phase 6): `AuditRecord` + `VersionManifest`; report reconstruction
        from stored data alone must be byte-identical and fail closed on digest
        mismatch.
    P6-01-FR-17..21, FR-26..28 (`001-e2e-audit-persistence/spec.md`).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from typing import Any

import pytest
from pydantic import ValidationError

from src.agents.orchestration.escalation import (
    EscalationReason,
    EscalationResult,
    PersonaFailureReason,
)
from src.agents.orchestration.report import build_report
from src.agents.orchestration.trace import PersonaTrace, Tier3Bounds, Tier3Trace
from src.agents.prompts.digest import PROMPT_VERSION
from src.assessment.models import (
    CONSERVATIVE_CV_BRIER,
    CV_BRIER_CAVEAT,
    AuditRecord,
    ExecutionMode,
    ProvenanceTag,
    Tier1VersionInfo,
    Tier3VersionInfo,
    VersionManifest,
    compute_prompt_digest,
)
from src.assessment.reconstruct import (
    ReportIntegrityError,
    compute_report_sha256,
    reconstruct_report,
)
from src.config.loader import load_params
from src.schemas.evidence_bundle import EvidenceBundle, PDBand, PersonaVerdict
from src.tier2_simulation.ratios import compute_financial_ratios

PROFILE: dict[str, float] = {
    "current_assets": 500000.0,
    "current_liabilities": 250000.0,
    "quick_assets": 300000.0,
    "total_debt": 400000.0,
    "total_equity": 600000.0,
    "net_income": 80000.0,
    "total_revenue": 1000000.0,
    "operating_profit": 150000.0,
    "ebit": 150000.0,
    "interest_expense": 30000.0,
    "total_assets": 1200000.0,
}

PROVENANCE: dict[str, ProvenanceTag] = {
    "financial_ratios": "derived",
    "p90_pd": "derived",
    "covenant_flags": "synthetic",
    "revenue_growth_rate": "synthetic",
    "pipeline_value_estimate": "synthetic",
    "concentration_flag": "synthetic",
}

ASSUMPTIONS: dict[str, str] = {
    "covenant_flags": "supplied profile flags; not observed",
    "revenue_growth_rate": "assumed from profile; not observed",
    "pipeline_value_estimate": "deal-level synthetic",
    "concentration_flag": "assumed from profile; not observed",
}

CONVERGENCE = {
    "divergence": 0.2,
    "divergence_threshold": 0.5,
    "tier1_confidence": 0.8,
    "tier1_confidence_proxy": "rating_boundary_margin",
}


def _bundle() -> EvidenceBundle:
    return EvidenceBundle(
        company_id="COMP-AUDIT-001",
        raw_features={"leverage": 0.4},
        schema_version="v2",
        pd=0.032,
        credit_rating="BB",
        pd_band=PDBand(p10=0.015, p50=0.032, p90=0.05),
        financial_ratios=compute_financial_ratios(PROFILE),
        accounting_profile=dict(PROFILE),
        covenant_flags=["no_material_breach"],
        revenue_growth_rate=0.12,
        pipeline_value_estimate=250000.0,
        concentration_flag=False,
        provenance=dict(PROVENANCE),
        synthetic_assumptions=dict(ASSUMPTIONS),
    )


def _verdicts() -> tuple[PersonaVerdict, ...]:
    return (
        PersonaVerdict(
            persona="cro",
            recommendation="conditional",
            lean=-0.2,
            confidence=0.7,
            rationale="Covenant posture is adequate but tail risk remains material.",
        ),
        PersonaVerdict(
            persona="growth",
            recommendation="approve",
            lean=0.6,
            confidence=0.6,
            rationale="Revenue growth and pipeline support the commercial case.",
        ),
        PersonaVerdict(
            persona="capital",
            recommendation="conditional",
            lean=0.1,
            confidence=0.5,
            rationale="Leverage is serviceable while funding capacity stays adequate.",
        ),
    )


def _escalation(status: str) -> EscalationResult:
    if status == "success":
        return EscalationResult(
            status="success", reasons=(), human_review_required=False
        )
    if status == "escalate":
        return EscalationResult(
            status="escalate",
            reasons=(EscalationReason.DIVERGENCE_THRESHOLD,),
            human_review_required=True,
        )
    return EscalationResult(
        status="incomplete",
        reasons=(EscalationReason.GATEWAY_FAILURE,),
        human_review_required=True,
    )


def _bounds() -> Tier3Bounds:
    return Tier3Bounds(
        gateway_calls=3,
        max_gateway_calls=6,
        total_tokens=300,
        max_tokens_per_persona=1024,
        elapsed_s=1.0,
        max_elapsed_s=60.0,
        total_cost_usd=0.001,
        cost_cap_usd=0.05,
        cost_unknown=False,
        breached=(),
    )


def _trace(status: str) -> Tier3Trace:
    escalation = _escalation(status)
    if status == "incomplete":
        persona_traces = tuple(
            PersonaTrace(
                persona=persona,
                verdict=None,
                failure_reason=PersonaFailureReason.GATEWAY_FAILURE,
            )
            for persona in ("cro", "growth", "capital")
        )
        return Tier3Trace(
            correlation_id="corr-audit-001",
            persona_results=persona_traces,
            divergence=None,
            divergence_threshold=CONVERGENCE["divergence_threshold"],
            tier1_confidence_proxy=CONVERGENCE["tier1_confidence_proxy"],
            tier1_confidence=None,
            status="incomplete",
            reasons=escalation.reasons,
            human_review_required=True,
            cost_unknown=False,
            bounds=_bounds(),
        )

    verdicts = _verdicts()
    return Tier3Trace(
        correlation_id="corr-audit-001",
        persona_results=tuple(
            PersonaTrace(persona=verdict.persona, verdict=verdict) for verdict in verdicts
        ),
        divergence_inputs=verdicts,
        divergence=CONVERGENCE["divergence"],
        divergence_threshold=CONVERGENCE["divergence_threshold"],
        tier1_confidence_proxy=CONVERGENCE["tier1_confidence_proxy"],
        tier1_confidence=CONVERGENCE["tier1_confidence"],
        status=escalation.status,
        reasons=escalation.reasons,
        human_review_required=escalation.human_review_required,
        cost_unknown=False,
        bounds=_bounds(),
    )


def _versions() -> VersionManifest:
    params = load_params()
    gateway = params.gateway
    assert gateway is not None
    return VersionManifest(
        tier1=Tier1VersionInfo(
            model_family="xgboost",
            calibration_method="isotonic",
            model_version="v1",
            brier_score=0.020766,
            roc_auc=0.959496,
        ),
        simulation=params.simulation,
        tier3=Tier3VersionInfo(
            prompt_version=PROMPT_VERSION,
            prompt_sha256=compute_prompt_digest(),
            calibration=params.tier3.calibration,
            divergence_threshold=params.tier3.divergence_threshold,
            tier1_confidence_threshold=params.tier3.tier1_confidence_threshold,
            tier1_confidence_proxy=params.tier3.tier1_confidence_proxy,
            primary_provider=gateway.primary.provider,
            primary_model=gateway.primary.model,
            fallback_provider=gateway.fallback.provider,
            fallback_model=gateway.fallback.model,
        ),
    )


def _record_kwargs(status: str = "success") -> dict[str, Any]:
    report_sha256: str | None = None
    if status != "incomplete":
        report = build_report(
            _bundle(),
            _verdicts(),
            _escalation(status),
            **CONVERGENCE,
        )
        report_sha256 = compute_report_sha256(report.markdown)
    return {
        "run_id": "run-audit-001",
        "created_at": datetime(2026, 12, 12, 12, 0, tzinfo=UTC),
        "execution_mode": ExecutionMode.OFFLINE_REPLAY,
        "bundle": _bundle(),
        "trace": _trace(status),
        "versions": _versions(),
        "report_sha256": report_sha256,
    }


def _record(status: str = "success") -> AuditRecord:
    return AuditRecord(**_record_kwargs(status))


# ---------------------------------------------------------------------------
# Version pins (FR-19)
# ---------------------------------------------------------------------------


def test_version_manifest_pins_disclosed_cv_brier() -> None:
    versions = _versions()
    assert versions.tier1.cv_brier_score == CONSERVATIVE_CV_BRIER == 0.022884
    assert versions.tier1.cv_brier_caveat == CV_BRIER_CAVEAT
    assert "selection-optimistic" in versions.tier1.cv_brier_caveat
    assert versions.simulation == load_params().simulation
    assert versions.tier3.prompt_version == PROMPT_VERSION
    assert versions.tier3.calibration == "provisional-phase5"


def test_version_manifest_rejects_wrong_cv_brier() -> None:
    with pytest.raises(ValidationError, match="cv_brier_score"):
        Tier1VersionInfo(
            model_family="xgboost",
            calibration_method="isotonic",
            model_version="v1",
            brier_score=0.020766,
            roc_auc=0.959496,
            cv_brier_score=0.030,
        )


def test_prompt_digest_is_stable_and_hex() -> None:
    first = compute_prompt_digest()
    assert first == compute_prompt_digest()
    assert len(first) == 64
    int(first, 16)


# ---------------------------------------------------------------------------
# AuditRecord envelope (FR-17/18/20/21)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("status", ["success", "escalate"])
def test_completed_record_carries_digest_and_schema_version(status: str) -> None:
    record = _record(status)
    assert record.audit_schema_version == "1.0"
    assert record.report_sha256 is not None
    assert record.trace.status == status


def test_incomplete_record_requires_absent_digest() -> None:
    record = _record("incomplete")
    assert record.report_sha256 is None
    with pytest.raises(ValidationError, match="must not carry"):
        AuditRecord(**{**_record_kwargs("incomplete"), "report_sha256": "a" * 64})


def test_completed_record_requires_digest() -> None:
    with pytest.raises(ValidationError, match="requires `report_sha256`"):
        AuditRecord(**{**_record_kwargs("success"), "report_sha256": None})


def test_record_rejects_non_v2_bundle() -> None:
    v1_bundle = EvidenceBundle(
        company_id="COMP-AUDIT-V1",
        raw_features={"leverage": 0.4},
        schema_version="v1",
        pd=0.032,
        credit_rating="BB",
        pd_band=PDBand(p10=0.015, p50=0.032, p90=0.05),
        financial_ratios=compute_financial_ratios(PROFILE),
    )
    with pytest.raises(ValidationError, match="schema_version"):
        AuditRecord(**{**_record_kwargs("success"), "bundle": v1_bundle})


def test_record_requires_utc_created_at() -> None:
    plus_two = timezone(timedelta(hours=2))
    with pytest.raises(ValidationError, match="must be UTC"):
        AuditRecord(
            **{
                **_record_kwargs("success"),
                "created_at": datetime(2026, 12, 12, 12, 0, tzinfo=plus_two),
            }
        )
    with pytest.raises(ValidationError):
        AuditRecord(
            **{
                **_record_kwargs("success"),
                "created_at": datetime(2026, 12, 12, 12, 0),
            }
        )


def test_record_forbids_extra_fields_and_is_frozen() -> None:
    with pytest.raises(ValidationError):
        AuditRecord(**{**_record_kwargs("success"), "summary": "not allowed"})
    record = _record("success")
    with pytest.raises(ValidationError):
        record.run_id = "run-tampered"  # type: ignore[misc]


def test_record_has_no_raw_prompt_or_completion_fields() -> None:
    forbidden = {"prompt", "raw_prompt", "completion", "raw_completion", "api_key"}
    assert forbidden.isdisjoint(AuditRecord.model_fields)
    assert "api_key" not in _record("success").model_dump_json()


# ---------------------------------------------------------------------------
# Reconstruction (FR-26/27/28)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("status", ["success", "escalate"])
def test_reconstruction_is_byte_identical(status: str) -> None:
    record = _record(status)
    expected = build_report(
        record.bundle,
        record.trace.divergence_inputs,
        _escalation(status),
        **CONVERGENCE,
    )

    rebuilt = reconstruct_report(record)

    assert rebuilt is not None
    assert rebuilt.markdown == expected.markdown
    assert compute_report_sha256(rebuilt.markdown) == record.report_sha256


def test_reconstruction_fails_closed_on_digest_mismatch() -> None:
    tampered = _record("success").model_copy(update={"report_sha256": "0" * 64})
    with pytest.raises(ReportIntegrityError, match="does not match"):
        reconstruct_report(tampered)


def test_incomplete_record_reconstructs_to_none() -> None:
    assert reconstruct_report(_record("incomplete")) is None
