"""Configuration loader and schemas for params.yaml.

Provides strongly-typed models and a loader function for accessing project parameters
without inline magic numbers.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

from src.gateway.config import GatewayConfig


class SplitConfig(BaseModel):
    """Dataset splitting parameters."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    test_size: float = Field(gt=0.0, lt=1.0)
    stratify: bool = True


class CVConfig(BaseModel):
    """Cross-validation parameters."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    n_splits: int = Field(ge=2)
    shuffle: bool = True


class PreprocessingConfig(BaseModel):
    """Feature preprocessing parameters."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    method: str = "yeo-johnson"
    standardize: bool = True


class ImbalanceConfig(BaseModel):
    """Class imbalance handling configuration."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    use_class_weights: bool = True


class CalibrationConfig(BaseModel):
    """Post-hoc probability calibration parameters."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    methods: list[str]


class PromotionGateConfig(BaseModel):
    """Model promotion gate threshold parameters (INV-3 / FR12)."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    brier_threshold: float = Field(gt=0.0, lt=1.0)
    auc_threshold: float = Field(gt=0.5, lt=1.0)


class SimulationConfig(BaseModel):
    """Monte Carlo simulation reproducibility and tolerance controls."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    n_iterations: int = Field(ge=1, le=1_000_000)
    seed: int = Field(ge=0, le=2**31 - 1)
    asset_correlation: float = Field(ge=0.0, le=1.0)
    tolerance_p10: float = Field(ge=0.0, le=1.0)
    tolerance_p50: float = Field(ge=0.0, le=1.0)
    tolerance_p90: float = Field(ge=0.0, le=1.0)
    latency_budget_ms: float = Field(ge=0.0, le=1_000.0)
    macro_volatility: float = Field(ge=0.0, le=1.0)
    debt_service_shock_std: float = Field(ge=0.0, le=10.0)
    asset_haircut_std: float = Field(ge=0.0, le=10.0)
    # Phase 9 (ADR-038): simulation-input epsilon floor. Defaulted so
    # pre-Phase-9 snapshots (without the key) still validate; the engine
    # treats an absent-era snapshot via this same default only for NEW
    # draws - legacy charts recompute with floor-disabled semantics (see
    # dashboard distribution context, Stage 3).
    pd_floor: float = Field(default=1e-4, gt=0.0, le=0.25)


class RatingThreshold(BaseModel):
    """Discrete credit rating bracket bound."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    rating: str
    max_pd: float = Field(ge=0.0, le=1.0)


class Tier3Config(BaseModel):
    """Tier 3 convergence thresholds, persona bounds, and calibration status.

    Governed by:
        P4-03 / T3-FR-12/13/18 (`spec.md` §3): divergence, Tier 1 confidence,
        escalation, and per-report execution bounds are configuration values,
        not inline magic numbers.
        D4-02/D4-03: the selected proxy and thresholds are provisional until
        Phase 5 calibration; `calibration` records that status explicitly.
        P6-02-FR-16: interactive Tier 3 pacing is a bounded runtime option
        (`call_delay_s`, `0.0`-`5.0`, default `0.0`). It never changes the graph's
        `60s` / `6`-call / `$0.05` caps.

    Bounds are intentionally narrow so a typo cannot silently disable a
    fail-safe (for example, an out-of-range threshold or non-positive
    normalizer is rejected at load time).
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    divergence_threshold: float = Field(ge=0.0, le=1.0)
    tier1_confidence_threshold: float = Field(ge=0.0, le=1.0)
    tier1_confidence_proxy: Literal["band_dispersion", "rating_boundary_margin"]
    band_dispersion_ref: float = Field(gt=0.0, le=100.0)
    max_tokens_per_persona: int = Field(ge=1, le=8192)
    max_gateway_calls_per_report: int = Field(ge=1, le=10)
    report_timeout_s: float = Field(gt=0.0, le=300.0)
    cost_cap_usd_per_report: float = Field(gt=0.0, le=100.0)
    calibration: str = Field(min_length=1)
    call_delay_s: float = Field(default=0.0, ge=0.0, le=5.0)


class ThresholdProfileConfig(BaseModel):
    """One named divergence-threshold profile (Phase 8 B1 / ADR-037).

    Profiles are the ONLY sanctioned way to vary the divergence threshold
    per run: a closed registry in configuration, never a free numeric
    request field. `standard` must reproduce the pre-Phase-8 default.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)
    id: str = Field(min_length=1, pattern=r"^[a-z][a-z0-9_]*$")
    divergence_threshold: float = Field(ge=0.0, le=1.0)
    description: str = Field(min_length=1)


class ModelPresetConfig(BaseModel):
    """One certified promoted-bundle allowlist entry (Phase 8 B1 / ADR-037).

    Startup validation (`validate_model_presets`) loads each bundle and
    requires its embedded metrics to match this entry exactly; an
    unpromoted or mismatched bundle can never be registered.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)
    id: str = Field(min_length=1, pattern=r"^[a-z][a-z0-9_]*$")
    bundle_path: str = Field(min_length=1)
    model_family: str = Field(min_length=1)
    calibration_method: str = Field(min_length=1)
    brier_score: float = Field(ge=0.0, le=1.0)
    roc_auc: float = Field(ge=0.0, le=1.0)
    description: str = Field(min_length=1)


class ExecutionProfilesConfig(BaseModel):
    """Named threshold profiles + certified model presets (ADR-037)."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    threshold_profiles: list[ThresholdProfileConfig] = Field(min_length=1)
    model_presets: list[ModelPresetConfig] = Field(min_length=1)
    default_threshold_profile: str = Field(min_length=1)
    default_model_preset: str = Field(min_length=1)

    @property
    def threshold_profile_ids(self) -> tuple[str, ...]:
        return tuple(p.id for p in self.threshold_profiles)

    @property
    def model_preset_ids(self) -> tuple[str, ...]:
        return tuple(p.id for p in self.model_presets)

    def threshold_profile(self, profile_id: str) -> ThresholdProfileConfig:
        for profile in self.threshold_profiles:
            if profile.id == profile_id:
                return profile
        raise ValueError(f"Unknown threshold profile: {profile_id!r}")

    def model_preset(self, preset_id: str) -> ModelPresetConfig:
        for preset in self.model_presets:
            if preset.id == preset_id:
                return preset
        raise ValueError(f"Unknown model preset: {preset_id!r}")


class AppConfig(BaseModel):
    """Root configuration object loaded from params.yaml."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    seed: int = Field(ge=0, le=2**31 - 1)
    split: SplitConfig
    cv: CVConfig
    preprocessing: PreprocessingConfig
    imbalance: ImbalanceConfig
    calibration: CalibrationConfig
    models: dict[str, dict[str, Any]]
    promotion_gate: PromotionGateConfig
    simulation: SimulationConfig
    rating_thresholds: list[RatingThreshold]
    tier3: Tier3Config
    gateway: GatewayConfig | None = None
    execution_profiles: ExecutionProfilesConfig | None = None


ProjectParams = AppConfig


def load_params(params_path: Path | str = "params.yaml") -> AppConfig:
    """Load and validate parameters from a YAML file.

    Args:
        params_path: Path to the params.yaml file (default: params.yaml at repo root).

    Returns:
        Validated ProjectParams instance.

    Raises:
        FileNotFoundError: If the specified config file does not exist.
        ValueError: If parsing or validation fails.
    """
    path = Path(params_path)
    if not path.is_file():
        raise FileNotFoundError(f"Configuration file not found: {path.resolve()}")

    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    if not isinstance(data, dict):
        raise ValueError(f"Expected mapping in {path}, got {type(data).__name__}")

    return ProjectParams.model_validate(data)
