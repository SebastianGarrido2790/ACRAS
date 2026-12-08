"""Bounded, explicit Tier 3 candidate qualification runner (P5-03 / T3G-T05).

Governed by:
    INV-6: every model call routes through the existing gateway; this module
        imports no provider SDK and opens no direct HTTP path.
    INV-9/INV-10: results are decision-support evidence only; no loan is
        approved, and no candidate is promoted or served here.
    P5-T3-05/06/09: a changed prompt/model candidate needs a versioned,
        bounded, gateway-routed evaluation before it is called
        promotion-ready; routine CI makes no provider calls.
    P5-T3-07/08 and the Phase 5 Stage 3 decision: the divergence operating
        point is `0.50`, with 7/7 detection and 0/13 false escalation on the
        authored `tier3-golden-v1` set.

The runner evaluates the approved 20-case set sequentially through
``run_tier3``. Per case it enforces at most 6 gateway calls, 60 seconds, and
$0.05; it stops starting new cases at a $1.00 known-cost threshold, on unknown
cost, or on a per-case bound breach. The per-case cost check is post-run, so
the aggregate threshold is a best-effort stop, not a hard in-flight ceiling.
An optional ``--case-delay-s`` pause between cases and ``--call-delay-s`` pause
between persona calls support live-run rate-limit pacing without changing
per-case bounds or evaluated verdicts. ``--swap-providers`` runs the configured
fallback provider as primary for one explicitly authorized candidate run; the
swap is recorded in the candidate identity and ``params.yaml`` is unchanged.

Only validated structured verdicts and sanitized trace metadata are retained.
Raw prompts and completion text are not stored. The default CLI path is a
no-call plan; a live run requires ``--execute`` and an explicit budget
acknowledgement in addition to the owner's stage authorization.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from scripts.tier3_evaluation import (  # noqa: E402
    APPROVED_DETECTION_BAR,
    APPROVED_DIVERGENCE_THRESHOLD,
    APPROVED_MAX_FALSE_ESCALATION_RATE,
    assess_candidate,
    evaluate_scorecard,
)
from src.agents.orchestration.escalation import (  # noqa: E402
    EscalationReason,
    Tier3Status,
)
from src.agents.orchestration.graph import run_tier3  # noqa: E402
from src.agents.orchestration.trace import BoundName  # noqa: E402
from src.agents.persona_worker import GatewayCompleter  # noqa: E402
from src.config.loader import AppConfig, Tier3Config, load_params  # noqa: E402
from src.gateway.config import GatewayConfig  # noqa: E402
from src.gateway.contracts import GatewayRequest, GatewayResult  # noqa: E402
from src.gateway.service import GatewayService  # noqa: E402
from src.schemas.evidence_bundle import EvidenceBundle  # noqa: E402
from tests.evaluation_support import (  # noqa: E402
    ExpectedDivergence,
    LoadedTier3GoldenCase,
    LoadedTier3GoldenSet,
    load_tier3_golden_set,
)

CANDIDATE_EVALUATOR_VERSION = "tier3-candidate-eval-v1"
CANDIDATE_CORRELATION_PREFIX = "tier3-candidate-"
AGGREGATE_COST_STOP_USD = 1.00

APPROVED_CASE_LIMIT = 20
APPROVED_MAX_GATEWAY_CALLS_PER_CASE = 6
APPROVED_MAX_SECONDS_PER_CASE = 60.0
APPROVED_MAX_COST_PER_CASE_USD = 0.05

#: Optional live-run pacing between cases; it does not alter per-case bounds.
MAX_CASE_DELAY_S = 60.0

#: Optional live-run pacing between persona calls; serializes the concurrent
#: fan-out so a burst does not trip a provider per-minute quota.
MAX_CALL_DELAY_S = 30.0

_LIMITATIONS: tuple[str, ...] = (
    "Authored synthetic cases are not a representative population sample; no "
    "population-calibration or production-quality claim is made.",
    "The result is candidate-specific and does not authorize a provider, "
    "prompt, model, artifact, or serving change.",
    "The $1.00 aggregate threshold is a best-effort stop checked between "
    "cases; it is not a hard in-flight spend ceiling.",
    "Only validated structured verdicts and sanitized metadata are retained; "
    "raw prompts and completion text are not stored.",
)


class PacedGateway:
    """Serialize and space persona calls to reduce provider rate-limit bursts.

    Tier 3 fans out the three persona calls concurrently. This wrapper takes a
    lock so only one call is in flight and sleeps until ``delay_s`` has elapsed
    since the previous call ended. It changes timing only; requests and verdicts
    are unchanged, and it never bypasses the gateway.
    """

    def __init__(
        self,
        inner: GatewayCompleter,
        delay_s: float,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._inner = inner
        self._delay_s = delay_s
        self._clock = clock
        self._sleep = sleep
        self._lock = threading.Lock()
        self._last_end: float | None = None

    def complete(self, request: GatewayRequest) -> GatewayResult:
        if self._delay_s <= 0.0:
            return self._inner.complete(request)
        with self._lock:
            if self._last_end is not None:
                remaining = self._delay_s - (self._clock() - self._last_end)
                if remaining > 0.0:
                    self._sleep(remaining)
            try:
                return self._inner.complete(request)
            finally:
                self._last_end = self._clock()


@dataclass(frozen=True)
class CandidateIdentity:
    """Reproducible identity of the evaluated candidate configuration."""

    git_commit: str
    prompt_version: str
    config_version: str
    primary_provider: str
    primary_model: str
    fallback_provider: str
    fallback_model: str


@dataclass(frozen=True)
class CandidateCaseResult:
    """Sanitized per-case outcome for one candidate evaluation."""

    case_id: str
    expected: ExpectedDivergence
    status: Tier3Status
    complete: bool
    divergence: float | None
    confidence: float | None
    review_reasons: tuple[EscalationReason, ...]
    expected_review_reasons: tuple[EscalationReason, ...]
    gateway_calls: int
    provider_attempts: int
    total_tokens: int
    cost_usd: float | None
    cost_unknown: bool
    fallback_used: bool
    bounds_breached: tuple[BoundName, ...]
    repair_used: bool


@dataclass(frozen=True)
class CandidateEvaluation:
    """Versioned, bounded candidate evidence record and readiness disposition."""

    candidate: CandidateIdentity
    case_set_version: str
    evaluator_version: str
    aggregate_cost_stop_usd: float
    cases: tuple[CandidateCaseResult, ...]
    cases_attempted: int
    cases_completed: int
    cases_failed: int
    expected_diverge_total: int
    detected_count: int
    detection_rate: float | None
    expected_converge_total: int
    false_escalation_count: int
    false_escalation_rate: float | None
    total_gateway_calls: int
    total_provider_attempts: int
    total_tokens: int
    total_cost_usd: float | None
    cost_unknown: bool
    fallback_used: bool
    stopped_reason: str | None
    promotion_ready: bool
    blockers: tuple[str, ...]
    limitations: tuple[str, ...]


def run_candidate_evaluation(
    golden_set: LoadedTier3GoldenSet,
    params: AppConfig,
    gateway: GatewayCompleter,
    identity: CandidateIdentity,
    *,
    aggregate_cost_stop_usd: float = AGGREGATE_COST_STOP_USD,
    clock: Callable[[], float] = time.perf_counter,
    sleep: Callable[[float], None] = time.sleep,
    case_delay_s: float = 0.0,
    call_delay_s: float = 0.0,
) -> CandidateEvaluation:
    """Evaluate the candidate over the versioned cases with bounded calls.

    Args:
        golden_set: Validated versioned Tier 3 cases. At most 20 are allowed.
        params: Validated project configuration; per-case caps must not exceed
            the approved bounds.
        gateway: Gateway-routed completer (real service or a test double).
        identity: Candidate commit and prompt/config/model identity.
        aggregate_cost_stop_usd: Best-effort stop after known spend reaches this
            value. Defaults to the approved `$1.00`.
        clock: Monotonic clock used by each per-case Timeout bound.
        sleep: Injected sleep used only for optional inter-case pacing.
        case_delay_s: Optional pause between completed cases to respect provider
            rate limits. It is outside the per-case call/time/cost bounds and
            does not change the evaluated verdicts.
        call_delay_s: Optional pause between persona calls inside a case. It
            serializes the concurrent fan-out, is included in the per-case time
            bound, and does not change the evaluated verdicts.

    Returns:
        A sanitized candidate evaluation; no raw completion text is retained.

    Raises:
        ValueError: If the case set exceeds 20 cases, the configured per-case
            caps exceed the approved bounds, or the case delay is out of range.
    """
    if len(golden_set.cases) > APPROVED_CASE_LIMIT:
        raise ValueError(
            f"Candidate evaluation allows at most {APPROVED_CASE_LIMIT} cases; "
            f"got {len(golden_set.cases)}."
        )
    _validate_budget(params.tier3, aggregate_cost_stop_usd)
    if not 0.0 <= case_delay_s <= MAX_CASE_DELAY_S:
        raise ValueError(
            f"case_delay_s must be between 0.0 and {MAX_CASE_DELAY_S}; got {case_delay_s!r}."
        )
    if not 0.0 <= call_delay_s <= MAX_CALL_DELAY_S:
        raise ValueError(
            f"call_delay_s must be between 0.0 and {MAX_CALL_DELAY_S}; got {call_delay_s!r}."
        )

    paced_gateway: GatewayCompleter = (
        PacedGateway(gateway, call_delay_s, sleep=sleep) if call_delay_s > 0.0 else gateway
    )

    case_results: list[CandidateCaseResult] = []
    candidate_bundles: dict[str, EvidenceBundle] = {}
    incomplete_ids: list[str] = []
    total_known_cost = 0.0
    total_gateway_calls = 0
    total_provider_attempts = 0
    total_tokens = 0
    cost_unknown = False
    fallback_used = False
    stopped_reason: str | None = None

    for index, loaded in enumerate(golden_set.cases):
        case_id = loaded.record.case_id
        if stopped_reason is not None:
            incomplete_ids.append(case_id)
            continue

        outcome = run_tier3(
            loaded.bundle,
            paced_gateway,
            params.tier3,
            f"{CANDIDATE_CORRELATION_PREFIX}{case_id}",
            rating_thresholds=params.rating_thresholds,
            clock=clock,
        )
        trace = outcome.trace
        attempts = trace.provider_events
        case_fallback = any(event.fallback_used for event in attempts)
        case_complete = outcome.status != "incomplete" and len(trace.divergence_inputs) == 3
        result = CandidateCaseResult(
            case_id=case_id,
            expected=loaded.record.expected_divergence,
            status=outcome.status,
            complete=case_complete,
            divergence=trace.divergence,
            confidence=trace.tier1_confidence,
            review_reasons=outcome.reasons,
            expected_review_reasons=loaded.record.expected_review_reasons,
            gateway_calls=trace.bounds.gateway_calls,
            provider_attempts=len(attempts),
            total_tokens=trace.bounds.total_tokens,
            cost_usd=trace.bounds.total_cost_usd,
            cost_unknown=trace.bounds.cost_unknown,
            fallback_used=case_fallback,
            bounds_breached=trace.bounds.breached,
            repair_used=any(persona.repair_used for persona in trace.persona_results),
        )
        case_results.append(result)

        if case_complete:
            candidate_bundles[case_id] = loaded.bundle.model_copy(
                update={
                    "persona_verdicts": {
                        verdict.persona: verdict for verdict in trace.divergence_inputs
                    }
                }
            )
        else:
            incomplete_ids.append(case_id)

        total_gateway_calls += result.gateway_calls
        total_provider_attempts += result.provider_attempts
        total_tokens += result.total_tokens
        fallback_used = fallback_used or case_fallback

        if result.cost_usd is None:
            cost_unknown = True
            stopped_reason = "cost_unknown"
        else:
            total_known_cost += result.cost_usd
            if result.bounds_breached:
                stopped_reason = "per_case_bound_breach"
            elif total_known_cost >= aggregate_cost_stop_usd:
                stopped_reason = "aggregate_cost_stop"

        if stopped_reason is None and case_delay_s > 0.0 and index < len(golden_set.cases) - 1:
            sleep(case_delay_s)

    candidate_cases = tuple(
        LoadedTier3GoldenCase(
            record=loaded.record,
            bundle=candidate_bundles.get(loaded.record.case_id, loaded.bundle),
        )
        for loaded in golden_set.cases
    )
    candidate_set = LoadedTier3GoldenSet(
        set_version=golden_set.set_version,
        cases=candidate_cases,
    )
    scorecard = evaluate_scorecard(
        candidate_set,
        params,
        threshold=APPROVED_DIVERGENCE_THRESHOLD,
        incomplete_case_ids=set(incomplete_ids),
    )
    assessment = assess_candidate(
        scorecard,
        approved_detection_bar=APPROVED_DETECTION_BAR,
        max_false_escalation_rate=APPROVED_MAX_FALSE_ESCALATION_RATE,
    )

    blockers = list(assessment.blockers)
    if cost_unknown:
        blockers.append("unknown_cost")
    if fallback_used:
        blockers.append("fallback_provider_used")
    if stopped_reason == "per_case_bound_breach":
        blockers.append("per_case_bound_breach")
    if stopped_reason == "aggregate_cost_stop":
        blockers.append("aggregate_cost_stop_reached")

    cases_completed = sum(1 for case in case_results if case.complete)
    return CandidateEvaluation(
        candidate=identity,
        case_set_version=golden_set.set_version,
        evaluator_version=CANDIDATE_EVALUATOR_VERSION,
        aggregate_cost_stop_usd=aggregate_cost_stop_usd,
        cases=tuple(case_results),
        cases_attempted=len(case_results),
        cases_completed=cases_completed,
        cases_failed=len(case_results) - cases_completed,
        expected_diverge_total=scorecard.expected_diverge_total,
        detected_count=scorecard.detected_count,
        detection_rate=scorecard.detection_rate,
        expected_converge_total=scorecard.expected_converge_total,
        false_escalation_count=scorecard.false_escalation_count,
        false_escalation_rate=scorecard.false_escalation_rate,
        total_gateway_calls=total_gateway_calls,
        total_provider_attempts=total_provider_attempts,
        total_tokens=total_tokens,
        total_cost_usd=None if cost_unknown else total_known_cost,
        cost_unknown=cost_unknown,
        fallback_used=fallback_used,
        stopped_reason=stopped_reason,
        promotion_ready=assessment.promotion_ready and not blockers,
        blockers=tuple(blockers),
        limitations=_LIMITATIONS,
    )


def _validate_budget(config: Tier3Config, aggregate_cost_stop_usd: float) -> None:
    """Refuse a run whose caps exceed the approved Stage 4 budget."""
    if not 0.0 < aggregate_cost_stop_usd <= AGGREGATE_COST_STOP_USD:
        raise ValueError(
            "aggregate_cost_stop_usd must be > 0.0 and <= the approved "
            f"${AGGREGATE_COST_STOP_USD:.2f}; got {aggregate_cost_stop_usd!r}."
        )
    if config.max_gateway_calls_per_report > APPROVED_MAX_GATEWAY_CALLS_PER_CASE:
        raise ValueError("Configured gateway-call cap exceeds the approved per-case bound.")
    if config.report_timeout_s > APPROVED_MAX_SECONDS_PER_CASE:
        raise ValueError("Configured wall-clock cap exceeds the approved per-case bound.")
    if config.cost_cap_usd_per_report > APPROVED_MAX_COST_PER_CASE_USD:
        raise ValueError("Configured cost cap exceeds the approved per-case bound.")


def swap_gateway_providers(config: GatewayConfig) -> GatewayConfig:
    """Return a copy with primary and fallback settings exchanged.

    Used only by an explicitly authorized candidate run. ``params.yaml`` and the
    production routing are unchanged; the candidate identity records the swap.
    """
    return config.model_copy(update={"primary": config.fallback, "fallback": config.primary})


def resolve_candidate_identity(
    params: AppConfig, *, swap_providers: bool = False
) -> CandidateIdentity:
    """Resolve the candidate commit, prompt digest, and provider/model pins.

    Args:
        params: Validated project configuration.
        swap_providers: Use the fallback settings as primary and vice versa for
            this run only; recorded in the returned identity.

    Raises:
        RuntimeError: If the working tree is dirty or the gateway config is
            absent, because a provider-backed run would not be reproducible.
    """
    if params.gateway is None:
        raise RuntimeError("Gateway configuration is required for a candidate run.")
    gateway = swap_gateway_providers(params.gateway) if swap_providers else params.gateway
    commit = _git_output("rev-parse", "HEAD")
    dirty = _git_output("status", "--porcelain")
    if dirty:
        raise RuntimeError(
            "Refusing a provider-backed run with a dirty working tree; commit "
            "or stash changes so the candidate identity is reproducible."
        )
    return CandidateIdentity(
        git_commit=commit,
        prompt_version=prompt_digest(),
        config_version=params.tier3.calibration,
        primary_provider=gateway.primary.provider,
        primary_model=gateway.primary.model,
        fallback_provider=gateway.fallback.provider,
        fallback_model=gateway.fallback.model,
    )


def prompt_digest() -> str:
    """Return a stable SHA-256 digest of the Tier 3 prompt modules."""
    digest = hashlib.sha256()
    for name in ("digest", "cro", "growth", "capital"):
        path = _REPO_ROOT / "src" / "agents" / "prompts" / f"{name}.py"
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def _git_output(*args: str) -> str:
    """Return stripped git output for one read-only command."""
    return subprocess.check_output(["git", *args], cwd=_REPO_ROOT, text=True).strip()


def main(argv: Sequence[str] | None = None) -> int:
    """Run a no-call plan by default; a live run needs explicit flags."""
    import argparse

    parser = argparse.ArgumentParser(description="Bounded Tier 3 candidate qualification runner.")
    parser.add_argument(
        "--manifest",
        default=str(_REPO_ROOT / "tests" / "fixtures" / "tier3_golden_manifest.json"),
    )
    parser.add_argument("--output", help="Optional path for the JSON evidence record.")
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Perform live gateway calls. Requires --acknowledge-budget 1.00.",
    )
    parser.add_argument(
        "--acknowledge-budget",
        type=float,
        default=None,
        help="Must equal 1.00 to confirm the approved aggregate stop threshold.",
    )
    parser.add_argument(
        "--case-delay-s",
        type=float,
        default=0.0,
        help=(
            "Optional pause between cases for live-run rate-limit pacing. "
            f"Allowed range 0-{MAX_CASE_DELAY_S:g}; default 0."
        ),
    )
    parser.add_argument(
        "--call-delay-s",
        type=float,
        default=0.0,
        help=(
            "Optional pause between persona calls inside each case for live-run "
            f"rate-limit pacing. Allowed range 0-{MAX_CALL_DELAY_S:g}; default 0."
        ),
    )
    parser.add_argument(
        "--swap-providers",
        action="store_true",
        help=(
            "Use the configured fallback provider as primary for this run only. "
            "The swap is recorded in the candidate identity; params.yaml is unchanged."
        ),
    )
    args = parser.parse_args(argv)

    golden_set = load_tier3_golden_set(args.manifest)
    params = load_params(_REPO_ROOT / "params.yaml")

    if not args.execute:
        plan = {
            "mode": "plan-only",
            "case_set_version": golden_set.set_version,
            "cases": len(golden_set.cases),
            "per_case": {
                "max_gateway_calls": APPROVED_MAX_GATEWAY_CALLS_PER_CASE,
                "max_seconds": APPROVED_MAX_SECONDS_PER_CASE,
                "max_cost_usd": APPROVED_MAX_COST_PER_CASE_USD,
            },
            "aggregate_cost_stop_usd": AGGREGATE_COST_STOP_USD,
            "case_delay_s": args.case_delay_s,
            "call_delay_s": args.call_delay_s,
            "swap_providers": args.swap_providers,
            "note": "No provider call was made. Pass --execute to authorize a run.",
        }
        print(json.dumps(plan, indent=2))
        return 0

    if args.acknowledge_budget != AGGREGATE_COST_STOP_USD:
        raise SystemExit(
            "--execute requires --acknowledge-budget 1.00 to confirm the "
            "approved aggregate stop threshold."
        )

    identity = resolve_candidate_identity(params, swap_providers=args.swap_providers)
    assert params.gateway is not None
    gateway_config = (
        swap_gateway_providers(params.gateway) if args.swap_providers else params.gateway
    )
    evaluation = run_candidate_evaluation(
        golden_set,
        params,
        GatewayService(gateway_config),
        identity,
        case_delay_s=args.case_delay_s,
        call_delay_s=args.call_delay_s,
    )
    payload = json.dumps(asdict(evaluation), indent=2)
    if args.output:
        Path(args.output).write_text(payload, encoding="utf-8")
    print(payload)
    return 0


if __name__ == "__main__":
    sys.exit(main())
