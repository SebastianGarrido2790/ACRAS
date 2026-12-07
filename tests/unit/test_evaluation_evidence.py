"""Validation tests for the separate Phase 5 evaluation evidence contracts."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from src.agents.orchestration.divergence import compute_divergence
from src.agents.orchestration.escalation import (
    EscalationInputs,
    EscalationReason,
    evaluate_escalation,
)
from src.agents.orchestration.tier1_confidence import compute_tier1_confidence
from src.config.loader import load_params
from src.pipelines.training.promotion_gate import evaluate_promotion_gate
from src.schemas.evidence_bundle import DEFINED_DERIVATIONS
from src.tier1_ml.rating import map_pd_to_credit_rating
from src.tier2_simulation.ratios import compute_financial_ratios
from tests.evaluation_support import (
    load_tier1_gate_controls,
    load_tier3_golden_set,
)

FIXTURE_DIR = Path(__file__).parent.parent / "fixtures"


def _write_json(path: Path, data: dict[str, Any]) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def _tier1_controls() -> dict[str, Any]:
    return {
        "set_version": "tier1-controls-test-v1",
        "source_type": "synthetic_gate_control",
        "cases": [
            {
                "case_id": "T1-PASS",
                "scenario": "pass",
                "y_true": [0, 1],
                "y_prob": [0.01, 0.99],
                "expected_gate": "pass",
            },
            {
                "case_id": "T1-CALIBRATION-FAIL",
                "scenario": "calibration_failure",
                "y_true": [0, 0, 1, 1],
                "y_prob": [0.80, 0.90, 0.95, 0.99],
                "expected_gate": "block",
            },
            {
                "case_id": "T1-DISCRIMINATION-FAIL",
                "scenario": "discrimination_failure",
                "y_true": [0, 1],
                "y_prob": [0.03, 0.03],
                "expected_gate": "block",
            },
        ],
    }


def _tier3_manifest(cases: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return {
        "schema_version": "tier3-golden-v1",
        "set_version": "tier3-golden-test-v1",
        "cases": cases
        if cases is not None
        else [
            {
                "case_id": "SC-01",
                "bundle_fixture": "sc_01_bundle.json",
                "case_class": "converge",
                "expected_divergence": "expected_converge",
                "expected_review_reasons": [],
                "label_rationale": "Clear-converge control with aligned recommendations.",
                "source_type": "synthetic",
            }
        ],
    }


def test_tier1_control_set_loads_and_is_marked_synthetic(tmp_path: Path) -> None:
    controls_path = _write_json(tmp_path / "tier1-controls.json", _tier1_controls())

    controls = load_tier1_gate_controls(controls_path)

    assert controls.set_version == "tier1-controls-test-v1"
    assert controls.source_type == "synthetic_gate_control"
    assert [case.expected_gate for case in controls.cases] == ["pass", "block", "block"]


def test_committed_tier1_gate_control_asset_has_pass_and_both_block_scenarios() -> None:
    controls = load_tier1_gate_controls(FIXTURE_DIR / "tier1_gate_controls.json")

    assert controls.set_version == "tier1-gate-controls-v1"
    assert controls.source_type == "synthetic_gate_control"
    assert {case.scenario for case in controls.cases} == {
        "pass",
        "calibration_failure",
        "discrimination_failure",
    }
    assert {case.expected_gate for case in controls.cases} == {"pass", "block"}
    assert all(len(case.y_true) == len(case.y_prob) for case in controls.cases)
    assert all(set(case.y_true) == {0, 1} for case in controls.cases)
    assert all(0.0 <= probability <= 1.0 for case in controls.cases for probability in case.y_prob)


def test_committed_tier1_controls_match_their_gate_expectations() -> None:
    controls = load_tier1_gate_controls(FIXTURE_DIR / "tier1_gate_controls.json")
    params = load_params()

    for case in controls.cases:
        result = evaluate_promotion_gate(
            case.y_true,
            case.y_prob,
            brier_threshold=params.promotion_gate.brier_threshold,
            auc_threshold=params.promotion_gate.auc_threshold,
        )
        assert result.passed is (case.expected_gate == "pass"), case.case_id

        if case.scenario == "calibration_failure":
            assert result.discrimination.passed is True
            assert result.calibration.passed is False
        elif case.scenario == "discrimination_failure":
            assert result.calibration.passed is True
            assert result.discrimination.passed is False


@pytest.mark.parametrize(
    "case_update",
    [
        {"y_true": [0, 1], "y_prob": [0.5]},
        {"y_true": [0, 2], "y_prob": [0.1, 0.9]},
        {"y_true": [0, 1], "y_prob": [-0.1, 1.1]},
        {"y_true": [0, 1], "y_prob": [float("nan"), 0.9]},
        {"y_true": [], "y_prob": []},
    ],
)
def test_tier1_controls_reject_invalid_vectors(
    tmp_path: Path, case_update: dict[str, Any]
) -> None:
    data = _tier1_controls()
    data["cases"][0].update(case_update)
    controls_path = _write_json(tmp_path / "invalid-tier1-controls.json", data)

    with pytest.raises(ValidationError):
        load_tier1_gate_controls(controls_path)


def test_tier1_controls_reject_duplicate_case_ids(tmp_path: Path) -> None:
    data = _tier1_controls()
    data["cases"][1]["case_id"] = data["cases"][0]["case_id"]
    controls_path = _write_json(tmp_path / "duplicate-tier1-controls.json", data)

    with pytest.raises(ValidationError, match="unique"):
        load_tier1_gate_controls(controls_path)


def test_tier1_controls_require_version_metadata(tmp_path: Path) -> None:
    data = _tier1_controls()
    data.pop("set_version")
    controls_path = _write_json(tmp_path / "unversioned-tier1-controls.json", data)

    with pytest.raises(ValidationError):
        load_tier1_gate_controls(controls_path)


def test_tier3_manifest_loads_referenced_v2_bundle_and_preserves_order(
    tmp_path: Path,
) -> None:
    manifest_data = _tier3_manifest(
        [
            {
                "case_id": "CASE-B",
                "bundle_fixture": "sc_01_bundle.json",
                "case_class": "converge",
                "expected_divergence": "expected_converge",
                "expected_review_reasons": [],
                "label_rationale": "Converge control.",
                "source_type": "synthetic",
            },
            {
                "case_id": "CASE-A",
                "bundle_fixture": "sc_02_bundle.json",
                "case_class": "diverge",
                "expected_divergence": "expected_diverge",
                "expected_review_reasons": ["divergence_threshold"],
                "label_rationale": "Engineered-divergence control.",
                "source_type": "synthetic",
            },
        ]
    )
    manifest_path = _write_json(tmp_path / "tier3-manifest.json", manifest_data)

    golden_set = load_tier3_golden_set(manifest_path, fixture_dir=FIXTURE_DIR)

    assert golden_set.set_version == "tier3-golden-test-v1"
    assert [case.record.case_id for case in golden_set.cases] == ["CASE-B", "CASE-A"]
    assert all(case.bundle.schema_version == "v2" for case in golden_set.cases)


def test_committed_tier3_manifest_covers_twenty_unique_cases() -> None:
    golden_set = load_tier3_golden_set(FIXTURE_DIR / "tier3_golden_manifest.json")

    assert golden_set.set_version == "tier3-golden-v2"
    assert [case.record.case_id for case in golden_set.cases] == [
        f"SC-{number:02d}" for number in range(1, 21)
    ]
    assert {case.record.case_class for case in golden_set.cases} == {
        "converge",
        "diverge",
        "boundary",
        "confidence_only",
        "evidence_gap",
        "incomplete_evidence",
    }
    assert all(case.record.source_type == "synthetic" for case in golden_set.cases)
    assert all(case.record.label_rationale for case in golden_set.cases)


def test_committed_tier3_labels_match_deterministic_evaluation() -> None:
    golden_set = load_tier3_golden_set(FIXTURE_DIR / "tier3_golden_manifest.json")
    params = load_params()

    for loaded in golden_set.cases:
        verdict_map = loaded.bundle.persona_verdicts
        assert verdict_map is not None, loaded.record.case_id
        verdicts = list(verdict_map.values())

        divergence = compute_divergence(verdicts)
        confidence = compute_tier1_confidence(
            loaded.bundle,
            params.tier3.tier1_confidence_proxy,
            band_dispersion_ref=params.tier3.band_dispersion_ref,
            thresholds=params.rating_thresholds,
        )
        observed_divergence = (
            "expected_diverge"
            if divergence >= params.tier3.divergence_threshold
            else "expected_converge"
        )
        assert loaded.record.expected_divergence == observed_divergence, (
            loaded.record.case_id
        )

        result = evaluate_escalation(
            EscalationInputs(
                verdicts=tuple(verdicts),
                divergence=divergence,
                divergence_threshold=params.tier3.divergence_threshold,
                tier1_confidence=confidence,
                tier1_confidence_threshold=params.tier3.tier1_confidence_threshold,
            )
        )
        assert list(result.reasons) == list(loaded.record.expected_review_reasons), (
            loaded.record.case_id
        )
        assert result.status != "incomplete", loaded.record.case_id


def test_committed_tier3_bundles_preserve_bundle_integrity() -> None:
    golden_set = load_tier3_golden_set(FIXTURE_DIR / "tier3_golden_manifest.json")

    for loaded in golden_set.cases:
        bundle = loaded.bundle
        assert bundle.schema_version == "v2", loaded.record.case_id
        assert bundle.pd is not None, loaded.record.case_id
        assert bundle.credit_rating == map_pd_to_credit_rating(bundle.pd), (
            loaded.record.case_id
        )
        assert bundle.provenance is not None, loaded.record.case_id

        for field, tag in bundle.provenance.items():
            if tag == "derived":
                assert field in DEFINED_DERIVATIONS, loaded.record.case_id
                if field == "financial_ratios":
                    assert bundle.accounting_profile is not None
                    assert bundle.financial_ratios == compute_financial_ratios(
                        bundle.accounting_profile
                    ), loaded.record.case_id
                elif field == "p90_pd":
                    assert bundle.pd_band is not None
                    assert bundle.p90_pd == bundle.pd_band.p90, loaded.record.case_id
            elif tag == "synthetic":
                assert bundle.synthetic_assumptions is not None
                assert bundle.synthetic_assumptions.get(field, "").strip(), (
                    loaded.record.case_id
                )


def test_tier1_and_tier3_assets_are_not_interchangeable() -> None:
    with pytest.raises(ValidationError):
        load_tier1_gate_controls(FIXTURE_DIR / "tier3_golden_manifest.json")

    with pytest.raises(ValidationError):
        load_tier3_golden_set(
            FIXTURE_DIR / "tier1_gate_controls.json",
            fixture_dir=FIXTURE_DIR,
        )


def test_tier3_records_carry_no_tier1_calibration_labels() -> None:
    golden_set = load_tier3_golden_set(FIXTURE_DIR / "tier3_golden_manifest.json")

    for loaded in golden_set.cases:
        dumped = loaded.record.model_dump()
        assert "y_true" not in dumped, loaded.record.case_id
        assert "y_prob" not in dumped, loaded.record.case_id


def test_tier3_manifest_rejects_tier1_calibration_fields(tmp_path: Path) -> None:
    case = dict(_tier3_manifest()["cases"][0])
    case["y_true"] = [0, 1]
    case["y_prob"] = [0.1, 0.9]
    manifest_path = _write_json(
        tmp_path / "tier1-fields-manifest.json",
        _tier3_manifest([case]),
    )

    with pytest.raises(ValidationError):
        load_tier3_golden_set(manifest_path, fixture_dir=FIXTURE_DIR)


def test_tier3_manifest_rejects_empty_label_rationale(tmp_path: Path) -> None:
    case = dict(_tier3_manifest()["cases"][0])
    case["label_rationale"] = ""
    manifest_path = _write_json(
        tmp_path / "empty-rationale-manifest.json",
        _tier3_manifest([case]),
    )

    with pytest.raises(ValidationError):
        load_tier3_golden_set(manifest_path, fixture_dir=FIXTURE_DIR)


def test_tier3_bundle_without_recorded_verdicts_is_rejected(tmp_path: Path) -> None:
    bundle = json.loads((FIXTURE_DIR / "sc_01_bundle.json").read_text(encoding="utf-8"))
    bundle["persona_verdicts"] = None
    _write_json(tmp_path / "no-verdicts.json", bundle)

    case = dict(_tier3_manifest()["cases"][0])
    case["bundle_fixture"] = "no-verdicts.json"
    manifest_path = _write_json(
        tmp_path / "no-verdicts-manifest.json",
        _tier3_manifest([case]),
    )

    with pytest.raises(ValueError, match="recorded verdicts"):
        load_tier3_golden_set(manifest_path, fixture_dir=tmp_path)


def test_confidence_only_review_is_not_counted_as_divergence() -> None:
    golden_set = load_tier3_golden_set(FIXTURE_DIR / "tier3_golden_manifest.json")
    params = load_params()
    case = next(
        loaded
        for loaded in golden_set.cases
        if loaded.record.case_id == "SC-05"
    )

    assert case.record.case_class == "confidence_only"
    assert case.record.expected_divergence == "expected_converge"
    assert list(case.record.expected_review_reasons) == [
        EscalationReason.TIER1_CONFIDENCE_BELOW_THRESHOLD
    ]

    verdicts = case.bundle.persona_verdicts
    assert verdicts is not None
    assert compute_divergence(list(verdicts.values())) < params.tier3.divergence_threshold


def test_incomplete_evidence_case_is_not_counted_as_divergence() -> None:
    golden_set = load_tier3_golden_set(FIXTURE_DIR / "tier3_golden_manifest.json")
    case = next(
        loaded
        for loaded in golden_set.cases
        if loaded.record.case_id == "SC-04"
    )

    assert case.record.case_class == "incomplete_evidence"
    assert case.record.expected_divergence == "expected_converge"
    assert list(case.record.expected_review_reasons) == []
    assert case.bundle.persona_verdicts is not None
    assert len(case.bundle.persona_verdicts) == 3


def test_manifest_loading_is_deterministic() -> None:
    first = load_tier3_golden_set(FIXTURE_DIR / "tier3_golden_manifest.json")
    second = load_tier3_golden_set(FIXTURE_DIR / "tier3_golden_manifest.json")

    assert [case.record.case_id for case in first.cases] == [
        case.record.case_id for case in second.cases
    ]
    assert [case.record.case_class for case in first.cases] == [
        case.record.case_class for case in second.cases
    ]
    assert [case.bundle.company_id for case in first.cases] == [
        case.bundle.company_id for case in second.cases
    ]
    assert [case.record.expected_review_reasons for case in first.cases] == [
        case.record.expected_review_reasons for case in second.cases
    ]


def test_tier3_manifest_requires_version_metadata(tmp_path: Path) -> None:
    data = _tier3_manifest()
    data.pop("set_version")
    manifest_path = _write_json(tmp_path / "unversioned-tier3-manifest.json", data)

    with pytest.raises(ValidationError):
        load_tier3_golden_set(manifest_path, fixture_dir=FIXTURE_DIR)


@pytest.mark.parametrize(
    "case_updates",
    [
        [{"case_id": "DUP"}, {"case_id": "DUP"}],
        [
            {"case_id": "ONE", "bundle_fixture": "sc_01_bundle.json"},
            {"case_id": "TWO", "bundle_fixture": "sc_01_bundle.json"},
        ],
        [{"case_id": "BAD", "bundle_fixture": "../outside.json"}],
        [{"case_id": "BAD", "bundle_fixture": "..\\outside.json"}],
        [{"case_id": "BAD", "case_class": "unknown"}],
        [{"case_id": "BAD", "expected_divergence": "maybe"}],
        [{"case_id": "BAD", "source_type": "customer"}],
    ],
)
def test_tier3_manifest_rejects_invalid_metadata(
    tmp_path: Path, case_updates: list[dict[str, Any]]
) -> None:
    base = _tier3_manifest()["cases"][0]
    cases = [{**base, **update} for update in case_updates]
    manifest_path = _write_json(
        tmp_path / "invalid-tier3-manifest.json",
        _tier3_manifest(cases),
    )

    with pytest.raises((ValidationError, ValueError)):
        load_tier3_golden_set(manifest_path, fixture_dir=FIXTURE_DIR)


def test_tier3_manifest_rejects_missing_bundle_fixture(tmp_path: Path) -> None:
    case = _tier3_manifest()["cases"][0]
    case["bundle_fixture"] = "missing_bundle.json"
    manifest_path = _write_json(
        tmp_path / "missing-bundle-manifest.json",
        _tier3_manifest([case]),
    )

    with pytest.raises(FileNotFoundError):
        load_tier3_golden_set(manifest_path, fixture_dir=FIXTURE_DIR)


def test_tier3_manifest_rejects_non_v2_bundle(tmp_path: Path) -> None:
    bundle_path = tmp_path / "not-v2.json"
    bundle = json.loads((FIXTURE_DIR / "sc_01_bundle.json").read_text(encoding="utf-8"))
    bundle["schema_version"] = "v1"
    _write_json(bundle_path, bundle)
    case = _tier3_manifest()["cases"][0]
    case["bundle_fixture"] = bundle_path.name
    manifest_path = _write_json(
        tmp_path / "not-v2-manifest.json",
        _tier3_manifest([case]),
    )

    with pytest.raises(ValueError, match="v2"):
        load_tier3_golden_set(manifest_path, fixture_dir=tmp_path)
