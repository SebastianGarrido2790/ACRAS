"""Stage 4 tests: end-to-end orchestrator, sample profiles, and CLI.

Governed by:
    P6-01-FR-12..16, FR-26, FR-29, FR-30 (`001-e2e-audit-persistence/spec.md`).
    INV-6: live execution routes only through the gateway; tests inject a
        scripted completer so no provider, network, or credentials are used.
    INV-10: no outcome or stored field implies loan approval.

All tests run hermetically: a fake Tier 1 scorer, a scripted gateway, and a
`tmp_path` SQLite audit store. No model bundle, DVC data, or provider keys are
required.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

from src.agents.orchestration.escalation import EscalationReason
from src.assessment.audit_store import AuditStore, DuplicateRunError
from src.assessment.cli import main as cli_main
from src.assessment.models import (
    CONSERVATIVE_CV_BRIER,
    PROMPT_MODULES,
    AssessmentRequest,
    ExecutionMode,
    compute_prompt_digest,
)
from src.assessment.orchestrator import run_assessment
from src.assessment.profiles import build_request, load_sample_profiles
from src.assessment.reconstruct import (
    compute_report_sha256,
    reconstruct_report,
)
from src.assessment.tier1_client import Tier1Meta
from src.config.loader import load_params
from src.gateway.contracts import (
    GatewayError,
    GatewayErrorCategory,
    GatewayRequest,
    GatewayResult,
    ProviderUsage,
)

PARAMS = load_params("params.yaml")
PERSONA_MARKER = re.compile(r'"persona": "(cro|growth|capital)"')


class FakeScorer:
    """Deterministic Tier 1 double that returns full version metadata."""

    def __init__(self, pd_value: float = 0.01, rating: str = "BBB") -> None:
        self.pd_value = pd_value
        self.rating = rating
        self.calls = 0

    def score(
        self, company_id: str, raw_features: Mapping[str, float | int]
    ) -> tuple[float, str, Tier1Meta]:
        self.calls += 1
        assert company_id
        assert len(raw_features) == 94
        return self.pd_value, self.rating, {
            "model_family": "xgboost",
            "calibration_method": "isotonic",
            "model_version": "v1",
            "brier_score": 0.020766,
            "roc_auc": 0.959496,
        }


def verdict_json(
    persona: str,
    *,
    recommendation: str = "conditional",
    lean: float = 0.0,
    confidence: float = 0.8,
) -> str:
    """Build a schema-valid `PersonaVerdict` JSON string."""
    return json.dumps(
        {
            "persona": persona,
            "recommendation": recommendation,
            "lean": lean,
            "confidence": confidence,
            "rationale": f"RATIONALE-{persona.upper()} auditable reasoning.",
        }
    )


def agreed_replies() -> dict[str, str | GatewayError]:
    """Replies that converge: identical structure, zero divergence."""
    return {persona: verdict_json(persona) for persona in ("cro", "growth", "capital")}


def diverged_replies() -> dict[str, str | GatewayError]:
    """Replies spanning approve/conditional/reject, forcing escalation."""
    return {
        "cro": verdict_json("cro", recommendation="approve", lean=1.0),
        "growth": verdict_json("growth", recommendation="conditional", lean=0.0),
        "capital": verdict_json("capital", recommendation="reject", lean=-1.0),
    }


class ScriptedGateway:
    """Per-persona scripted completer that records outbound requests."""

    def __init__(self, replies: dict[str, str | GatewayError]) -> None:
        self.replies = replies
        self.requests: list[GatewayRequest] = []

    def complete(self, request: GatewayRequest) -> GatewayResult:
        self.requests.append(request)
        match = PERSONA_MARKER.search(request.messages[0].content)
        persona = match.group(1) if match else "unknown"
        reply = self.replies[persona]
        if isinstance(reply, GatewayError):
            raise reply
        return GatewayResult(
            correlation_id=request.correlation_id,
            content=reply,
            provider="fake-provider",
            model="fake-model",
            latency_ms=1.0,
            usage=ProviderUsage(
                prompt_tokens=10,
                completion_tokens=20,
                total_tokens=30,
            ),
            cost_usd=0.0,
        )


@pytest.fixture()
def store(tmp_path: Path) -> AuditStore:
    """Initialized append-only audit store under `tmp_path`."""
    audit_store = AuditStore(tmp_path / "audit.db")
    audit_store.initialize()
    return audit_store


def sample_request(preset_id: str) -> AssessmentRequest:
    return build_request(
        load_sample_profiles()[preset_id], ExecutionMode.OFFLINE_REPLAY
    )


# ---------------------------------------------------------------------------
# Orchestrator outcomes and persistence (FR-12..14, FR-17..21, FR-26)
# ---------------------------------------------------------------------------


def test_success_persists_and_reconstructs_byte_identical(store: AuditStore) -> None:
    gateway = ScriptedGateway(agreed_replies())
    run_id = run_assessment(
        sample_request("sme-manufacturing-stable"),
        FakeScorer(),
        store,
        gateway,
        PARAMS,
        run_id="run-success-001",
        created_at=datetime(2026, 12, 13, tzinfo=UTC),
    )

    record = store.get(run_id)
    assert record.trace.status == "success"
    assert record.trace.human_review_required is False
    assert record.execution_mode is ExecutionMode.OFFLINE_REPLAY
    assert record.report_sha256 is not None
    assert len(gateway.requests) == 3

    rebuilt = reconstruct_report(record)
    assert rebuilt is not None
    assert compute_report_sha256(rebuilt.markdown) == record.report_sha256
    assert not hasattr(rebuilt, "approved")


def test_version_manifest_pins_metrics_prompts_and_providers(store: AuditStore) -> None:
    run_id = run_assessment(
        sample_request("sme-manufacturing-stable"),
        FakeScorer(),
        store,
        ScriptedGateway(agreed_replies()),
        PARAMS,
        run_id="run-versions-001",
    )
    versions = store.get(run_id).versions
    gateway_pins = PARAMS.gateway
    assert gateway_pins is not None

    assert versions.tier1.model_family == "xgboost"
    assert versions.tier1.brier_score == 0.020766
    assert versions.tier1.roc_auc == 0.959496
    assert versions.tier1.cv_brier_score == CONSERVATIVE_CV_BRIER
    assert "selection-optimistic" in versions.tier1.cv_brier_caveat
    assert versions.simulation == PARAMS.simulation
    assert versions.tier3.prompt_sha256 == compute_prompt_digest()
    assert versions.tier3.prompt_version
    assert versions.tier3.primary_provider == gateway_pins.primary.provider
    assert versions.tier3.primary_model == gateway_pins.primary.model
    assert versions.tier3.fallback_provider == gateway_pins.fallback.provider
    assert versions.tier3.fallback_model == gateway_pins.fallback.model
    assert len(PROMPT_MODULES) == 4


def test_divergent_verdicts_escalate_with_report(store: AuditStore) -> None:
    run_id = run_assessment(
        sample_request("sme-retail-stressed"),
        FakeScorer(),
        store,
        ScriptedGateway(diverged_replies()),
        PARAMS,
        run_id="run-escalate-001",
    )
    record = store.get(run_id)

    assert record.trace.status == "escalate"
    assert record.trace.reasons == (EscalationReason.DIVERGENCE_THRESHOLD,)
    assert record.trace.human_review_required is True
    assert record.report_sha256 is not None
    assert reconstruct_report(record) is not None


def test_gateway_failure_is_incomplete_without_report(store: AuditStore) -> None:
    failure = GatewayError(
        category=GatewayErrorCategory.CONFIG_OR_AUTH_ERROR,
        message="missing credential",
    )
    replies: dict[str, str | GatewayError] = {
        persona: failure for persona in ("cro", "growth", "capital")
    }
    run_id = run_assessment(
        sample_request("sme-manufacturing-stable"),
        FakeScorer(),
        store,
        ScriptedGateway(replies),
        PARAMS,
        run_id="run-incomplete-001",
    )
    record = store.get(run_id)

    assert record.trace.status == "incomplete"
    assert record.trace.human_review_required is True
    assert record.report_sha256 is None
    assert reconstruct_report(record) is None


def test_non_utc_timestamp_rejected_without_writing(store: AuditStore) -> None:
    scorer = FakeScorer()
    with pytest.raises(ValueError, match="must be UTC"):
        run_assessment(
            sample_request("sme-manufacturing-stable"),
            scorer,
            store,
            ScriptedGateway(agreed_replies()),
            PARAMS,
            run_id="run-bad-clock",
            created_at=datetime(2026, 12, 13, tzinfo=timezone(timedelta(hours=1))),
        )
    assert scorer.calls == 0
    assert store.list_runs() == []


def test_duplicate_run_id_fails_closed(store: AuditStore) -> None:
    request = sample_request("sme-manufacturing-stable")
    run_assessment(
        request,
        FakeScorer(),
        store,
        ScriptedGateway(agreed_replies()),
        PARAMS,
        run_id="run-duplicate",
    )
    with pytest.raises(DuplicateRunError):
        run_assessment(
            request,
            FakeScorer(),
            store,
            ScriptedGateway(agreed_replies()),
            PARAMS,
            run_id="run-duplicate",
        )
    assert store.get("run-duplicate").run_id == "run-duplicate"


# ---------------------------------------------------------------------------
# Sample profiles (FR-15..16)
# ---------------------------------------------------------------------------


def test_sample_profiles_are_self_contained() -> None:
    profiles = load_sample_profiles()
    assert len(profiles) >= 2
    for preset_id, profile in profiles.items():
        assert profile.description
        request = build_request(profile, ExecutionMode.OFFLINE_REPLAY)
        assert len(request.raw_features) == 94
        assert len(request.accounting_profile) == 11
        for field in (
            "covenant_flags",
            "revenue_growth_rate",
            "pipeline_value_estimate",
            "concentration_flag",
        ):
            assert field in request.provenance
        assert request.synthetic_assumptions
        assert "94 <-> 11" not in json.dumps(profile.profile)
        assert preset_id


def test_sample_profiles_cover_success_and_escalate(store: AuditStore) -> None:
    request = sample_request("sme-manufacturing-stable")
    success_id = run_assessment(
        request,
        FakeScorer(),
        store,
        ScriptedGateway(agreed_replies()),
        PARAMS,
        run_id="run-preset-success",
    )
    escalate_id = run_assessment(
        sample_request("sme-retail-stressed"),
        FakeScorer(),
        store,
        ScriptedGateway(diverged_replies()),
        PARAMS,
        run_id="run-preset-escalate",
    )
    assert store.get(success_id).trace.status == "success"
    assert store.get(escalate_id).trace.status == "escalate"
    assert request.execution_mode is ExecutionMode.OFFLINE_REPLAY


# ---------------------------------------------------------------------------
# CLI (FR-29..30)
# ---------------------------------------------------------------------------


def _cli(
    argv: list[str],
    tmp_path: Path,
) -> int:
    return cli_main(
        ["--db", str(tmp_path / "cli.db"), *argv],
        scorer=FakeScorer(),
        gateway=ScriptedGateway(agreed_replies()),
        params=PARAMS,
    )


def test_cli_assess_list_and_reconstruct(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert (
        _cli(
            [
                "assess",
                "sme-manufacturing-stable",
                "--mode",
                ExecutionMode.OFFLINE_REPLAY.value,
            ],
            tmp_path,
        )
        == 0
    )
    assess_out = capsys.readouterr().out
    run_id = next(
        line.split(": ", 1)[1]
        for line in assess_out.splitlines()
        if line.startswith("run_id: ")
    )
    assert "status: success" in assess_out

    assert _cli(["list"], tmp_path) == 0
    list_out = capsys.readouterr().out
    assert run_id in list_out
    assert "success" in list_out

    assert _cli(["reconstruct", run_id], tmp_path) == 0
    report_out = capsys.readouterr().out
    assert "decision support" in report_out.lower()
    assert "success" in report_out.lower()


def test_cli_accepts_json_profile(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    profile = load_sample_profiles()["sme-retail-stressed"]
    profile_path = tmp_path / "profile.json"
    profile_path.write_text(json.dumps(profile.model_dump()), encoding="utf-8")

    assert (
        _cli(
            [
                "assess",
                str(profile_path),
                "--mode",
                ExecutionMode.OFFLINE_REPLAY.value,
            ],
            tmp_path,
        )
        == 0
    )
    assert "status: success" in capsys.readouterr().out


def test_cli_incomplete_reconstruct_prints_no_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    failure = GatewayError(
        category=GatewayErrorCategory.CONFIG_OR_AUTH_ERROR,
        message="missing credential",
    )
    replies: dict[str, str | GatewayError] = {
        persona: failure for persona in ("cro", "growth", "capital")
    }
    assert (
        cli_main(
            [
                "--db",
                str(tmp_path / "cli.db"),
                "assess",
                "sme-manufacturing-stable",
                "--mode",
                ExecutionMode.OFFLINE_REPLAY.value,
            ],
            scorer=FakeScorer(),
            gateway=ScriptedGateway(replies),
            params=PARAMS,
        )
        == 0
    )
    out = capsys.readouterr().out
    run_id = next(
        line.split(": ", 1)[1] for line in out.splitlines() if line.startswith("run_id: ")
    )
    assert "status: incomplete" in out

    assert (
        cli_main(
            ["--db", str(tmp_path / "cli.db"), "reconstruct", run_id],
            params=PARAMS,
        )
        == 0
    )
    assert "no report exists" in capsys.readouterr().out


def test_cli_unknown_preset_exits_nonzero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _cli(["assess", "not-a-preset"], tmp_path) == 1
    assert "unknown preset" in capsys.readouterr().err
