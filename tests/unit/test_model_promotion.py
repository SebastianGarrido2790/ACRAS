"""Unit tests for Stage 5 Model Promotion, Freezing, and PD-to-Rating Mapping.

Governed by:
    INV-3 (ADR-003): Dual promotion gate: calibration first, discrimination second.
    ADR-021 (D-1.5): Fixed illustrative PD-to-credit-rating mapping table.
    ADR-022 (D-1.6): Model serialization: MLflow tracking, lean joblib bundle for serving.
    ADR-025 (D-1.11): Fitted YeoJohnsonTransformer bundled with model for parity.
    ADR-027: Winning XGBoost unweighted isotonic model promoted and verified.

Stage 5 Falsifications:
    1. Rating mapping unit tests: exact boundary cutoffs and threshold behavior.
    2. Promotion gate falsification: A deliberately miscalibrated stand-in model
       with high AUC MUST be rejected by the actual promote_and_export_model function.
    3. Export bundle round-trip test: Reloaded joblib bundle predictions on held-out test
       split match pre-export predictions with 100% numerical equality.

Phase 5 Stage 2 (P5-02): dataset-independent export-boundary controls. These use
synthetic gate-behavior vectors only; they are not model-quality measurements.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from sklearn.calibration import CalibratedClassifierCV
from sklearn.linear_model import LogisticRegression

from src.config.loader import load_params
from src.pipelines.feature.split import load_processed_data
from src.pipelines.feature.transform import YeoJohnsonTransformer
from src.pipelines.training.promote import (
    PromotedModelBundle,
    PromotionGateError,
    load_promoted_bundle,
    promote_and_export_model,
    run_stage_5_promotion,
)
from src.pipelines.training.rating_mapping import map_pd_to_credit_rating
from src.pipelines.training.train import ModelEvaluationResult


@pytest.fixture(scope="module")
def processed_data_dir() -> Path:
    """Fixture ensuring preprocessed data partitions exist."""
    p = Path("data/processed")
    if not (p / "X_train.parquet").exists():
        pytest.skip("Preprocessed parquet partitions not found in data/processed")
    return p



# =============================================================================
# 1. PD-to-Rating Mapping Unit Tests (D-1.5 / ADR-021)
# =============================================================================


def test_rating_mapping_exact_boundaries() -> None:
    """Verify rating assignment at exact threshold boundaries from params.yaml.

    Thresholds:
      AAA   <= 0.001
      AA    <= 0.0025
      A     <= 0.005
      BBB   <= 0.015
      BB    <= 0.050
      B     <= 0.150
      CCC/C <= 1.000
    """
    params = load_params()
    thresholds = params.rating_thresholds

    assert map_pd_to_credit_rating(0.000, thresholds) == "AAA"
    assert map_pd_to_credit_rating(0.001, thresholds) == "AAA"
    assert map_pd_to_credit_rating(0.0025, thresholds) == "AA"
    assert map_pd_to_credit_rating(0.005, thresholds) == "A"
    assert map_pd_to_credit_rating(0.015, thresholds) == "BBB"
    assert map_pd_to_credit_rating(0.050, thresholds) == "BB"
    assert map_pd_to_credit_rating(0.150, thresholds) == "B"
    assert map_pd_to_credit_rating(1.000, thresholds) == "CCC/C"


def test_rating_mapping_delta_neighborhoods() -> None:
    """Verify rating shifts correctly just above and just below cutoffs."""
    params = load_params()
    t = params.rating_thresholds
    eps = 1e-6

    # Just above AAA cutoff -> AA
    assert map_pd_to_credit_rating(0.001 + eps, t) == "AA"
    assert map_pd_to_credit_rating(0.001 - eps, t) == "AAA"

    # Just above AA cutoff -> A
    assert map_pd_to_credit_rating(0.0025 + eps, t) == "A"
    assert map_pd_to_credit_rating(0.0025 - eps, t) == "AA"

    # Just above BB cutoff -> B
    assert map_pd_to_credit_rating(0.050 + eps, t) == "B"
    assert map_pd_to_credit_rating(0.050 - eps, t) == "BB"

    # Default loader when thresholds=None
    assert map_pd_to_credit_rating(0.080) == "B"


def test_rating_mapping_input_validation() -> None:
    """Verify out-of-range probabilities or empty thresholds raise ValueError."""
    with pytest.raises(ValueError, match=r"\[0\.0, 1\.0\]"):
        map_pd_to_credit_rating(-0.01)

    with pytest.raises(ValueError, match=r"\[0\.0, 1\.0\]"):
        map_pd_to_credit_rating(1.0001)

    with pytest.raises(ValueError, match="Threshold table is empty"):
        map_pd_to_credit_rating(0.05, thresholds=[])



# =============================================================================
# 2. Stage 5 Promotion Falsification & Gate Tests
# =============================================================================


def _unfitted_model() -> CalibratedClassifierCV:
    """Return a serializable model payload that is never fitted or invoked."""
    return CalibratedClassifierCV(
        estimator=LogisticRegression(max_iter=50, random_state=42),
        method="sigmoid",
        cv=2,
    )


def _gate_control_eval(model: CalibratedClassifierCV) -> ModelEvaluationResult:
    """Wrap a model payload with synthetic gate-control metadata."""
    return ModelEvaluationResult(
        model_family="synthetic_gate_control",
        weighted=False,
        calibration_method="none",
        brier_score=0.0,
        roc_auc=0.0,
        ks_statistic=0.0,
        prob_true=[],
        prob_pred=[],
        model=model,
    )


def _assert_no_export(path: Path) -> None:
    """Fail if the promotion boundary wrote an artifact."""
    assert not path.exists(), f"Unexpected promoted artifact at {path}"


def test_export_control_passing_candidate_writes_only_temporary_bundle(
    tmp_path: Path,
) -> None:
    """Passing control reaches the export path with both approved thresholds met."""
    params = load_params()
    y_true = np.array([0] * 50 + [1] * 50)
    y_prob = np.array([0.01] * 50 + [0.99] * 50)
    model = _unfitted_model()
    output_bundle = tmp_path / "passing_control.joblib"

    bundle, gate_result = promote_and_export_model(
        model_eval=_gate_control_eval(model),
        transformer=YeoJohnsonTransformer(),
        y_test=y_true,
        test_probs=y_prob,
        output_bundle_path=output_bundle,
        register_in_mlflow=False,
        params=params,
    )

    assert gate_result.passed is True
    assert gate_result.calibration.brier_score <= params.promotion_gate.brier_threshold
    assert gate_result.discrimination.roc_auc >= params.promotion_gate.auc_threshold
    assert bundle.brier_score == gate_result.calibration.brier_score
    assert bundle.roc_auc == gate_result.discrimination.roc_auc
    assert output_bundle.is_file()
    assert output_bundle.resolve().is_relative_to(tmp_path.resolve())
    assert not hasattr(model, "calibrated_classifiers_")


def test_export_control_high_auc_miscalibrated_candidate_is_blocked(
    tmp_path: Path,
) -> None:
    """Strong AUC alone cannot cross the export boundary; no artifact is written."""
    params = load_params()
    y_true = np.array([0] * 95 + [1] * 5)
    y_prob = np.array([0.80] * 95 + [0.95] * 5)
    output_bundle = tmp_path / "miscalibrated_should_not_exist.joblib"

    with pytest.raises(PromotionGateError, match="Model promotion rejected"):
        promote_and_export_model(
            model_eval=_gate_control_eval(_unfitted_model()),
            transformer=YeoJohnsonTransformer(),
            y_test=y_true,
            test_probs=y_prob,
            output_bundle_path=output_bundle,
            register_in_mlflow=False,
            params=params,
        )

    _assert_no_export(output_bundle)


def test_export_control_calibrated_chance_auc_candidate_is_blocked(
    tmp_path: Path,
) -> None:
    """A calibrated but non-discriminating candidate is blocked before export."""
    params = load_params()
    y_true = np.array([0] * 97 + [1] * 3)
    y_prob = np.array([0.03] * 100)
    output_bundle = tmp_path / "chance_auc_should_not_exist.joblib"

    with pytest.raises(PromotionGateError, match="Model promotion rejected"):
        promote_and_export_model(
            model_eval=_gate_control_eval(_unfitted_model()),
            transformer=YeoJohnsonTransformer(),
            y_test=y_true,
            test_probs=y_prob,
            output_bundle_path=output_bundle,
            register_in_mlflow=False,
            params=params,
        )

    _assert_no_export(output_bundle)


@pytest.mark.parametrize(
    ("y_true", "y_prob", "error_match"),
    [
        ([], [], "empty arrays"),
        ([0, 1], [0.5], "Length mismatch"),
        ([0, 1], [-0.1, 1.1], r"\[0\.0, 1\.0\]"),
    ],
)
def test_export_control_invalid_input_fails_closed(
    tmp_path: Path,
    y_true: list[int],
    y_prob: list[float],
    error_match: str,
) -> None:
    """Malformed evaluation vectors are rejected before any artifact is written."""
    params = load_params()
    output_bundle = tmp_path / "invalid_should_not_exist.joblib"

    with pytest.raises(ValueError, match=error_match):
        promote_and_export_model(
            model_eval=_gate_control_eval(_unfitted_model()),
            transformer=YeoJohnsonTransformer(),
            y_test=np.array(y_true),
            test_probs=np.array(y_prob),
            output_bundle_path=output_bundle,
            register_in_mlflow=False,
            params=params,
        )

    _assert_no_export(output_bundle)


def test_falsification_corrupted_standin_blocked_at_promotion_step(
    processed_data_dir: Path,
    tmp_path: Path,
) -> None:
    """Falsification: A miscalibrated model MUST be blocked by promote_and_export_model.

    We substitute a stand-in model that has high AUC (>0.90) but compressed high probabilities
    (p in [0.75, 0.99] on mostly negative class), yielding Brier ~ 0.50 >> 0.030.
    Must raise PromotionGateError and produce zero exported artifact.
    """
    params = load_params()
    X_tr, X_te, y_tr, y_te = load_processed_data(processed_dir=processed_data_dir)

    clf = CalibratedClassifierCV(
        estimator=LogisticRegression(max_iter=500, random_state=42),
        method="sigmoid",
        cv=2,
    )
    clf.fit(X_tr, y_tr)

    raw_probs = clf.predict_proba(X_te)[:, 1]
    corrupted_probs = 0.75 + 0.24 * raw_probs

    dummy_eval = ModelEvaluationResult(
        model_family="corrupted_standin",
        weighted=False,
        calibration_method="sigmoid",
        brier_score=0.56,
        roc_auc=0.92,
        ks_statistic=0.70,
        prob_true=[0.0],
        prob_pred=[0.8],
        model=clf,
    )

    transformer = YeoJohnsonTransformer()
    output_bundle = tmp_path / "should_not_exist.joblib"

    with pytest.raises(PromotionGateError, match="Model promotion rejected"):
        promote_and_export_model(
            model_eval=dummy_eval,
            transformer=transformer,
            y_test=y_te,
            test_probs=corrupted_probs,
            output_bundle_path=output_bundle,
            register_in_mlflow=False,
            params=params,
        )

    assert not output_bundle.exists()


def test_stage_5_winner_promotion_and_bundle_roundtrip(
    processed_data_dir: Path,
    tmp_path: Path,
) -> None:
    """Gate 5: Real Stage 3 winner passes promotion, exports bundle, and round-trips identically."""
    bundle_path = tmp_path / "promoted_model_bundle.joblib"

    bundle, gate_res = run_stage_5_promotion(
        processed_dir=processed_data_dir,
        transformer_path="artifacts/preprocessor.joblib",
        output_bundle_path=bundle_path,
        register_in_mlflow=True,
        tracking_uri=tmp_path / "mlruns",
        experiment_name="test-promotion-suite",
    )

    assert gate_res.passed is True
    assert bundle.brier_score <= 0.030
    assert bundle.roc_auc >= 0.850
    assert bundle.model_family == "xgboost"
    assert bundle.calibration_method == "isotonic"
    assert bundle.weighted is False

    assert bundle_path.is_file()

    loaded = load_promoted_bundle(bundle_path)
    assert isinstance(loaded, PromotedModelBundle)
    assert loaded.model_family == bundle.model_family
    assert loaded.calibration_method == bundle.calibration_method
    assert loaded.weighted == bundle.weighted
    assert loaded.brier_score == bundle.brier_score
    assert loaded.roc_auc == bundle.roc_auc

    _, X_te, _, _ = load_processed_data(processed_dir=processed_data_dir)
    orig_preds = bundle.model.predict_proba(X_te)[:, 1]
    loaded_preds = loaded.model.predict_proba(X_te)[:, 1]
    assert np.array_equal(orig_preds, loaded_preds)

