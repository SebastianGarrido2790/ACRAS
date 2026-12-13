"""Stage 1 tests: dual-block contracts, Tier 1 scorer boundary, Tier 2 v2 assembly.

Governed by:
    D6-01 / D6-01a (Phase 6): `AssessmentRequest` validates the `94` + `11`
        blocks; `run_v2_simulation_pipeline` preserves v2 fields without
        changing the existing `v1` path; in-process and HTTP Tier 1 scoring
        agree on the same contract.
    P6-01-FR-01..11 (`001-e2e-audit-persistence/spec.md`).
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from src.assessment.models import AssessmentRequest, ExecutionMode
from src.assessment.tier1_client import (
    HttpTier1Scorer,
    InProcessTier1Scorer,
    Tier1Meta,
)
from src.config.loader import load_params
from src.schemas.evidence_bundle import EvidenceBundle
from src.schemas.features import CANONICAL_FEATURES, DROPPED_DUPLICATE_FEATURE
from src.tier1_ml.app import create_app
from src.tier1_ml.service import DEFAULT_BUNDLE_PATH, Tier1ModelService
from src.tier2_simulation.ratios import compute_financial_ratios
from src.tier2_simulation.service import (
    InvalidTier1InputError,
    run_simulation_pipeline,
    run_v2_simulation_pipeline,
)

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

PROVENANCE: dict[str, str] = {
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


@pytest.fixture(scope="module")
def canonical_features() -> dict[str, float]:
    """One real benchmark row supplying all 94 canonical feature keys."""
    raw_path = Path("data/raw/data.csv")
    if not raw_path.is_file():
        pytest.skip("Raw dataset not found.")
    frame = pd.read_csv(raw_path, nrows=1)
    return {column: float(frame[column].iloc[0]) for column in CANONICAL_FEATURES}


def _request(
    features: dict[str, float],
    **overrides: Any,
) -> AssessmentRequest:
    """Build a complete dual-block request with per-test overrides."""
    kwargs: dict[str, Any] = {
        "company_id": "COMP-STAGE1-001",
        "raw_features": dict(features),
        "accounting_profile": dict(PROFILE),
        "covenant_flags": ["no_material_breach"],
        "revenue_growth_rate": 0.12,
        "pipeline_value_estimate": 250000.0,
        "concentration_flag": False,
        "provenance": dict(PROVENANCE),
        "synthetic_assumptions": dict(ASSUMPTIONS),
        "execution_mode": ExecutionMode.OFFLINE_REPLAY,
    }
    kwargs.update(overrides)
    return AssessmentRequest(**kwargs)


class _FakeScorer:
    """Deterministic scorer stub returning a fixed Tier 1 result."""

    def __init__(self, pd_value: float = 0.032, rating: str = "BB") -> None:
        self.pd_value = pd_value
        self.rating = rating
        self.calls = 0

    def score(
        self, company_id: str, raw_features: Mapping[str, float | int]
    ) -> tuple[float, str, Tier1Meta]:
        self.calls += 1
        assert company_id
        assert len(raw_features) == len(CANONICAL_FEATURES)
        meta: Tier1Meta = {
            "model_family": "fake",
            "calibration_method": "fake",
            "model_version": "v1",
            "brier_score": 0.020766,
            "roc_auc": 0.959496,
        }
        return self.pd_value, self.rating, meta


# ---------------------------------------------------------------------------
# Dual-block validation (FR-01..04)
# ---------------------------------------------------------------------------


def test_valid_dual_block_request_accepts_94_plus_11(
    canonical_features: dict[str, float],
) -> None:
    request = _request(canonical_features)
    assert len(request.raw_features) == 94
    assert len(request.accounting_profile) == 11
    assert request.execution_mode is ExecutionMode.OFFLINE_REPLAY


def test_partial_raw_features_rejected(canonical_features: dict[str, float]) -> None:
    with pytest.raises(ValidationError, match="exactly the 94 contract keys"):
        _request(canonical_features, raw_features={"leverage": 0.4})


def test_missing_canonical_feature_rejected(canonical_features: dict[str, float]) -> None:
    partial = dict(canonical_features)
    partial.pop(CANONICAL_FEATURES[0])
    with pytest.raises(ValidationError, match="missing="):
        _request(canonical_features, raw_features=partial)


def test_dropped_duplicate_feature_rejected(canonical_features: dict[str, float]) -> None:
    enlarged = {**canonical_features, DROPPED_DUPLICATE_FEATURE: 0.45}
    with pytest.raises(ValidationError, match="dropped duplicate"):
        _request(canonical_features, raw_features=enlarged)


def test_non_finite_feature_rejected(canonical_features: dict[str, float]) -> None:
    non_finite = dict(canonical_features)
    non_finite[CANONICAL_FEATURES[0]] = float("nan")
    with pytest.raises(ValidationError, match="must be finite"):
        _request(canonical_features, raw_features=non_finite)


def test_partial_accounting_profile_rejected(canonical_features: dict[str, float]) -> None:
    partial = dict(PROFILE)
    partial.pop("ebit")
    with pytest.raises(ValidationError, match="exactly the 11 contract keys"):
        _request(canonical_features, accounting_profile=partial)


def test_non_finite_accounting_value_rejected(canonical_features: dict[str, float]) -> None:
    non_finite = dict(PROFILE)
    non_finite["ebit"] = float("inf")
    with pytest.raises(ValidationError, match="must be finite"):
        _request(canonical_features, accounting_profile=non_finite)


def test_single_block_request_rejected(canonical_features: dict[str, float]) -> None:
    with pytest.raises(ValidationError):
        AssessmentRequest(
            company_id="COMP-STAGE1-002",
            raw_features=dict(canonical_features),
            provenance=dict(PROVENANCE),
            synthetic_assumptions=dict(ASSUMPTIONS),
            execution_mode=ExecutionMode.OFFLINE_REPLAY,
        )  # type: ignore[call-arg]


def test_synthetic_without_assumption_rejected(canonical_features: dict[str, float]) -> None:
    with pytest.raises(ValidationError, match="synthetic"):
        _request(canonical_features, synthetic_assumptions=None)


def test_derived_tier3_tag_rejected(canonical_features: dict[str, float]) -> None:
    provenance = dict(PROVENANCE)
    provenance["covenant_flags"] = "derived"
    with pytest.raises(ValidationError, match="derived"):
        _request(canonical_features, provenance=provenance)


def test_computed_ratio_tag_must_be_derived(canonical_features: dict[str, float]) -> None:
    provenance = dict(PROVENANCE)
    provenance["financial_ratios"] = "observed"
    with pytest.raises(ValidationError, match="computed by Tier 2"):
        _request(canonical_features, provenance=provenance)


def test_unknown_execution_mode_rejected(canonical_features: dict[str, float]) -> None:
    with pytest.raises(ValidationError):
        _request(canonical_features, execution_mode="pretend")


# ---------------------------------------------------------------------------
# Tier 2 v2 assembly (FR-08..11)
# ---------------------------------------------------------------------------


def test_v2_pipeline_preserves_all_fields(canonical_features: dict[str, float]) -> None:
    config = load_params().simulation
    request = _request(canonical_features)

    bundle = run_v2_simulation_pipeline(request, _FakeScorer(), config)

    assert bundle.schema_version == "v2"
    assert bundle.accounting_profile == PROFILE
    assert bundle.provenance == PROVENANCE
    assert bundle.synthetic_assumptions == ASSUMPTIONS
    assert bundle.covenant_flags == ["no_material_breach"]
    assert bundle.revenue_growth_rate == 0.12
    assert bundle.pipeline_value_estimate == 250000.0
    assert bundle.concentration_flag is False
    assert bundle.financial_ratios == compute_financial_ratios(PROFILE)
    assert bundle.pd == 0.032
    assert bundle.credit_rating == "BB"
    assert bundle.pd_band is not None


def test_v2_pipeline_preserves_none_tier3_fields(canonical_features: dict[str, float]) -> None:
    config = load_params().simulation
    request = _request(
        canonical_features,
        covenant_flags=None,
        revenue_growth_rate=None,
        pipeline_value_estimate=None,
        concentration_flag=None,
    )

    bundle = run_v2_simulation_pipeline(request, _FakeScorer(), config)

    assert bundle.covenant_flags is None
    assert bundle.revenue_growth_rate is None
    assert bundle.pipeline_value_estimate is None
    assert bundle.concentration_flag is None


def test_v2_pipeline_defaults_computed_provenance(
    canonical_features: dict[str, float],
) -> None:
    config = load_params().simulation
    provenance = {
        key: value for key, value in PROVENANCE.items() if key not in {"financial_ratios", "p90_pd"}
    }
    request = _request(canonical_features, provenance=provenance)

    bundle = run_v2_simulation_pipeline(request, _FakeScorer(), config)

    assert bundle.provenance is not None
    assert bundle.provenance["financial_ratios"] == "derived"
    assert bundle.provenance["p90_pd"] == "derived"


@pytest.mark.parametrize(
    ("pd_value", "rating"),
    [(float("nan"), "BB"), (1.5, "BB"), (0.032, "ZZZ")],
)
def test_v2_pipeline_rejects_unusable_scorer_output(
    canonical_features: dict[str, float], pd_value: float, rating: str
) -> None:
    with pytest.raises(InvalidTier1InputError):
        run_v2_simulation_pipeline(
            _request(canonical_features), _FakeScorer(pd_value, rating), load_params().simulation
        )


def test_v1_pipeline_still_drops_v2_fields(canonical_features: dict[str, float]) -> None:
    """Stage 1 falsification: the v1 path reproduces the known field-drop defect."""
    config = load_params().simulation
    v0_bundle = EvidenceBundle(
        company_id="COMP-STAGE1-V1",
        raw_features=dict(canonical_features),
        schema_version="v0",
        pd=0.032,
        credit_rating="BB",
        accounting_profile=dict(PROFILE),
    )

    result = run_simulation_pipeline(v0_bundle, config)

    assert result.schema_version == "v1"
    assert result.accounting_profile is None
    assert result.financial_ratios == compute_financial_ratios(PROFILE)


# ---------------------------------------------------------------------------
# Tier 1 scorer boundary (FR-05..07)
# ---------------------------------------------------------------------------


def test_http_scorer_requires_configured_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ACRAS_TIER1_URL", raising=False)
    with pytest.raises(ValueError, match="ACRAS_TIER1_URL"):
        HttpTier1Scorer()


def test_in_process_and_http_scorers_match(canonical_features: dict[str, float]) -> None:
    if not Path(DEFAULT_BUNDLE_PATH).is_file():
        pytest.skip("Promoted bundle not found.")

    in_process = InProcessTier1Scorer(Tier1ModelService(DEFAULT_BUNDLE_PATH))
    http = HttpTier1Scorer(
        "http://testserver", client=TestClient(create_app(DEFAULT_BUNDLE_PATH))
    )

    assert in_process.score("COMP-PARITY", canonical_features) == http.score(
        "COMP-PARITY", canonical_features
    )
