"""Offline tests for the P5-04 grounding qualification runner (Stage 5).

No provider SDK, network, credential, or live model is used. A scripted fake
gateway returns structured judge JSON or a typed ``GatewayError`` so the
manifest contract, deterministic baseline, judge validation, budget stops, and
sanitized reporting are exercised deterministically.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import asdict, replace
from pathlib import Path

import pytest
from pydantic import ValidationError

import scripts.evaluate_grounding_candidate as grounding
from scripts.evaluate_grounding_candidate import (
    AGGREGATE_COST_STOP_USD,
    EVALUATOR_VERSION,
    GROUNDING_APPROVED_CASE_COUNT,
    GroundingCandidateIdentity,
    build_judge_request,
    evaluate_deterministic,
    judge_prompt_digest,
    main,
    parse_judge_verdict,
    resolve_candidate_identity,
    run_grounding_qualification,
)
from src.config.loader import load_params
from src.gateway.contracts import (
    GatewayError,
    GatewayErrorCategory,
    GatewayRequest,
    GatewayResult,
    ProviderUsage,
)
from tests.evaluation_support import (
    GroundingClaimCase,
    GroundingDeterministicCheck,
    GroundingQualificationManifest,
    LoadedGroundingSet,
    load_grounding_set,
)

_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
_MANIFEST = _FIXTURES / "grounding_qualification_cases.json"

_IDENTITY = GroundingCandidateIdentity(
    git_commit="abc123",
    prompt_version="grounding-judge-v1:digest",
    primary_provider="gemini",
    primary_model="gemini-2.5-flash",
    fallback_provider="groq",
    fallback_model="openai/gpt-oss-20b",
)


def _loaded():
    return load_grounding_set(_MANIFEST)


def _manifest_data() -> dict:
    return json.loads(_MANIFEST.read_text(encoding="utf-8"))


def _verdict_json(verdict: str, citations: list[str]) -> str:
    return json.dumps(
        {"verdict": verdict, "citations": citations, "rationale": "synthetic check"}
    )


def _matching_contents(loaded=None) -> dict[str, str | GatewayError]:
    loaded = loaded or _loaded()
    return {
        case.record.case_id: _verdict_json(
            case.record.support_label, [case.record.evidence_fields[0]]
        )
        for case in loaded.cases
    }


class FakeGateway:
    """Scripted per-case judge responses that record outbound requests."""

    def __init__(
        self,
        contents: Mapping[str, str | GatewayError],
        *,
        cost_usd: float | None = 0.001,
        fallback_used: bool = False,
        total_tokens: int = 100,
    ) -> None:
        self.contents = dict(contents)
        self.cost_usd = cost_usd
        self.fallback_used = fallback_used
        self.total_tokens = total_tokens
        self.requests: list[GatewayRequest] = []

    def complete(self, request: GatewayRequest) -> GatewayResult:
        self.requests.append(request)
        case_id = request.correlation_id.removeprefix("grounding-")
        item = self.contents[case_id]
        if isinstance(item, GatewayError):
            raise item
        return GatewayResult(
            correlation_id=request.correlation_id,
            content=item,
            provider="fake-provider",
            model="fake-model",
            fallback_used=self.fallback_used,
            latency_ms=1.0,
            usage=ProviderUsage(
                prompt_tokens=10,
                completion_tokens=10,
                total_tokens=self.total_tokens,
            ),
            cost_usd=self.cost_usd,
        )


def _run(contents=None, gateway=None):
    loaded = _loaded()
    return run_grounding_qualification(
        loaded,
        gateway or FakeGateway(contents or _matching_contents(loaded)),
        _IDENTITY,
    )


# ---------------------------------------------------------------------------
# Manifest and case contract
# ---------------------------------------------------------------------------


def test_approved_manifest_loads_ten_balanced_cases() -> None:
    loaded = _loaded()
    labels = [case.record.support_label for case in loaded.cases]

    assert len(loaded.cases) == GROUNDING_APPROVED_CASE_COUNT
    assert labels.count("supported") == 5
    assert labels.count("unsupported") == 5
    assert len({case.record.case_id for case in loaded.cases}) == 10
    assert all(case.bundle.schema_version == "v2" for case in loaded.cases)


def test_duplicate_case_ids_are_refused() -> None:
    data = _manifest_data()
    data["cases"][-1]["case_id"] = data["cases"][0]["case_id"]

    with pytest.raises(ValidationError, match="unique"):
        GroundingQualificationManifest.model_validate(data)


def test_unbalanced_labels_are_refused() -> None:
    data = _manifest_data()
    data["cases"][0]["support_label"] = "unsupported"

    with pytest.raises(ValidationError, match="5 supported"):
        GroundingQualificationManifest.model_validate(data)


def test_case_count_mismatch_is_refused() -> None:
    data = _manifest_data()
    data["cases"] = data["cases"][:9]

    with pytest.raises(ValidationError, match="exactly 10"):
        GroundingQualificationManifest.model_validate(data)


def test_qualitative_claim_cannot_declare_a_check() -> None:
    data = _manifest_data()
    data["cases"][4]["claim_class"] = "qualitative"
    data["cases"][4]["deterministic_check"] = {
        "field": "pd_band.p90",
        "operator": "equals",
        "value": 0.012,
    }

    with pytest.raises(ValidationError, match="qualitative"):
        GroundingQualificationManifest.model_validate(data)


def test_numeric_claim_requires_a_check() -> None:
    data = _manifest_data()
    data["cases"][0]["deterministic_check"] = None

    with pytest.raises(ValidationError, match="require a deterministic check"):
        GroundingQualificationManifest.model_validate(data)


def test_check_field_must_be_in_evidence_fields() -> None:
    with pytest.raises(ValidationError, match="must appear in evidence_fields"):
        GroundingClaimCase.model_validate(
            {
                "case_id": "GR-X",
                "claim_text": "A claim long enough to validate.",
                "claim_class": "numeric",
                "support_label": "supported",
                "label_rationale": "synthetic",
                "bundle_fixture": "sc_01_bundle.json",
                "evidence_fields": ["credit_rating"],
                "deterministic_check": {
                    "field": "pd_band.p90",
                    "operator": "equals",
                    "value": 0.012,
                },
            }
        )


def test_missing_source_field_fails_closed(tmp_path: Path) -> None:
    data = _manifest_data()
    case = data["cases"][0]
    case["evidence_fields"] = ["pd_band.p99"]
    case["deterministic_check"]["field"] = "pd_band.p99"
    manifest = tmp_path / "grounding.json"
    manifest.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(ValueError, match="missing field"):
        load_grounding_set(manifest, fixture_dir=_FIXTURES)


# ---------------------------------------------------------------------------
# Deterministic baseline
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("case_id", "expected"),
    [
        ("GR-01", "supported"),
        ("GR-02", "supported"),
        ("GR-03", "supported"),
        ("GR-04", "supported"),
        ("GR-05", "unassessable"),
        ("GR-06", "unsupported"),
        ("GR-07", "unsupported"),
        ("GR-08", "unsupported"),
        ("GR-09", "unsupported"),
        ("GR-10", "unassessable"),
    ],
)
def test_deterministic_baseline_matches_authored_labels(
    case_id: str, expected: str
) -> None:
    loaded = _loaded()
    case = next(case for case in loaded.cases if case.record.case_id == case_id)

    assert evaluate_deterministic(case) == expected


def test_deterministic_baseline_is_stable() -> None:
    loaded = _loaded()
    first = [evaluate_deterministic(case) for case in loaded.cases]
    second = [evaluate_deterministic(case) for case in loaded.cases]

    assert first == second


def test_ordered_comparisons_are_supported() -> None:
    loaded = _loaded()
    case = loaded.cases[0]
    original = case.record.deterministic_check
    assert original is not None

    gte = replace(
        case,
        record=case.record.model_copy(
            update={
                "deterministic_check": GroundingDeterministicCheck(
                    field="pd_band.p90", operator="gte", value=0.01
                )
            }
        ),
    )
    lte = replace(
        case,
        record=case.record.model_copy(
            update={
                "deterministic_check": GroundingDeterministicCheck(
                    field="pd_band.p90", operator="lte", value=0.01
                )
            }
        ),
    )

    assert evaluate_deterministic(gte) == "supported"
    assert evaluate_deterministic(lte) == "unsupported"


# ---------------------------------------------------------------------------
# Judge output validation
# ---------------------------------------------------------------------------


def test_valid_judge_verdict_is_parsed() -> None:
    verdict = parse_judge_verdict(
        _verdict_json("unsupported", ["credit_rating"]), ("credit_rating",)
    )

    assert verdict.verdict == "unsupported"
    assert verdict.citations == ("credit_rating",)


def test_uncertain_verdict_may_have_no_citation() -> None:
    verdict = parse_judge_verdict(_verdict_json("uncertain", []), ("credit_rating",))

    assert verdict.verdict == "uncertain"


@pytest.mark.parametrize(
    ("content", "match"),
    [
        ("not json", "valid JSON"),
        (json.dumps({"verdict": "yes"}), "verdict schema"),
        (_verdict_json("supported", ["unknown.field"]), "not supplied"),
        (_verdict_json("supported", []), "without a citation"),
    ],
)
def test_invalid_judge_output_is_rejected(content: str, match: str) -> None:
    with pytest.raises(grounding.JudgeOutputError, match=match):
        parse_judge_verdict(content, ("credit_rating",))


def test_judge_request_is_bounded_and_hides_the_label() -> None:
    loaded = _loaded()
    case = next(case for case in loaded.cases if case.record.case_id == "GR-06")

    request = build_judge_request(case)
    body = "\n".join(message.content for message in request.messages)

    assert request.max_tokens == 512
    assert request.temperature == 0.0
    assert request.json_mode is True
    assert case.record.claim_text in body
    assert case.record.label_rationale not in body
    assert "support_label" not in body


# ---------------------------------------------------------------------------
# Runner behavior and budget stops
# ---------------------------------------------------------------------------


def test_complete_matching_run_reports_clean_counts() -> None:
    evaluation = _run()

    assert evaluation.cases_attempted == 10
    assert evaluation.cases_completed == 10
    assert evaluation.cases_incomplete == 0
    assert evaluation.complete is True
    assert evaluation.stopped_reason is None
    assert evaluation.judge_missed_support_count == 0
    assert evaluation.judge_false_support_count == 0
    assert evaluation.judge_uncertain_count == 0
    assert evaluation.deterministic_missed_support_count == 0
    assert evaluation.deterministic_false_support_count == 0
    assert evaluation.deterministic_unassessable_count == 2
    assert evaluation.repeatability_measured is False
    assert evaluation.total_latency_ms == pytest.approx(10.0)
    assert all(case.latency_ms == pytest.approx(1.0) for case in evaluation.cases)


def test_judge_disagreements_are_counted_with_explicit_denominators() -> None:
    loaded = _loaded()
    contents = _matching_contents(loaded)
    contents["GR-01"] = _verdict_json("unsupported", ["pd_band.p90"])
    contents["GR-06"] = _verdict_json("supported", ["pd_band.p90"])

    evaluation = _run(contents)

    assert evaluation.judge_missed_support_count == 1
    assert evaluation.judge_false_support_count == 1
    assert evaluation.judge_missed_support_rate == pytest.approx(1 / 5)
    assert evaluation.judge_false_support_rate == pytest.approx(1 / 5)


def test_uncertain_verdict_is_reported_separately() -> None:
    contents = _matching_contents()
    contents["GR-05"] = _verdict_json("uncertain", [])

    evaluation = _run(contents)

    assert evaluation.judge_uncertain_count == 1
    assert evaluation.judge_missed_support_count == 1
    assert evaluation.complete is True


def test_invalid_judge_output_stops_the_run() -> None:
    contents = _matching_contents()
    contents["GR-04"] = "not json"

    evaluation = _run(contents)

    assert evaluation.cases_attempted == 4
    assert evaluation.cases_completed == 3
    assert evaluation.cases_incomplete == 1
    assert evaluation.stopped_reason == "invalid_output"
    assert evaluation.complete is False
    assert evaluation.cases[-1].failure_reason is not None


def test_gateway_failure_stops_the_run() -> None:
    contents = _matching_contents()
    contents["GR-03"] = GatewayError(
        GatewayErrorCategory.PROVIDER_UNAVAILABLE,
        "unavailable",
        provider="fake-provider",
    )

    evaluation = _run(contents)

    assert evaluation.cases_attempted == 3
    assert evaluation.stopped_reason == "gateway_failure"
    assert evaluation.complete is False
    assert evaluation.cases[-1].judge_status == "gateway_failure"
    assert evaluation.cases[-1].provider_attempts == 1


def test_dual_provider_failure_records_two_attempts() -> None:
    contents = _matching_contents()
    contents["GR-01"] = GatewayError(
        GatewayErrorCategory.DUAL_PROVIDER_FAILURE,
        "both failed",
    )

    evaluation = _run(contents)

    assert evaluation.cases[-1].provider_attempts == 2


def test_unknown_cost_stops_the_run_before_the_next_case() -> None:
    loaded = _loaded()
    evaluation = _run(
        _matching_contents(loaded),
        gateway=FakeGateway(_matching_contents(loaded), cost_usd=None),
    )

    assert evaluation.cases_attempted == 1
    assert evaluation.cost_unknown is True
    assert evaluation.stopped_reason == "cost_unknown"
    assert evaluation.complete is False


def test_aggregate_cost_stop_is_checked_between_cases() -> None:
    loaded = _loaded()
    evaluation = _run(
        _matching_contents(loaded),
        gateway=FakeGateway(_matching_contents(loaded), cost_usd=0.30),
    )

    assert evaluation.cases_attempted == 2
    assert evaluation.stopped_reason == "aggregate_cost_stop"
    assert evaluation.total_cost_usd == pytest.approx(0.60)
    assert evaluation.complete is False


def test_fallback_is_recorded_without_stopping() -> None:
    loaded = _loaded()
    evaluation = _run(
        _matching_contents(loaded),
        gateway=FakeGateway(_matching_contents(loaded), fallback_used=True),
    )

    assert evaluation.complete is True
    assert evaluation.fallback_used is True
    assert evaluation.total_provider_attempts == 20
    assert all(case.provider_attempts == 2 for case in evaluation.cases)


def test_over_case_limit_is_refused() -> None:
    loaded = _loaded()
    oversized = LoadedGroundingSet(
        set_version=loaded.set_version,
        cases=tuple(loaded.cases[0] for _ in range(11)),
    )

    with pytest.raises(ValueError, match="at most 10"):
        run_grounding_qualification(oversized, FakeGateway({}), _IDENTITY)


def test_over_approved_aggregate_stop_is_refused() -> None:
    with pytest.raises(ValueError, match="aggregate_cost_stop_usd"):
        run_grounding_qualification(
            _loaded(),
            FakeGateway({}),
            _IDENTITY,
            aggregate_cost_stop_usd=AGGREGATE_COST_STOP_USD + 0.01,
        )


# ---------------------------------------------------------------------------
# CLI, identity, and sanitization
# ---------------------------------------------------------------------------


def test_plan_mode_makes_no_calls(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 0
    plan = json.loads(capsys.readouterr().out)

    assert plan["mode"] == "plan-only"
    assert plan["cases"] == 10
    assert plan["budget"]["aggregate_cost_stop_usd"] == 0.50


def test_execute_requires_budget_acknowledgement() -> None:
    with pytest.raises(SystemExit, match="acknowledge-budget 0.50"):
        main(["--execute"])


def test_dirty_working_tree_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_git(*args: str) -> str:
        return "abc123" if args[0] == "rev-parse" else " M scripts/x.py"

    monkeypatch.setattr(grounding, "_git_output", fake_git)

    with pytest.raises(RuntimeError, match="dirty working tree"):
        resolve_candidate_identity(load_params(Path(__file__).parents[2] / "params.yaml"))


def test_identity_records_prompt_digest_and_provider_pins(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_git(*args: str) -> str:
        return "abc123" if args[0] == "rev-parse" else ""

    monkeypatch.setattr(grounding, "_git_output", fake_git)
    params = load_params(Path(__file__).parents[2] / "params.yaml")
    assert params.gateway is not None

    identity = resolve_candidate_identity(params)

    assert identity.git_commit == "abc123"
    assert judge_prompt_digest() in identity.prompt_version
    assert identity.primary_provider == params.gateway.primary.provider


def test_report_is_sanitized_and_emits_no_gate_status() -> None:
    payload = asdict(_run())

    assert "prompt" not in payload
    assert "completion" not in payload
    assert EVALUATOR_VERSION in payload["evaluator_version"]
    serialized = json.dumps(payload)
    assert "strict evidence-grounding classifier" not in serialized
    assert "promotion_ready" not in serialized
