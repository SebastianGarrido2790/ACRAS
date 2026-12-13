"""Tier 1 / Tier 2 in-memory orchestration service.

Governed by:
    D-2.3 (ADR-031): Tier 1/Tier 2 In-Memory Decoupled Integration Pattern.
        Tier 2 consumes Tier 1 output via a direct in-memory service — never over
        HTTP (rejected: +5–15 ms overhead breaks the sub-5 ms budget) and never by
        subclassing model internals (rejected: violates ADR-010 retraining boundary).
    INV-1 (ADR-001): Pure deterministic scoring; zero LLM output in calculations.
    INV-2 (ADR-002): The versioned EvidenceBundle is the sole inter-tier channel.
    D-2.4 (ADR-032): Returned bundles advance to `schema_version = "v1"`.

This module performs zero network calls and holds zero training/retraining
dependencies: it orchestrates only the pure engine (`engine.py`), the
deterministic ratio extractor (`ratios.py`), and the typed schema contract.
"""

from __future__ import annotations

import math

from src.assessment.models import AssessmentRequest
from src.assessment.tier1_client import Tier1Meta, Tier1Scorer
from src.config.loader import SimulationConfig
from src.schemas.evidence_bundle import VALID_CREDIT_RATINGS, EvidenceBundle
from src.tier2_simulation.engine import run_monte_carlo_simulation
from src.tier2_simulation.ratios import compute_financial_ratios

__all__ = [
    "InvalidTier1InputError",
    "Tier2SimulationService",
    "run_simulation_pipeline",
    "run_v2_simulation_pipeline",
    "run_v2_simulation_pipeline_with_meta",
    "compute_financial_ratios",
]


class InvalidTier1InputError(ValueError):
    """Raised when an input bundle lacks valid Tier 1 outputs.

    Halts the pipeline before any matrix operations when `pd` is missing or
    out of bounds, `credit_rating` is missing or unrecognized, or
    `raw_features` is empty.
    """


def _validate_tier1_inputs(bundle: EvidenceBundle) -> tuple[float, str]:
    """Check Tier 1 fields before any simulation work; return `(pd, rating)`.

    Raises:
        InvalidTier1InputError: If any required Tier 1 input is missing/invalid.
    """
    if bundle.pd is None or not math.isfinite(bundle.pd):
        raise InvalidTier1InputError(
            f"Tier 1 `pd` must be a finite value in [0.0, 1.0]; got {bundle.pd!r}."
        )
    if not 0.0 <= bundle.pd <= 1.0:
        raise InvalidTier1InputError(
            f"Tier 1 `pd` must be within [0.0, 1.0]; got {bundle.pd!r}."
        )
    if bundle.credit_rating is None or bundle.credit_rating not in VALID_CREDIT_RATINGS:
        raise InvalidTier1InputError(
            "Tier 1 `credit_rating` must be one of "
            f"{sorted(VALID_CREDIT_RATINGS)}; got {bundle.credit_rating!r}."
        )
    if not bundle.raw_features:
        raise InvalidTier1InputError(
            "Tier 1 `raw_features` must be a non-empty mapping for ratio extraction."
        )
    return bundle.pd, bundle.credit_rating


def run_simulation_pipeline(
    bundle: EvidenceBundle, config: SimulationConfig
) -> EvidenceBundle:
    """Enrich a Tier 1 bundle with Tier 2 outputs and return a new v1 bundle.

    Pure, deterministic, in-memory orchestration: validates Tier 1 inputs first
    (halting on `InvalidTier1InputError` before any matrix work), then runs the
    vectorized Monte Carlo engine and the deterministic ratio extractor.

    Args:
        bundle: Input bundle with Tier 1 `pd`, `credit_rating`, `raw_features`.
        config: Validated simulation hyperparameters.

    Returns:
        A new immutable `EvidenceBundle` with `schema_version="v1"`, `pd_band`,
        and `financial_ratios` populated. `persona_verdicts` is reset to `None`:
        any prior Tier 3 verdict was interpreted against older inputs and must
        not silently survive a Tier 2 re-run.

    Raises:
        InvalidTier1InputError: If Tier 1 inputs are missing or invalid.
        SimulationConfigError: If the engine configuration/correlation is invalid.
    """
    pd_value, credit_rating = _validate_tier1_inputs(bundle)

    pd_band = run_monte_carlo_simulation(pd_value, config)
    if bundle.accounting_profile is not None:
        financial_ratios = compute_financial_ratios(bundle.accounting_profile)
    else:
        financial_ratios = compute_financial_ratios(dict(bundle.raw_features))

    return EvidenceBundle(
        company_id=bundle.company_id,
        raw_features=dict(bundle.raw_features),
        schema_version="v1",
        pd=pd_value,
        credit_rating=credit_rating,
        pd_band=pd_band,
        financial_ratios=financial_ratios,
        persona_verdicts=None,
    )


def _validate_scored_tier1(pd_value: float, credit_rating: str) -> None:
    """Reject a scorer result that Tier 2 cannot consume, before any matrix work."""
    if not math.isfinite(pd_value) or not 0.0 <= pd_value <= 1.0:
        raise InvalidTier1InputError(
            f"Tier 1 `pd` must be a finite value in [0.0, 1.0]; got {pd_value!r}."
        )
    if credit_rating not in VALID_CREDIT_RATINGS:
        raise InvalidTier1InputError(
            "Tier 1 `credit_rating` must be one of "
            f"{sorted(VALID_CREDIT_RATINGS)}; got {credit_rating!r}."
        )


def run_v2_simulation_pipeline(
    request: AssessmentRequest,
    scorer: Tier1Scorer,
    config: SimulationConfig,
) -> EvidenceBundle:
    """Score a dual-block request and assemble a v2-preserving evidence bundle.

    Unlike `run_simulation_pipeline`, which deliberately emits `v1`, this path
    keeps `accounting_profile`, `provenance`, `synthetic_assumptions`, and the
    four Tier 3 fields on the bundle. Ratios come exclusively from the validated
    accounting block; the Tier 1 raw features are never used as a ratio source.

    Args:
        request: Validated dual-block assessment input.
        scorer: In-process or HTTP Tier 1 boundary.
        config: Validated simulation hyperparameters.

    Returns:
        A new immutable `EvidenceBundle` with `schema_version="v2"`.

    Raises:
        InvalidTier1InputError: If the scorer returns unusable Tier 1 output.
        SimulationConfigError: If the engine configuration/correlation is invalid.
    """
    bundle, _tier1_meta = run_v2_simulation_pipeline_with_meta(request, scorer, config)
    return bundle


def run_v2_simulation_pipeline_with_meta(
    request: AssessmentRequest,
    scorer: Tier1Scorer,
    config: SimulationConfig,
) -> tuple[EvidenceBundle, Tier1Meta]:
    """Assemble the v2 bundle and return the Tier 1 serving metadata alongside it.

    The Stage 4 orchestrator needs the scorer's version metadata for the
    `AuditRecord.versions` manifest. `run_v2_simulation_pipeline` stays the
    bundle-only entry point so existing callers are unaffected.

    Returns:
        `(bundle, tier1_meta)` where `bundle` matches `run_v2_simulation_pipeline`.
    """
    pd_value, credit_rating, tier1_meta = scorer.score(
        request.company_id, request.raw_features
    )
    _validate_scored_tier1(pd_value, credit_rating)

    pd_band = run_monte_carlo_simulation(pd_value, config)
    financial_ratios = compute_financial_ratios(dict(request.accounting_profile))

    bundle = EvidenceBundle(
        company_id=request.company_id,
        raw_features=dict(request.raw_features),
        schema_version="v2",
        pd=pd_value,
        credit_rating=credit_rating,
        pd_band=pd_band,
        financial_ratios=financial_ratios,
        accounting_profile=dict(request.accounting_profile),
        covenant_flags=(
            list(request.covenant_flags) if request.covenant_flags is not None else None
        ),
        revenue_growth_rate=request.revenue_growth_rate,
        pipeline_value_estimate=request.pipeline_value_estimate,
        concentration_flag=request.concentration_flag,
        provenance=request.resolved_provenance(),
        synthetic_assumptions=(
            dict(request.synthetic_assumptions)
            if request.synthetic_assumptions is not None
            else None
        ),
        persona_verdicts=None,
    )
    return bundle, tier1_meta


class Tier2SimulationService:
    """Stateful in-memory service wrapping `run_simulation_pipeline`.

    Binds one validated `SimulationConfig` at construction so callers submit
    only the Tier 1 bundle per request. No network, no model internals.
    """

    def __init__(self, config: SimulationConfig) -> None:
        """Bind the simulation configuration for subsequent runs."""
        self.config = config

    def run(self, bundle: EvidenceBundle) -> EvidenceBundle:
        """Execute the Tier 1 -> Tier 2 enrichment pipeline (see `run_simulation_pipeline`)."""
        return run_simulation_pipeline(bundle, self.config)
