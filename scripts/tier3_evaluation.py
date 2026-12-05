"""Offline Tier 3 divergence scorecard and threshold sweep (P5-03).

Governed by:
    INV-4 (ADR-004): divergence is computed deterministically over structured
        `PersonaVerdict` fields; no LLM judge participates.
    INV-9: divergence or low-confidence cases route to human review.
    INV-10: this module reports evaluation evidence only. It never approves a
        loan and never promotes or serves a candidate.
    P5-T3-01/02/03/04/07/08: replay versioned expected-converge and
        engineered-diverge cases with the production deterministic functions,
        report detection and false escalation with explicit denominators, keep
        `.30` provisional, and apply the owner-approved Gate 3 operating point
        and bars to the authored `tier3-golden-v1` set.

The scorecard is pure and hermetic: it reads the P5-01 manifest and recorded
verdict fixtures, calls the production divergence/escalation functions, and
emits no provider, gateway, network, or DVC access. The provider-backed
candidate runner is a separate Stage 4 artifact.
"""

from __future__ import annotations

import json
import math
import sys
from collections.abc import Collection, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from src.agents.orchestration.divergence import (  # noqa: E402
    CANONICAL_PERSONAS,
    compute_divergence,
    divergence_reaches_threshold,
)
from src.agents.orchestration.escalation import (  # noqa: E402
    EscalationInputs,
    EscalationReason,
    Tier3Status,
    evaluate_escalation,
)
from src.agents.orchestration.tier1_confidence import (  # noqa: E402
    compute_tier1_confidence,
)
from src.config.loader import AppConfig, load_params  # noqa: E402
from tests.evaluation_support import (  # noqa: E402
    ExpectedDivergence,
    LoadedTier3GoldenCase,
    LoadedTier3GoldenSet,
    load_tier3_golden_set,
)

#: Version of this offline scorecard. Bump when the reported semantics change.
EVALUATOR_VERSION = "tier3-offline-scorecard-v1"

#: Owner-approved Gate 3 criterion (2026-12-05) for `tier3-golden-v1`:
#: divergence threshold 0.50, 7/7 expected-diverge detection, 0/13 divergence
#: false escalation. This is authored-set evidence, not a population bar.
APPROVED_DIVERGENCE_THRESHOLD = 0.50
APPROVED_DETECTION_BAR = 1.0
APPROVED_MAX_FALSE_ESCALATION_RATE = 0.0

#: Deterministic sweep grid used for the Stage 3 operating-point report. The
#: current provisional threshold is always reported independently of the grid.
DEFAULT_SWEEP_THRESHOLDS: tuple[float, ...] = tuple(
    round(index * 0.05, 2) for index in range(21)
)

_LIMITATIONS: tuple[str, ...] = (
    "Authored synthetic cases are not a representative population sample; no "
    "population-calibration or production-quality claim is made.",
    "Detection and false-escalation rates use only expected-diverge and "
    "expected-converge cases with complete recorded verdicts.",
    "The Gate 3 operating point is the owner-approved 0.50 divergence "
    "threshold; the 0.30 Tier 1 confidence threshold remains provisional.",
    "When every case is complete and both approved criteria are supplied, the "
    "report can mark the authored set promotion-ready.",
)


@dataclass(frozen=True)
class CaseEvaluation:
    """Deterministic outcome for one versioned Tier 3 golden case."""

    case_id: str
    case_class: str
    expected: ExpectedDivergence
    complete: bool
    divergence: float | None
    confidence: float | None
    threshold_flagged: bool | None
    escalation_status: Tier3Status | None
    review_reasons: tuple[EscalationReason, ...]
    expected_review_reasons: tuple[EscalationReason, ...]
    expected_matched: bool | None


@dataclass(frozen=True)
class Scorecard:
    """Case-level and aggregate divergence evidence for one threshold."""

    case_set_version: str
    evaluator_version: str
    threshold: float
    cases: tuple[CaseEvaluation, ...]
    expected_diverge_total: int
    detected_count: int
    detection_rate: float | None
    expected_converge_total: int
    false_escalation_count: int
    false_escalation_rate: float | None
    incomplete_case_ids: tuple[str, ...]
    limitations: tuple[str, ...]


@dataclass(frozen=True)
class CandidateAssessment:
    """Promotion-readiness disposition; never a loan or serving decision."""

    promotion_ready: bool
    blockers: tuple[str, ...]


@dataclass(frozen=True)
class OperatingPoint:
    """Detection and false-escalation at one candidate divergence threshold."""

    threshold: float
    expected_diverge_total: int
    detected_count: int
    detection_rate: float | None
    expected_converge_total: int
    false_escalation_count: int
    false_escalation_rate: float | None


@dataclass(frozen=True)
class ThresholdSweep:
    """Ordered operating points over the labeled case set."""

    case_set_version: str
    evaluator_version: str
    current_threshold: float
    points: tuple[OperatingPoint, ...]


def evaluate_scorecard(
    golden_set: LoadedTier3GoldenSet,
    params: AppConfig,
    *,
    threshold: float | None = None,
    incomplete_case_ids: Collection[str] = (),
) -> Scorecard:
    """Score every versioned case with the production deterministic functions.

    Args:
        golden_set: Validated P5-01 manifest and recorded EvidenceBundle v2
            fixtures.
        params: Validated project configuration (Tier 3 thresholds and rating
            brackets).
        threshold: Divergence threshold to evaluate. Defaults to the configured
            provisional `tier3.divergence_threshold`.
        incomplete_case_ids: Case IDs with no usable recorded verdicts (for
            example, a failed Stage 4 execution). They are reported as
            incomplete and excluded from both divergence denominators.

    Returns:
        A deterministic scorecard with explicit denominators.

    Raises:
        ValueError: If the threshold is out of range or an incomplete-case ID
            does not identify a case in the set.
    """
    resolved_threshold = (
        params.tier3.divergence_threshold if threshold is None else threshold
    )
    _validate_threshold(resolved_threshold)

    case_ids = {loaded.record.case_id for loaded in golden_set.cases}
    unknown_incomplete = set(incomplete_case_ids) - case_ids
    if unknown_incomplete:
        raise ValueError(
            "Unknown incomplete case IDs: " + ", ".join(sorted(unknown_incomplete))
        )
    incomplete = frozenset(incomplete_case_ids)

    case_evaluations = tuple(
        _evaluate_case(loaded, params, resolved_threshold, incomplete)
        for loaded in golden_set.cases
    )

    expected_diverge = tuple(
        case
        for case in case_evaluations
        if case.expected == "expected_diverge" and case.complete
    )
    expected_converge = tuple(
        case
        for case in case_evaluations
        if case.expected == "expected_converge" and case.complete
    )
    detected = tuple(case for case in expected_diverge if case.threshold_flagged)
    false_escalations = tuple(
        case for case in expected_converge if case.threshold_flagged
    )

    return Scorecard(
        case_set_version=golden_set.set_version,
        evaluator_version=EVALUATOR_VERSION,
        threshold=resolved_threshold,
        cases=case_evaluations,
        expected_diverge_total=len(expected_diverge),
        detected_count=len(detected),
        detection_rate=_rate(len(detected), len(expected_diverge)),
        expected_converge_total=len(expected_converge),
        false_escalation_count=len(false_escalations),
        false_escalation_rate=_rate(
            len(false_escalations), len(expected_converge)
        ),
        incomplete_case_ids=tuple(
            case.case_id for case in case_evaluations if not case.complete
        ),
        limitations=_LIMITATIONS,
    )


def assess_candidate(
    scorecard: Scorecard,
    *,
    approved_detection_bar: float | None = None,
    max_false_escalation_rate: float | None = None,
) -> CandidateAssessment:
    """Return a promotion-readiness disposition for a scorecard.

    No numeric bar is selected here. When either approved criterion is absent,
    the candidate stays not promotion-ready with the
    `final_criterion_not_approved` blocker. A collapsed candidate that detects
    zero expected-diverge cases is always blocked by
    `no_expected_diverge_detected`.
    """
    blockers: list[str] = []

    if scorecard.incomplete_case_ids:
        blockers.append("incomplete_cases")
    if scorecard.expected_diverge_total == 0:
        blockers.append("no_expected_diverge_cases")
    if scorecard.detected_count == 0:
        blockers.append("no_expected_diverge_detected")

    approved_bar_missing = approved_detection_bar is None
    false_limit_missing = max_false_escalation_rate is None
    if approved_bar_missing or false_limit_missing:
        blockers.append("final_criterion_not_approved")
    else:
        assert approved_detection_bar is not None
        assert max_false_escalation_rate is not None
        _validate_rate("approved_detection_bar", approved_detection_bar)
        _validate_rate("max_false_escalation_rate", max_false_escalation_rate)
        if (
            scorecard.detection_rate is None
            or scorecard.detection_rate < approved_detection_bar
        ):
            blockers.append("detection_below_approved_bar")
        if (
            scorecard.false_escalation_rate is None
            or scorecard.false_escalation_rate > max_false_escalation_rate
        ):
            blockers.append("false_escalation_above_approved_limit")

    return CandidateAssessment(
        promotion_ready=not blockers,
        blockers=tuple(blockers),
    )


def sweep_thresholds(
    golden_set: LoadedTier3GoldenSet,
    params: AppConfig,
    *,
    thresholds: Sequence[float] = DEFAULT_SWEEP_THRESHOLDS,
    incomplete_case_ids: Collection[str] = (),
) -> ThresholdSweep:
    """Return an ordered operating-point sweep over the labeled case set."""
    if not thresholds:
        raise ValueError("At least one sweep threshold is required.")
    seen: set[float] = set()
    points: list[OperatingPoint] = []
    for threshold in thresholds:
        _validate_threshold(threshold)
        if threshold in seen:
            raise ValueError(f"Duplicate sweep threshold: {threshold!r}.")
        seen.add(threshold)
        scorecard = evaluate_scorecard(
            golden_set,
            params,
            threshold=threshold,
            incomplete_case_ids=incomplete_case_ids,
        )
        points.append(
            OperatingPoint(
                threshold=threshold,
                expected_diverge_total=scorecard.expected_diverge_total,
                detected_count=scorecard.detected_count,
                detection_rate=scorecard.detection_rate,
                expected_converge_total=scorecard.expected_converge_total,
                false_escalation_count=scorecard.false_escalation_count,
                false_escalation_rate=scorecard.false_escalation_rate,
            )
        )

    return ThresholdSweep(
        case_set_version=golden_set.set_version,
        evaluator_version=EVALUATOR_VERSION,
        current_threshold=params.tier3.divergence_threshold,
        points=tuple(points),
    )


def _evaluate_case(
    loaded: LoadedTier3GoldenCase,
    params: AppConfig,
    threshold: float,
    incomplete: frozenset[str],
) -> CaseEvaluation:
    """Score one case, treating missing verdicts as incomplete."""
    record = loaded.record
    verdict_map = loaded.bundle.persona_verdicts
    if record.case_id in incomplete or verdict_map is None:
        return CaseEvaluation(
            case_id=record.case_id,
            case_class=record.case_class,
            expected=record.expected_divergence,
            complete=False,
            divergence=None,
            confidence=None,
            threshold_flagged=None,
            escalation_status=None,
            review_reasons=(),
            expected_review_reasons=record.expected_review_reasons,
            expected_matched=None,
        )

    verdicts = tuple(verdict_map[persona] for persona in sorted(CANONICAL_PERSONAS))
    divergence = compute_divergence(verdicts)
    confidence = compute_tier1_confidence(
        loaded.bundle,
        params.tier3.tier1_confidence_proxy,
        band_dispersion_ref=params.tier3.band_dispersion_ref,
        thresholds=params.rating_thresholds,
    )
    flagged = divergence_reaches_threshold(divergence, threshold)
    escalation = evaluate_escalation(
        EscalationInputs(
            verdicts=verdicts,
            divergence=divergence,
            divergence_threshold=threshold,
            tier1_confidence=confidence,
            tier1_confidence_threshold=params.tier3.tier1_confidence_threshold,
        )
    )
    observed: ExpectedDivergence = (
        "expected_diverge" if flagged else "expected_converge"
    )

    return CaseEvaluation(
        case_id=record.case_id,
        case_class=record.case_class,
        expected=record.expected_divergence,
        complete=True,
        divergence=divergence,
        confidence=confidence,
        threshold_flagged=flagged,
        escalation_status=escalation.status,
        review_reasons=escalation.reasons,
        expected_review_reasons=record.expected_review_reasons,
        expected_matched=observed == record.expected_divergence,
    )


def _rate(numerator: int, denominator: int) -> float | None:
    """Return a rate, or `None` when the denominator is empty."""
    if denominator == 0:
        return None
    return numerator / denominator


def _validate_threshold(threshold: float) -> None:
    """Reject thresholds that cannot be compared in `[0, 1]`."""
    if not math.isfinite(threshold) or not 0.0 <= threshold <= 1.0:
        raise ValueError(
            f"Divergence threshold must be finite and in [0.0, 1.0]; got {threshold!r}."
        )


def _validate_rate(name: str, value: float) -> None:
    """Reject approved rates outside `[0, 1]`."""
    if not math.isfinite(value) or not 0.0 <= value <= 1.0:
        raise ValueError(f"{name} must be finite and in [0.0, 1.0]; got {value!r}.")


def main(argv: Sequence[str] | None = None) -> int:
    """Print the current-threshold scorecard and threshold sweep as JSON."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Offline Tier 3 divergence scorecard and threshold sweep."
    )
    parser.add_argument(
        "--manifest",
        default=str(_REPO_ROOT / "tests" / "fixtures" / "tier3_golden_manifest.json"),
        help="Path to the versioned Tier 3 golden manifest.",
    )
    args = parser.parse_args(argv)

    golden_set = load_tier3_golden_set(args.manifest)
    params = load_params(_REPO_ROOT / "params.yaml")
    scorecard = evaluate_scorecard(
        golden_set,
        params,
        threshold=APPROVED_DIVERGENCE_THRESHOLD,
    )
    assessment = assess_candidate(
        scorecard,
        approved_detection_bar=APPROVED_DETECTION_BAR,
        max_false_escalation_rate=APPROVED_MAX_FALSE_ESCALATION_RATE,
    )
    sweep = sweep_thresholds(golden_set, params)

    print(
        json.dumps(
            {
                "scorecard": asdict(scorecard),
                "assessment": asdict(assessment),
                "sweep": asdict(sweep),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
