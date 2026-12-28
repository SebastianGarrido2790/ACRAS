"""Startup validation for the Phase 8 execution-profile registry (B1).

Governed by ADR-037 / D8-01..D8-04 and INV-1/INV-3: every registered model
preset must be an existing promoted bundle whose embedded metrics match
the registry entry exactly. Any mismatch raises `ProfileRegistryError` so
callers fail closed (dashboard `/health` degraded) — never a silent
fallback to another model. Threshold profiles are validated for shape and
for the invariant that the default `standard` profile reproduces the
pre-Phase-8 `tier3.divergence_threshold`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from src.config.loader import AppConfig

__all__ = ["ProfileRegistryError", "validate_execution_profiles"]


class ProfileRegistryError(ValueError):
    """Registry failed validation; startup must fail closed."""


class BundleLoader(Protocol):
    """Minimal bundle reader: returns the joblib bundle mapping."""

    def __call__(self, path: Path, /) -> dict[str, object]: ...


def _default_loader(path: Path) -> dict[str, object]:
    import joblib

    data = joblib.load(path)
    if not isinstance(data, dict):
        raise ProfileRegistryError(f"Bundle at {path} is not a mapping.")
    return data


def validate_execution_profiles(
    config: AppConfig,
    *,
    loader: BundleLoader | None = None,
    root: Path | str = ".",
) -> None:
    """Validate the registry; raise `ProfileRegistryError` on any mismatch.

    Checks (in order): registry present; ids unique; defaults registered;
    `standard` threshold equals `tier3.divergence_threshold`; every model
    preset bundle exists, loads, and matches family/calibration/Brier/AUC
    exactly (float equality — the registry pins the promoted metrics).
    """
    profiles = config.execution_profiles
    if profiles is None:
        raise ProfileRegistryError("execution_profiles registry is missing.")
    load = loader or _default_loader
    base = Path(root)

    threshold_ids = [p.id for p in profiles.threshold_profiles]
    if len(set(threshold_ids)) != len(threshold_ids):
        raise ProfileRegistryError("Duplicate threshold profile ids.")
    preset_ids = [p.id for p in profiles.model_presets]
    if len(set(preset_ids)) != len(preset_ids):
        raise ProfileRegistryError("Duplicate model preset ids.")
    if profiles.default_threshold_profile not in threshold_ids:
        raise ProfileRegistryError(
            f"Default threshold profile {profiles.default_threshold_profile!r} not registered."
        )
    if profiles.default_model_preset not in preset_ids:
        raise ProfileRegistryError(
            f"Default model preset {profiles.default_model_preset!r} not registered."
        )

    standard = profiles.threshold_profile("standard") if "standard" in threshold_ids else None
    if standard is not None and standard.divergence_threshold != config.tier3.divergence_threshold:
        raise ProfileRegistryError(
            "The 'standard' profile must equal tier3.divergence_threshold "
            f"({config.tier3.divergence_threshold}), got {standard.divergence_threshold}."
        )

    for preset in profiles.model_presets:
        bundle_path = base / preset.bundle_path
        if not bundle_path.is_file():
            raise ProfileRegistryError(
                f"Model preset {preset.id!r} bundle not found: {bundle_path}."
            )
        try:
            bundle = load(bundle_path)
        except ProfileRegistryError:
            raise
        except Exception as exc:
            raise ProfileRegistryError(
                f"Model preset {preset.id!r} bundle failed to load: {type(exc).__name__}."
            ) from exc
        _require_match(preset.id, "model_family", preset.model_family, bundle.get("model_family"))
        _require_match(
            preset.id,
            "calibration_method",
            preset.calibration_method,
            bundle.get("calibration_method"),
        )
        _require_match(preset.id, "brier_score", preset.brier_score, bundle.get("brier_score"))
        _require_match(preset.id, "roc_auc", preset.roc_auc, bundle.get("roc_auc"))


def _require_match(preset_id: str, field: str, expected: object, actual: object) -> None:
    if actual != expected:
        raise ProfileRegistryError(
            f"Model preset {preset_id!r} {field} mismatch: registry={expected!r} bundle={actual!r}."
        )
