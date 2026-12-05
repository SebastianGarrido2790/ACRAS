"""Deterministic offline Tier 3 scorecard and operating-point tests (P5-03).

These tests exercise the pure evaluator only. No provider, gateway, network, or
DVC access is used, and no numeric promotion bar is selected here.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from scripts.tier3_evaluation import (
    APPROVED_DETECTION_BAR,
    APPROVED_DIVERGENCE_THRESHOLD,
    APPROVED_MAX_FALSE_ESCALATION_RATE,
    DEFAULT_SWEEP_THRESHOLDS,
    EVALUATOR_VERSION,
    assess_candidate,
    evaluate_scorecard,
    sweep_thresholds,
)
from src.agents.orchestration.divergence import divergence_reaches_threshold
from src.agents.orchestration.escalation import EscalationReason
from src.config.loader import load_params
from tests.evaluation_support import (
    LoadedTier3GoldenCase,
    LoadedTier3GoldenSet,
    load_tier3_golden_set,
)

FIXTURE_DIR = Path(__file__).parent.parent / "fixtures"


def _golden_set() -> LoadedTier3GoldenSet:
    return load_tier3_golden_set(FIXTURE_DIR / "tier3_golden_manifest.json")


def _subset(mask) -> LoadedTier3GoldenSet:
    golden = _golden_set()
    return LoadedTier3GoldenSet(
        set_version=golden.set_version,
        cases=tuple(case for case in golden.cases if mask(case)),
    )


def _by_id(scorecard, case_id: str):
    return next(case for case in scorecard.cases if case.case_id == case_id)


def test_scorecard_reports_explicit_denominators_and_current_threshold() -> None:
    params = load_params()
    scorecard = evaluate_scorecard(_golden_set(), params)

    assert scorecard.case_set_version == "tier3-golden-v1"
    assert scorecard.evaluator_version == EVALUATOR_VERSION
    assert scorecard.threshold == params.tier3.divergence_threshold
    assert scorecard.expected_diverge_total == 7
    assert scorecard.detected_count == 7
    assert scorecard.detection_rate == 1.0
    assert scorecard.expected_converge_total == 13
    assert scorecard.false_escalation_count == 0
    assert scorecard.false_escalation_rate == 0.0
    assert scorecard.incomplete_case_ids == ()
    assert all(case.complete for case in scorecard.cases)


def test_case_level_outcomes_match_authored_labels() -> None:
    scorecard = evaluate_scorecard(_golden_set(), load_params())

    assert all(case.expected_matched for case in scorecard.cases)
    for case in scorecard.cases:
        assert isinstance(case.divergence, float)
        assert isinstance(case.confidence, float)
        assert case.escalation_status != "incomplete"


def test_threshold_boundary_escalates_and_just_above_does_not() -> None:
    params = load_params()
    scorecard = evaluate_scorecard(_golden_set(), params)
    boundary = _by_id(scorecard, "SC-13")

    assert boundary.divergence is not None
    assert boundary.divergence == pytest.approx(0.50)
    assert boundary.threshold_flagged is True
    assert divergence_reaches_threshold(boundary.divergence, boundary.divergence)

    above = evaluate_scorecard(
        _golden_set(), params, threshold=boundary.divergence + 0.0001
    )
    assert _by_id(above, "SC-13").threshold_flagged is False


def test_confidence_only_review_is_not_a_divergence_false_positive() -> None:
    scorecard = evaluate_scorecard(_golden_set(), load_params())
    case = _by_id(scorecard, "SC-05")

    assert case.expected == "expected_converge"
    assert case.threshold_flagged is False
    assert EscalationReason.TIER1_CONFIDENCE_BELOW_THRESHOLD in case.review_reasons
    assert scorecard.false_escalation_count == 0


def test_input_order_does_not_change_aggregates_or_case_outcomes() -> None:
    params = load_params()
    golden = _golden_set()
    forward = evaluate_scorecard(golden, params)
    reversed_set = replace(golden, cases=tuple(reversed(golden.cases)))
    backward = evaluate_scorecard(reversed_set, params)

    assert forward.expected_diverge_total == backward.expected_diverge_total
    assert forward.detected_count == backward.detected_count
    assert forward.false_escalation_count == backward.false_escalation_count
    forward_map = {case.case_id: case for case in forward.cases}
    backward_map = {case.case_id: case for case in backward.cases}
    assert forward_map == backward_map


def test_replay_is_deterministic_across_repeated_runs() -> None:
    params = load_params()
    first = evaluate_scorecard(_golden_set(), params)
    second = evaluate_scorecard(_golden_set(), params)

    assert first == second


def test_incomplete_cases_are_excluded_from_denominators() -> None:
    params = load_params()
    scorecard = evaluate_scorecard(
        _golden_set(),
        params,
        incomplete_case_ids={"SC-02"},
    )
    case = _by_id(scorecard, "SC-02")

    assert case.complete is False
    assert case.divergence is None
    assert case.threshold_flagged is None
    assert scorecard.incomplete_case_ids == ("SC-02",)
    assert scorecard.expected_diverge_total == 6
    assert scorecard.detected_count == 6
    assert scorecard.detection_rate == 1.0
    assert "incomplete_cases" in assess_candidate(scorecard).blockers


def test_empty_denominator_reports_none_not_zero() -> None:
    params = load_params()
    converge_only = _subset(lambda case: case.record.expected_divergence == "expected_converge")
    diverge_only = _subset(lambda case: case.record.expected_divergence == "expected_diverge")

    converge_card = evaluate_scorecard(converge_only, params)
    assert converge_card.expected_diverge_total == 0
    assert converge_card.detection_rate is None

    diverge_card = evaluate_scorecard(diverge_only, params)
    assert diverge_card.expected_converge_total == 0
    assert diverge_card.false_escalation_rate is None


def test_unknown_incomplete_case_id_fails_closed() -> None:
    with pytest.raises(ValueError, match="Unknown incomplete"):
        evaluate_scorecard(
            _golden_set(),
            load_params(),
            incomplete_case_ids={"SC-99"},
        )


def test_collapsed_candidate_is_not_promotion_ready() -> None:
    params = load_params()
    golden = _golden_set()
    collapsed_cases: list[LoadedTier3GoldenCase] = []
    for case in golden.cases:
        verdict_map = case.bundle.persona_verdicts
        assert verdict_map is not None
        collapsed_map = {
            persona: verdict.model_copy(
                update={
                    "recommendation": "approve",
                    "lean": 0.0,
                    "confidence": 0.9,
                }
            )
            for persona, verdict in verdict_map.items()
        }
        collapsed_cases.append(
            LoadedTier3GoldenCase(
                record=case.record,
                bundle=case.bundle.model_copy(
                    update={"persona_verdicts": collapsed_map}
                ),
            )
        )

    scorecard = evaluate_scorecard(
        replace(golden, cases=tuple(collapsed_cases)),
        params,
    )
    assessment = assess_candidate(
        scorecard,
        approved_detection_bar=APPROVED_DETECTION_BAR,
        max_false_escalation_rate=APPROVED_MAX_FALSE_ESCALATION_RATE,
    )

    assert scorecard.expected_diverge_total == 7
    assert scorecard.detected_count == 0
    assert scorecard.detection_rate == 0.0
    assert assessment.promotion_ready is False
    assert "no_expected_diverge_detected" in assessment.blockers
    assert "detection_below_approved_bar" in assessment.blockers


def test_candidate_stays_blocked_until_both_criteria_are_approved() -> None:
    scorecard = evaluate_scorecard(_golden_set(), load_params())

    no_bar = assess_candidate(scorecard)
    assert no_bar.promotion_ready is False
    assert no_bar.blockers == ("final_criterion_not_approved",)

    hypothetical = assess_candidate(
        scorecard,
        approved_detection_bar=0.90,
        max_false_escalation_rate=0.10,
    )
    assert hypothetical.promotion_ready is True
    assert hypothetical.blockers == ()


def test_owner_approved_gate3_criterion_marks_authored_set_ready() -> None:
    scorecard = evaluate_scorecard(
        _golden_set(),
        load_params(),
        threshold=APPROVED_DIVERGENCE_THRESHOLD,
    )
    assessment = assess_candidate(
        scorecard,
        approved_detection_bar=APPROVED_DETECTION_BAR,
        max_false_escalation_rate=APPROVED_MAX_FALSE_ESCALATION_RATE,
    )

    assert APPROVED_DIVERGENCE_THRESHOLD == 0.50
    assert scorecard.detected_count == 7
    assert scorecard.false_escalation_count == 0
    assert assessment.promotion_ready is True
    assert assessment.blockers == ()


def test_threshold_sweep_is_ordered_and_monotonic() -> None:
    sweep = sweep_thresholds(_golden_set(), load_params())

    assert sweep.current_threshold == 0.50
    assert [point.threshold for point in sweep.points] == list(DEFAULT_SWEEP_THRESHOLDS)
    detections: list[float] = []
    false_escalations: list[float] = []
    for point in sweep.points:
        assert point.detection_rate is not None
        assert point.false_escalation_rate is not None
        detections.append(point.detection_rate)
        false_escalations.append(point.false_escalation_rate)
    assert detections == sorted(detections, reverse=True)
    assert false_escalations == sorted(false_escalations, reverse=True)
    assert detections[0] == 1.0
    assert false_escalations[0] == 1.0
    assert sweep.points[-1].threshold == 1.0


def test_sweep_rejects_invalid_or_duplicate_thresholds() -> None:
    params = load_params()
    with pytest.raises(ValueError, match="finite"):
        sweep_thresholds(_golden_set(), params, thresholds=[0.5, 1.5])
    with pytest.raises(ValueError, match="Duplicate"):
        sweep_thresholds(_golden_set(), params, thresholds=[0.5, 0.5])
    with pytest.raises(ValueError, match="At least one"):
        sweep_thresholds(_golden_set(), params, thresholds=[])
