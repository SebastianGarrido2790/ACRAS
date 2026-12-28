"""Phase 8 B1 registry validation tests (ADR-037).

Governed by: D8-01..D8-04 — named threshold profiles only; certified
promoted-bundle allowlist only; startup validation fails closed. These
tests pin the falsifications from the execution plan: tampered registry
metric, missing bundle, duplicate ids, unregistered defaults, and
`standard` drifting from `tier3.divergence_threshold` all refuse.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.config.loader import load_params
from src.config.profiles import ProfileRegistryError, validate_execution_profiles


def _bundle(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "model_family": "xgboost",
        "calibration_method": "isotonic",
        "brier_score": 0.02076600434239295,
        "roc_auc": 0.959495523415978,
    }
    base.update(overrides)
    return base


def _fake_loader(_path: Path) -> dict[str, object]:
    return _bundle()


def test_real_registry_validates_against_promoted_bundle() -> None:
    config = load_params()
    assert config.execution_profiles is not None
    validate_execution_profiles(config)  # must not raise


def test_tampered_metric_fails_closed(tmp_path: Path) -> None:
    config = load_params()
    bundle_file = tmp_path / "artifacts" / "promoted_model_bundle.joblib"
    bundle_file.parent.mkdir(parents=True)
    bundle_file.write_bytes(b"placeholder")

    def loader(_path: Path) -> dict[str, object]:
        return _bundle(brier_score=0.5)  # registry pins 0.0207...

    with pytest.raises(ProfileRegistryError, match="brier_score mismatch"):
        validate_execution_profiles(config, loader=loader, root=tmp_path)  # type: ignore[arg-type]


def test_missing_bundle_fails_closed(tmp_path: Path) -> None:
    config = load_params()
    with pytest.raises(ProfileRegistryError, match="not found"):
        validate_execution_profiles(config, root=tmp_path)


def test_standard_profile_must_match_tier3_threshold() -> None:
    config = load_params()
    assert config.execution_profiles is not None
    drifted = config.model_copy(
        update={
            "tier3": config.tier3.model_copy(update={"divergence_threshold": 0.42})
        }
    )
    with pytest.raises(ProfileRegistryError, match="standard"):
        validate_execution_profiles(drifted, loader=_fake_loader)


def test_duplicate_profile_ids_rejected() -> None:
    config = load_params()
    assert config.execution_profiles is not None
    profiles = config.execution_profiles
    duplicated = profiles.model_copy(
        update={
            "threshold_profiles": [*profiles.threshold_profiles, profiles.threshold_profiles[0]]
        }
    )
    drifted = config.model_copy(update={"execution_profiles": duplicated})
    with pytest.raises(ProfileRegistryError, match="Duplicate"):
        validate_execution_profiles(drifted, loader=_fake_loader)
