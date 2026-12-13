"""Stage 3 tests: append-only SQLite audit store and integrity verification.

Governed by:
    D6-03 (Phase 6): WAL-mode append-only `audit_runs`, canonical-JSON SHA-256,
        DB triggers that abort mutation, and verified reads.
    P6-01-FR-22..25, FR-30 (`001-e2e-audit-persistence/spec.md`).
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from src.agents.orchestration.escalation import (
    EscalationReason,
    EscalationResult,
    PersonaFailureReason,
)
from src.agents.orchestration.report import build_report
from src.agents.orchestration.trace import PersonaTrace, Tier3Bounds, Tier3Trace
from src.agents.prompts.digest import PROMPT_VERSION
from src.assessment.audit_store import (
    DB_PATH_ENV,
    DEFAULT_DB_PATH,
    AuditIntegrityError,
    AuditStore,
    DuplicateRunError,
    RecordNotFoundError,
    canonical_record_json,
    record_sha256,
)
from src.assessment.models import (
    AuditRecord,
    ExecutionMode,
    Tier1VersionInfo,
    Tier3VersionInfo,
    VersionManifest,
    compute_prompt_digest,
)
from src.assessment.reconstruct import compute_report_sha256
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

PROVENANCE = {
    "financial_ratios": "derived",
    "p90_pd": "derived",
    "covenant_flags": "synthetic",
    "revenue_growth_rate": "synthetic",
    "pipeline_value_estimate": "synthetic",
    "concentration_flag": "synthetic",
}

ASSUMPTIONS = {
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


def _bundle(company_id: str = "COMP-STORE-001") -> EvidenceBundle:
    return EvidenceBundle(
        company_id=company_id,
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
        provenance=dict(PROVENANCE),  # type: ignore[arg-type]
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
        return EscalationResult(status="success", reasons=(), human_review_required=False)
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
            correlation_id="corr-store-001",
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
        correlation_id="corr-store-001",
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


def _record(
    status: str = "success",
    *,
    run_id: str = "run-store-001",
    created_at: datetime | None = None,
) -> AuditRecord:
    report_sha256: str | None = None
    if status != "incomplete":
        report = build_report(
            _bundle(),
            _verdicts(),
            _escalation(status),
            **CONVERGENCE,
        )
        report_sha256 = compute_report_sha256(report.markdown)
    return AuditRecord(
        run_id=run_id,
        created_at=created_at or datetime(2026, 12, 12, 12, 0, tzinfo=UTC),
        execution_mode=ExecutionMode.OFFLINE_REPLAY,
        bundle=_bundle(),
        trace=_trace(status),
        versions=_versions(),
        report_sha256=report_sha256,
    )


@pytest.fixture()
def store(tmp_path: Path) -> AuditStore:
    instance = AuditStore(tmp_path / "audit" / "acras_audit.db")
    instance.initialize()
    return instance


def _raw_connection(store: AuditStore) -> sqlite3.Connection:
    connection = sqlite3.connect(store.db_path)
    connection.row_factory = sqlite3.Row
    return connection


# ---------------------------------------------------------------------------
# Schema and append-only policy
# ---------------------------------------------------------------------------


def test_initialize_creates_wal_schema_indexes_and_triggers(store: AuditStore) -> None:
    with _raw_connection(store) as connection:
        assert connection.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        objects = {
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type IN ('table', 'index', 'trigger')"
            )
        }
    assert "audit_runs" in objects
    assert {
        "idx_audit_runs_correlation_id",
        "idx_audit_runs_company_id",
        "idx_audit_runs_created_at",
        "idx_audit_runs_status_created_at",
    } <= objects
    assert {"audit_runs_no_update", "audit_runs_no_delete"} <= objects


def test_store_exposes_no_update_or_delete_api(store: AuditStore) -> None:
    assert not hasattr(store, "update")
    assert not hasattr(store, "delete")


def test_update_trigger_aborts_mutation(store: AuditStore) -> None:
    store.save(_record("success"))
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        with _raw_connection(store) as connection:
            connection.execute("UPDATE audit_runs SET status = 'escalate'")
    assert store.get("run-store-001").trace.status == "success"


def test_delete_trigger_aborts_mutation(store: AuditStore) -> None:
    store.save(_record("success"))
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        with _raw_connection(store) as connection:
            connection.execute("DELETE FROM audit_runs")
    assert store.verify_integrity("run-store-001")


# ---------------------------------------------------------------------------
# Save and read
# ---------------------------------------------------------------------------


def test_save_and_get_round_trip(store: AuditStore) -> None:
    record = _record("success")
    store.save(record)
    stored = store.get(record.run_id)
    assert stored == record
    assert stored.bundle.p90_pd == record.bundle.p90_pd


def test_incomplete_record_round_trips_without_report_digest(store: AuditStore) -> None:
    record = _record("incomplete", run_id="run-incomplete")
    store.save(record)
    stored = store.get(record.run_id)
    assert stored.report_sha256 is None
    assert stored.trace.status == "incomplete"


def test_duplicate_run_id_is_rejected_and_original_preserved(store: AuditStore) -> None:
    first = _record("success")
    store.save(first)
    with pytest.raises(DuplicateRunError, match="already exists"):
        store.save(_record("incomplete"))
    assert store.get(first.run_id) == first


def test_get_missing_record_raises(store: AuditStore) -> None:
    with pytest.raises(RecordNotFoundError, match="not found"):
        store.get("missing-run")


def test_stored_json_is_canonical(store: AuditStore) -> None:
    record = _record("success")
    store.save(record)
    with _raw_connection(store) as connection:
        payload, digest = connection.execute(
            "SELECT audit_record_json, record_sha256 FROM audit_runs WHERE run_id = ?",
            (record.run_id,),
        ).fetchone()
    assert payload == canonical_record_json(record)
    assert digest == record_sha256(record)
    assert "p90_pd" not in json.loads(payload)["bundle"]


# ---------------------------------------------------------------------------
# Tamper falsification
# ---------------------------------------------------------------------------


def test_tampered_json_fails_closed_on_read(store: AuditStore) -> None:
    store.save(_record("success"))
    with _raw_connection(store) as connection:
        connection.execute("DROP TRIGGER audit_runs_no_update")
        connection.execute(
            "UPDATE audit_runs SET audit_record_json = ? WHERE run_id = ?",
            ('{"tampered":true}', "run-store-001"),
        )
    with pytest.raises(AuditIntegrityError, match="digest mismatch"):
        store.get("run-store-001")


def test_tampered_digest_fails_closed_on_read(store: AuditStore) -> None:
    store.save(_record("success"))
    with _raw_connection(store) as connection:
        connection.execute("DROP TRIGGER audit_runs_no_update")
        connection.execute(
            "UPDATE audit_runs SET record_sha256 = ? WHERE run_id = ?",
            ("0" * 64, "run-store-001"),
        )
    with pytest.raises(AuditIntegrityError, match="digest mismatch"):
        store.get("run-store-001")


def test_non_canonical_json_fails_closed(store: AuditStore) -> None:
    record = _record("success")
    store.save(record)
    pretty = json.dumps(json.loads(canonical_record_json(record)), indent=1)
    with _raw_connection(store) as connection:
        connection.execute("DROP TRIGGER audit_runs_no_update")
        connection.execute(
            "UPDATE audit_runs SET audit_record_json = ?, record_sha256 = ? "
            "WHERE run_id = ?",
            (
                pretty,
                hashlib.sha256(pretty.encode("utf-8")).hexdigest(),
                record.run_id,
            ),
        )
    with pytest.raises(AuditIntegrityError, match="not canonical"):
        store.get(record.run_id)


def test_malformed_stored_json_fails_closed(store: AuditStore) -> None:
    record = _record("success")
    store.save(record)
    malformed = "{not valid json"
    with _raw_connection(store) as connection:
        connection.execute("DROP TRIGGER audit_runs_no_update")
        connection.execute(
            "UPDATE audit_runs SET audit_record_json = ?, record_sha256 = ? "
            "WHERE run_id = ?",
            (
                malformed,
                hashlib.sha256(malformed.encode("utf-8")).hexdigest(),
                record.run_id,
            ),
        )
    with pytest.raises(AuditIntegrityError, match="malformed"):
        store.get(record.run_id)


def test_indexed_column_mismatch_fails_closed(store: AuditStore) -> None:
    store.save(_record("escalate"))
    with _raw_connection(store) as connection:
        connection.execute("DROP TRIGGER audit_runs_no_update")
        connection.execute(
            "UPDATE audit_runs SET status = 'success' WHERE run_id = ?",
            ("run-store-001",),
        )
    with pytest.raises(AuditIntegrityError, match="indexed column"):
        store.get("run-store-001")


# ---------------------------------------------------------------------------
# Listing and path configuration
# ---------------------------------------------------------------------------


def test_list_runs_filters_and_orders_newest_first(store: AuditStore) -> None:
    store.save(
        _record("success", run_id="run-a", created_at=datetime(2026, 12, 12, 12, tzinfo=UTC))
    )
    store.save(
        _record("escalate", run_id="run-b", created_at=datetime(2026, 12, 12, 13, tzinfo=UTC))
    )
    store.save(
        _record("incomplete", run_id="run-c", created_at=datetime(2026, 12, 12, 14, tzinfo=UTC))
    )

    assert [record.run_id for record in store.list_runs()] == ["run-c", "run-b", "run-a"]
    assert [record.run_id for record in store.list_runs(status_filter="escalate")] == ["run-b"]
    assert [record.run_id for record in store.list_runs(limit=1, offset=1)] == ["run-b"]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"status_filter": "approved"},
        {"limit": 0},
        {"limit": 1001},
        {"offset": -1},
    ],
)
def test_list_runs_rejects_invalid_arguments(
    store: AuditStore, kwargs: dict[str, Any]
) -> None:
    with pytest.raises(ValueError):
        store.list_runs(**kwargs)


def test_default_path_and_env_override(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv(DB_PATH_ENV, raising=False)
    assert AuditStore().db_path == Path(DEFAULT_DB_PATH)
    override = tmp_path / "override.db"
    monkeypatch.setenv(DB_PATH_ENV, str(override))
    assert AuditStore().db_path == override
