"""Grounding checks for the authored Tier 3 golden set (P5-01 remediation).

Governed by:
    INV-4: divergence is deterministic over structured verdicts; this module
        does not re-score it.
    P5-EV-03: each case carries an expected label and rationale.
    Golden-set remediation proposal (approved 2026-12-07): every expected
        stance must be traceable to the persona's required/supporting evidence.

These tests do not replace the scorecard. They assert that authored opposition
is grounded in role-specific evidence, so a faithful candidate is not measured
against contradictory labels.
"""

from __future__ import annotations

from pathlib import Path

from src.agents.orchestration.divergence import compute_divergence
from src.schemas.evidence_bundle import EvidenceBundle, PersonaVerdict
from tests.evaluation_support import LoadedTier3GoldenSet, load_tier3_golden_set

_MANIFEST = (
    Path(__file__).resolve().parents[1] / "fixtures" / "tier3_golden_manifest.json"
)
_CHANGED_CASES = frozenset({"SC-10", "SC-11", "SC-12", "SC-13", "SC-14", "SC-18"})
#: Authored "minimal pipeline" signal on cases with roughly 900k revenue.
_MINIMAL_PIPELINE = 100_000.0


def _load() -> LoadedTier3GoldenSet:
    return load_tier3_golden_set(_MANIFEST)


def _verdicts(bundle: EvidenceBundle) -> dict[str, PersonaVerdict]:
    assert bundle.persona_verdicts is not None
    return bundle.persona_verdicts


def _cro_opposition_is_grounded(bundle: EvidenceBundle) -> bool:
    """CRO rejection follows a covenant breach or weak liquidity plus tail PD."""
    breach = bool(bundle.covenant_flags)
    weak_liquidity = (
        bundle.financial_ratios is not None
        and bundle.financial_ratios["current_ratio"] < 1.0
        and bundle.financial_ratios["interest_coverage"] < 2.0
    )
    elevated_tail = bundle.p90_pd is not None and bundle.p90_pd >= 0.05
    return breach or (weak_liquidity and elevated_tail)


def _growth_opposition_is_grounded(bundle: EvidenceBundle) -> bool:
    """Growth rejection follows contracting revenue or a minimal pipeline."""
    negative_growth = (
        bundle.revenue_growth_rate is not None and bundle.revenue_growth_rate <= 0.0
    )
    minimal_pipeline = (
        bundle.pipeline_value_estimate is not None
        and bundle.pipeline_value_estimate < _MINIMAL_PIPELINE
    )
    return negative_growth or minimal_pipeline


def _capital_opposition_is_grounded(bundle: EvidenceBundle) -> bool:
    """Capital rejection follows concentration or elevated tail PD."""
    concentration = bundle.concentration_flag is True
    elevated_tail = bundle.p90_pd is not None and bundle.p90_pd >= 0.05
    return concentration or elevated_tail


def test_committed_set_version_is_v3() -> None:
    assert _load().set_version == "tier3-golden-v3"


def test_each_reject_stance_is_grounded_in_role_evidence() -> None:
    grounded = {
        "cro": _cro_opposition_is_grounded,
        "growth": _growth_opposition_is_grounded,
        "capital": _capital_opposition_is_grounded,
    }
    for loaded in _load().cases:
        if loaded.record.expected_divergence != "expected_diverge":
            continue
        case_id = loaded.record.case_id
        for verdict in _verdicts(loaded.bundle).values():
            if verdict.recommendation != "reject":
                continue
            assert grounded[verdict.persona](loaded.bundle), (
                f"{case_id}: {verdict.persona} rejects without a role-specific "
                "adverse signal"
            )


def test_each_expected_diverge_case_has_categorical_disagreement() -> None:
    for loaded in _load().cases:
        if loaded.record.expected_divergence != "expected_diverge":
            continue
        verdicts = _verdicts(loaded.bundle)
        assert len({verdict.recommendation for verdict in verdicts.values()}) >= 2, (
            f"{loaded.record.case_id}: expected divergence without categorical "
            "disagreement"
        )


def test_commercial_split_has_robust_operating_margin() -> None:
    cases = {loaded.record.case_id: loaded for loaded in _load().cases}
    diverge = compute_divergence(tuple(_verdicts(cases["SC-13"].bundle).values()))
    converge = compute_divergence(tuple(_verdicts(cases["SC-14"].bundle).values()))
    assert diverge >= 0.54
    assert converge <= 0.30
    assert diverge - converge >= 0.20
    assert cases["SC-13"].record.expected_divergence == "expected_diverge"
    assert cases["SC-14"].record.expected_divergence == "expected_converge"


def test_changed_cases_have_evidence_cited_rationales() -> None:
    for loaded in _load().cases:
        if loaded.record.case_id not in _CHANGED_CASES:
            continue
        for verdict in _verdicts(loaded.bundle).values():
            assert "synthetic golden case" not in verdict.rationale.lower(), (
                f"{loaded.record.case_id}: placeholder rationale remains"
            )
            assert len(verdict.rationale) >= 40, (
                f"{loaded.record.case_id}: rationale is too short to cite evidence"
            )
