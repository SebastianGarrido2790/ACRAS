"""Offline acceptance harness for recorded Tier 3 cases.

Replays fixture verdicts through production convergence and report functions,
with a typed injected persona failure for the incomplete path. Thresholds remain
provisional; this harness proves the mechanism, not calibration or population
performance.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.agents.orchestration.escalation import (
    EscalationReason,
    EscalationResult,
)
from src.agents.orchestration.graph import converge_results
from src.agents.orchestration.report import Tier3Report, build_report
from src.agents.persona_worker import PersonaFailureReason, PersonaResult
from src.agents.prompts.digest import PersonaKey
from src.config.loader import load_params
from src.schemas.evidence_bundle import EvidenceBundle

FIXTURE_DIR = Path(__file__).parent.parent / "fixtures"
CANONICAL_PERSONAS: tuple[PersonaKey, ...] = ("cro", "growth", "capital")

SC_MAP = {
    "sc_01_bundle.json": "converge",
    "sc_02_bundle.json": "diverge",
    "sc_03_bundle.json": "diverge",
    "sc_04_bundle.json": "persona evidence gaps; recorded verdicts are complete",
    "sc_05_bundle.json": "low confidence",
}


def _load_fixture(filename: str) -> EvidenceBundle:
    data = json.loads((FIXTURE_DIR / filename).read_text(encoding="utf-8"))
    # Remove meta keys before Pydantic load
    data.pop("_fixture", None)
    data.pop("_version", None)
    return EvidenceBundle(**data)  # type: ignore[arg-type]


def test_all_fixtures_load_and_validate() -> None:
    for filename in SC_MAP:
        bundle = _load_fixture(filename)
        assert bundle.schema_version == "v2"
        assert bundle.accounting_profile is not None
        assert len(bundle.accounting_profile) == 11
        assert bundle.pd_band is not None
        assert bundle.p90_pd == bundle.pd_band.p90
        assert bundle.provenance is not None
        assert bundle.financial_ratios is not None
        assert bundle.financial_ratios, "fixture must carry financial ratios"
        assert not all(v == 0.0 for v in bundle.financial_ratios.values())


def test_sc01_converge_no_escalation() -> None:
    bundle = _load_fixture("sc_01_bundle.json")
    assert bundle.schema_version == "v2"
    # All three personas approve/approve/approve = converge, no escalation
    verdicts = bundle.persona_verdicts
    assert verdicts is not None
    recommendations = [v.recommendation for v in verdicts.values()]
    assert recommendations == ["approve", "approve", "approve"]


def _replay_fixture(
    filename: str,
    *,
    failed_persona: PersonaKey | None = None,
) -> tuple[EvidenceBundle, float | None, EscalationResult, Tier3Report | None]:
    """Run recorded verdicts through the production convergence/report logic."""
    bundle = _load_fixture(filename)
    assert bundle.persona_verdicts is not None
    params = load_params()
    results: dict[PersonaKey, PersonaResult] = {
        persona: (
            PersonaResult(
                persona=persona,
                failure_reason=PersonaFailureReason.GATEWAY_FAILURE,
            )
            if persona == failed_persona
            else PersonaResult(
                persona=persona,
                verdict=bundle.persona_verdicts[persona],
            )
        )
        for persona in CANONICAL_PERSONAS
    }
    divergence, confidence, escalation, _ = converge_results(
        bundle=bundle,
        results=results,
        config=params.tier3,
        rating_thresholds=params.rating_thresholds,
        elapsed_s=0.0,
    )
    report = None
    if escalation.status != "incomplete":
        assert divergence is not None
        report = build_report(
            bundle,
            tuple(bundle.persona_verdicts[persona] for persona in CANONICAL_PERSONAS),
            escalation,
            divergence=divergence,
            divergence_threshold=params.tier3.divergence_threshold,
            tier1_confidence=confidence,
            tier1_confidence_proxy=params.tier3.tier1_confidence_proxy,
        )
    return bundle, divergence, escalation, report


def test_offline_harness_replays_convergent_fixture_to_coherent_report() -> None:
    bundle, divergence, outcome, report = _replay_fixture("sc_01_bundle.json")

    assert outcome.status == "success"
    assert outcome.reasons == ()
    assert outcome.human_review_required is False
    assert divergence is not None
    assert 0.0 < divergence < load_params().tier3.divergence_threshold
    assert report is not None
    assert report.company_id == bundle.company_id
    assert report.pd == bundle.pd
    assert report.credit_rating == bundle.credit_rating
    assert bundle.pd_band is not None
    assert report.pd_band_p10 == bundle.pd_band.p10
    assert report.pd_band_p50 == bundle.pd_band.p50
    assert report.pd_band_p90 == bundle.pd_band.p90
    assert bundle.persona_verdicts is not None
    assert tuple(block.persona for block in report.personas) == CANONICAL_PERSONAS
    assert tuple(block.recommendation for block in report.personas) == (
        "approve",
        "approve",
        "approve",
    )
    assert tuple(block.rationale for block in report.personas) == tuple(
        bundle.persona_verdicts[persona].rationale
        for persona in CANONICAL_PERSONAS
    )
    assert "Human review remains the decision authority." in report.markdown
    assert "This report does not approve credit (INV-10)." in report.markdown


def test_offline_harness_replays_engineered_divergence_to_hitl_report() -> None:
    bundle, divergence, outcome, report = _replay_fixture("sc_02_bundle.json")

    assert bundle.persona_verdicts is not None
    recommendations = {
        verdict.recommendation for verdict in bundle.persona_verdicts.values()
    }
    assert len(recommendations) > 1
    assert divergence is not None and divergence >= load_params().tier3.divergence_threshold
    assert outcome.status == "escalate"
    assert EscalationReason.DIVERGENCE_THRESHOLD in outcome.reasons
    assert outcome.human_review_required is True
    assert report is not None
    assert report.status == "escalate"
    assert report.human_review_required is True
    assert "Human review required." in report.markdown
    assert "This report does not approve credit (INV-10)." in report.markdown


def test_offline_harness_injected_persona_failure_has_no_partial_report() -> None:
    bundle, divergence, outcome, report = _replay_fixture(
        "sc_01_bundle.json",
        failed_persona="capital",
    )

    assert outcome.status == "incomplete"
    assert EscalationReason.GATEWAY_FAILURE in outcome.reasons
    assert outcome.human_review_required is True
    assert divergence is None
    assert report is None
    assert bundle.persona_verdicts is not None
    partial_verdicts = tuple(
        bundle.persona_verdicts[persona]
        for persona in CANONICAL_PERSONAS
        if persona != "capital"
    )
    with pytest.raises(ValueError, match="incomplete outcome produces no report"):
        build_report(
            bundle,
            partial_verdicts,
            outcome,
            divergence=0.0,
            divergence_threshold=load_params().tier3.divergence_threshold,
            tier1_confidence=1.0,
            tier1_confidence_proxy=load_params().tier3.tier1_confidence_proxy,
        )


def test_sc02_diverge_escalate() -> None:
    bundle = _load_fixture("sc_02_bundle.json")
    verdicts = bundle.persona_verdicts
    assert verdicts is not None
    # CRO: reject, Growth: approve, Capital: conditional -> diverge
    assert verdicts["cro"].recommendation == "reject"
    assert verdicts["growth"].recommendation == "approve"
    assert verdicts["capital"].recommendation == "conditional"


def test_sc03_diverge_escalate() -> None:
    bundle = _load_fixture("sc_03_bundle.json")
    verdicts = bundle.persona_verdicts
    assert verdicts is not None
    assert verdicts["cro"].recommendation == "approve"
    assert verdicts["growth"].recommendation == "conditional"
    assert verdicts["capital"].recommendation == "reject"


def test_sc04_persona_evidence_gaps_are_not_a_worker_failure() -> None:
    bundle = _load_fixture("sc_04_bundle.json")
    verdicts = bundle.persona_verdicts
    assert verdicts is not None
    # The fixture has missing evidence, but all three recorded persona results exist.
    assert set(verdicts) == set(CANONICAL_PERSONAS)
    _, _, outcome, report = _replay_fixture("sc_04_bundle.json")
    assert outcome.status != "incomplete"
    assert report is not None


def test_offline_acceptance_covers_all_three_outcomes() -> None:
    success = _replay_fixture("sc_01_bundle.json")[2]
    escalate = _replay_fixture("sc_02_bundle.json")[2]
    incomplete = _replay_fixture(
        "sc_01_bundle.json",
        failed_persona="capital",
    )[2]

    assert {success.status, escalate.status, incomplete.status} == {
        "success",
        "escalate",
        "incomplete",
    }
