"""End-to-end assessment orchestration (Phase 6 / P6-01 Stage 4).

Governed by:
    P6-01-FR-12: invokes the existing Tier 3 graph with the validated v2 bundle,
        configured thresholds/bounds, and a correlation identity; divergence,
        escalation, and report logic are not re-implemented here.
    P6-01-FR-13: Tier 3 outcomes stay `success` / `escalate` / `incomplete`
        with their machine-readable reasons; nothing in the record implies loan
        approval (INV-10).
    P6-01-FR-14: the completer is injected, so offline tests replay scripted
        persona verdicts through the real convergence, report, and persistence
        path; live execution must pass a gateway (INV-6).
    P6-01-FR-17..21: every Tier 3 outcome is persisted as an immutable
        `AuditRecord` carrying the v2 bundle, unmodified trace, typed
        `VersionManifest`, and the report digest (`None` when incomplete).
    P6-01-FR-26: `report_sha256` is computed from the deterministic report
        Markdown produced by the real Tier 3 builder.
    INV-1/INV-2: Tier 1/2 stay deterministic; the bundle remains the only
        channel between tiers.

Pre-Tier 3 failures (invalid Tier 1 output, simulation errors) propagate and
write no audit record: an `AuditRecord` exists only for a Tier 3 outcome.

The store must be initialized by the caller (`AuditStore.initialize`); this
function performs a single append and never mutates existing records.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from src.agents.orchestration.graph import run_tier3
from src.agents.persona_worker import GatewayCompleter
from src.agents.prompts.digest import PROMPT_VERSION
from src.assessment.audit_store import AuditStore
from src.assessment.models import (
    AssessmentRequest,
    AuditRecord,
    Tier1VersionInfo,
    Tier3VersionInfo,
    VersionManifest,
    compute_prompt_digest,
)
from src.assessment.reconstruct import compute_report_sha256
from src.assessment.tier1_client import Tier1Meta, Tier1Scorer
from src.config.loader import AppConfig
from src.tier2_simulation.service import run_v2_simulation_pipeline_with_meta

__all__ = ["run_assessment"]


def run_assessment(
    request: AssessmentRequest,
    scorer: Tier1Scorer,
    store: AuditStore,
    gateway: GatewayCompleter,
    config: AppConfig,
    *,
    run_id: str | None = None,
    correlation_id: str | None = None,
    created_at: datetime | None = None,
    event_sink: Callable[[str, dict[str, object]], None] | None = None,
) -> str:
    """Execute Tier 1 -> Tier 2 v2 -> Tier 3 and persist the audit record.

    Args:
        request: Validated dual-block assessment input.
        scorer: Tier 1 scorer boundary (in-process, HTTP, or a test double).
        store: Initialized append-only audit store.
        gateway: Tier 3 completer. Live runs pass `GatewayService` (INV-6);
            offline tests pass a scripted completer.
        config: Root project configuration (simulation, Tier 3, rating
            thresholds, and gateway pins).
        run_id: Optional fixed run id (tests/replays); defaults to a UUID hex.
        correlation_id: Optional Tier 3 correlation id; defaults to `run_id`.
        created_at: Optional UTC run timestamp; defaults to now.

    Returns:
        The persisted `run_id`.

    Raises:
        ValueError: If `created_at` is not UTC or gateway pins are missing.
        DuplicateRunError: If `run_id` already exists (append-only store).
        InvalidTier1InputError / SimulationConfigError: Pre-Tier 3 failures;
            these write no audit record.
    """
    if created_at is None:
        created_at = datetime.now(UTC)
    if created_at.utcoffset() != timedelta(0):
        raise ValueError(f"`created_at` must be UTC, got {created_at.isoformat()}.")

    run_id = run_id or uuid.uuid4().hex
    correlation_id = correlation_id or run_id

    effective_config, profile_stamp = _resolve_effective_config(request, config)

    def _emit(event_type: str, **fields: object) -> None:
        if event_sink is None:
            return
        try:
            event_sink(event_type, fields)
        except Exception:  # pragma: no cover - observer must never break execution
            pass

    _emit("scoring_started")
    bundle, tier1_meta = run_v2_simulation_pipeline_with_meta(
        request, scorer, effective_config.simulation
    )
    _emit(
        "simulation_finished",
        pd=bundle.pd,
        credit_rating=bundle.credit_rating,
    )
    outcome = run_tier3(
        bundle,
        gateway,
        effective_config.tier3,
        correlation_id,
        rating_thresholds=effective_config.rating_thresholds,
        event_sink=event_sink,
    )

    _emit(
        "convergence_finished",
        status=str(outcome.status),
        divergence=outcome.trace.divergence,
        human_review_required=outcome.human_review_required,
    )
    record = AuditRecord(
        run_id=run_id,
        created_at=created_at,
        execution_mode=request.execution_mode,
        bundle=bundle,
        trace=outcome.trace,
        versions=_version_manifest(tier1_meta, effective_config, profile_stamp),
        report_sha256=(
            compute_report_sha256(outcome.report.markdown)
            if outcome.report is not None
            else None
        ),
    )
    store.save(record)
    _emit("persisted", run_id=record.run_id, status=str(outcome.status))
    return run_id


def _resolve_effective_config(
    request: AssessmentRequest, config: AppConfig
) -> tuple[AppConfig, tuple[str, str]]:
    """Resolve the per-run effective config from the governed registry (ADR-037).

    Returns a *copy* with the selected threshold applied; the caller's
    config object is never mutated. Missing registry or unknown ids raise
    `ValueError` (dashboard maps unknown ids to 422 at the boundary; here
    they fail closed before any Tier 1 work). Model-preset *selection* of
    the scorer happens in the caller (dashboard dependency injection);
    the resolved scorer's identity is pinned via `tier1_meta` + stamp.
    """
    profiles = config.execution_profiles
    if profiles is None and (
        request.threshold_profile is not None or request.model_preset is not None
    ):
        raise ValueError("Execution profiles are not configured.")
    if profiles is None:
        return config, ("standard", "promoted_xgboost_isotonic")

    threshold_id = request.threshold_profile or profiles.default_threshold_profile
    preset_id = request.model_preset or profiles.default_model_preset
    try:
        threshold = profiles.threshold_profile(threshold_id).divergence_threshold
        profiles.model_preset(preset_id)
    except ValueError as exc:
        raise ValueError(str(exc)) from exc

    if (
        threshold_id == profiles.default_threshold_profile
        and threshold == config.tier3.divergence_threshold
    ):
        return config, (threshold_id, preset_id)
    effective_tier3 = config.tier3.model_copy(update={"divergence_threshold": threshold})
    return config.model_copy(update={"tier3": effective_tier3}), (threshold_id, preset_id)


def _version_manifest(
    tier1_meta: Tier1Meta,
    config: AppConfig,
    profile_stamp: tuple[str, str] = ("standard", "promoted_xgboost_isotonic"),
) -> VersionManifest:
    """Pin Tier 1 metrics, the Tier 2 snapshot, and Tier 3 prompt/routing identity."""
    gateway = config.gateway
    if gateway is None:
        raise ValueError(
            "Assessment requires `gateway` provider pins in the project configuration."
        )
    return VersionManifest(
        tier1=Tier1VersionInfo(
            model_family=tier1_meta["model_family"],
            calibration_method=tier1_meta["calibration_method"],
            model_version=tier1_meta["model_version"],
            brier_score=tier1_meta["brier_score"],
            roc_auc=tier1_meta["roc_auc"],
        ),
        simulation=config.simulation,
        tier3=Tier3VersionInfo(
            prompt_version=PROMPT_VERSION,
            prompt_sha256=compute_prompt_digest(),
            calibration=config.tier3.calibration,
            divergence_threshold=config.tier3.divergence_threshold,
            tier1_confidence_threshold=config.tier3.tier1_confidence_threshold,
            tier1_confidence_proxy=config.tier3.tier1_confidence_proxy,
            primary_provider=gateway.primary.provider,
            primary_model=gateway.primary.model,
            fallback_provider=gateway.fallback.provider,
            fallback_model=gateway.fallback.model,
            threshold_profile=profile_stamp[0],
            model_preset=profile_stamp[1],
        ),
    )
