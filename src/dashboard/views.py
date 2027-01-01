"""Server-rendered HTML views for the read-only Phase 6 dashboard.

Governed by:
    P6-02-FR-06..12: submission view, report detail with every required field,
        escalation queue, trace inspector, and explicit incomplete handling.
    P6-02-FR-14: every view that shows `offline_replay` content carries the
        offline badge, and run pages render a page-level replay banner.
    P6-02-FR-15 / INV-10: governance disclosures and the decision-support notice
        are rendered on every page through `templates/base.html`.
    D6-03a (Option 1): read-only views; no disposition or mutation control.

Templates rely on Jinja2 auto-escaping. No view passes untrusted text through
`|safe`, and no scoring, divergence, threshold, or prompt logic lives here.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import cast

import numpy as np
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from src.assessment.audit_store import AuditStore
from src.assessment.models import AuditRecord, ExecutionMode
from src.assessment.reconstruct import reconstruct_report
from src.config.loader import AppConfig
from src.dashboard.dependencies import DashboardDependencies
from src.dashboard.governance import OFFLINE_REPLAY_BADGE, mode_badge
from src.dashboard.records import RUN_FILTERS, RunFilter, list_records, record_summary
from src.dashboard.report_analysis import (
    diagnose_ratios,
    distribution_histogram,
    strengths_and_alerts,
)
from src.schemas.evidence_bundle import ACCOUNTING_PROFILE_KEYS
from src.tier2_simulation.engine import monte_carlo_scenario_pds

router = APIRouter(tags=["views"])

__all__ = ["router"]


def _dependencies(request: Request) -> DashboardDependencies:
    return cast(DashboardDependencies, request.app.state.dependencies)


def _templates(request: Request) -> Jinja2Templates:
    return cast(Jinja2Templates, request.app.state.templates)


def _store(dependencies: DashboardDependencies) -> AuditStore:
    return dependencies.audit_store


def _replay_notice(records: Sequence[AuditRecord]) -> str | None:
    """Return the page-level replay banner when any shown run is replayed."""
    if any(
        record.execution_mode is ExecutionMode.OFFLINE_REPLAY for record in records
    ):
        return OFFLINE_REPLAY_BADGE
    return None


def _distribution_context(record: AuditRecord) -> dict[str, object]:
    """Recompute the seeded Monte Carlo distribution at read time (M1).

    Uses the manifest's stored simulation snapshot, so recomputation must
    reproduce the stored band exactly — surfaced as `band_matches` for the
    template to display honestly instead of assuming it.

    Phase 9: snapshots written before the floor existed carry no
    `pd_floor` key; they revalidate with the default (1e-4), which would
    silently change their recomputed draw. To keep historical charts
    truthful, legacy snapshots (stored band exactly 0/0/0 for PD 0.0, or
    1/1/1 for PD 1.0) recompute with flooring disabled, reproducing the
    draw that actually produced the stored band.
    """
    bundle = record.bundle
    if bundle.pd is None or bundle.pd_band is None:
        return {"distribution": None, "band_matches": None}
    snapshot = record.versions.simulation
    stored = (bundle.pd_band.p10, bundle.pd_band.p50, bundle.pd_band.p90)
    legacy_degenerate = stored in ((0.0, 0.0, 0.0), (1.0, 1.0, 1.0))
    effective = snapshot.model_copy(update={"pd_floor": 0.0}) if legacy_degenerate else snapshot
    samples = monte_carlo_scenario_pds(bundle.pd, effective)
    recomputed = np.percentile(samples, [10, 50, 90], method="weibull")
    matches = all(abs(float(a) - float(b)) <= 1e-9 for a, b in zip(recomputed, stored, strict=True))
    histogram = distribution_histogram(samples, stored)
    histogram["n"] = int(snapshot.n_iterations)
    histogram["seed"] = int(snapshot.seed)
    histogram["pd_floor"] = 0.0 if legacy_degenerate else float(snapshot.pd_floor)
    return {"distribution": histogram, "band_matches": matches}


def _timeline_context(record: AuditRecord) -> dict[str, object]:
    """Parallel persona lanes from recorded attempt latencies (M1).

    Attempt start times are not recorded, so lanes show durations only —
    never a fabricated shared wall-clock origin.
    """
    lanes: list[dict[str, object]] = []
    max_total = 1.0
    for result in record.trace.persona_results:
        attempts = []
        total = 0.0
        for attempt in result.attempts:
            latency = float(attempt.latency_ms or 0.0)
            total += latency
            attempts.append(
                {
                    "attempt": attempt.attempt,
                    "latency_ms": latency,
                    "width_pct": 0.0,
                    "provider": attempt.provider,
                    "model": attempt.model,
                    "fallback_used": attempt.fallback_used,
                }
            )
        lanes.append(
            {
                "persona": result.persona,
                "attempts": attempts,
                "total_ms": total,
                "repair_used": result.repair_used,
                "failure_reason": result.failure_reason.value if result.failure_reason else None,
                "recommendation": (
                    result.verdict.recommendation if result.verdict is not None else None
                ),
            }
        )
        max_total = max(max_total, total)
    for lane in lanes:
        offset = 0.0
        for attempt in lane["attempts"]:  # type: ignore[attr-defined]
            attempt["x_pct"] = offset / max_total * 100.0
            offset += attempt["latency_ms"]
            attempt["width_pct"] = max(1.5, attempt["latency_ms"] / max_total * 100.0)
    return {"timeline_lanes": lanes, "trace_elapsed_s": record.trace.bounds.elapsed_s}


def _profile_options(config: AppConfig) -> dict[str, object] | None:
    """Registry options for the home form; None when registry unconfigured."""
    profiles = config.execution_profiles
    if profiles is None:
        return None
    return {
        "threshold_profiles": profiles.threshold_profiles,
        "model_presets": profiles.model_presets,
        "default_threshold_profile": profiles.default_threshold_profile,
        "default_model_preset": profiles.default_model_preset,
    }


def _run_profile_context(record: AuditRecord) -> dict[str, object]:
    """Effective stamped profile for one run + banner visibility (D8-02)."""
    tier3 = record.versions.tier3
    effective = {
        "threshold_profile": tier3.threshold_profile,
        "model_preset": tier3.model_preset,
        "divergence_threshold": tier3.divergence_threshold,
    }
    is_nondefault = not (
        tier3.threshold_profile == "standard"
        and tier3.model_preset == "promoted_xgboost_isotonic"
    )
    return {"effective_profile": effective, "profile_nondefault": is_nondefault}


def _error_page(
    request: Request, status_code: int, message: str
) -> HTMLResponse:
    return _templates(request).TemplateResponse(
        request=request,
        name="error.html",
        context={
            "request": request,
            "status_code": status_code,
            "message": message,
        },
        status_code=status_code,
    )


@router.get("/", response_class=HTMLResponse)
def home(request: Request) -> HTMLResponse:
    """Submission form, preset metadata, and recent runs."""
    dependencies = _dependencies(request)
    recent = list_records(_store(dependencies), "all", limit=10)
    return _templates(request).TemplateResponse(
        request=request,
        name="index.html",
        context={
            "request": request,
            "presets": [
                profile for _, profile in sorted(dependencies.presets.items())
            ],
            "accounting_keys": sorted(ACCOUNTING_PROFILE_KEYS),
            "profile_options": _profile_options(dependencies.config),
            "replay_notice": _replay_notice(recent),
            "recent_runs": [
                {
                    "summary": record_summary(record),
                    "mode_badge": mode_badge(record.execution_mode),
                }
                for record in recent
            ],
        },
    )


@router.get("/queue", response_class=HTMLResponse)
def queue(
    request: Request, status: str = "needs_review", q: str = "", sort: str = "newest"
) -> HTMLResponse:
    """Read-only escalation queue filtered by outcome state (A3: +search/sort)."""
    if status not in RUN_FILTERS:
        return _error_page(request, 400, "Unknown queue filter.")
    dependencies = _dependencies(request)
    records = list_records(
        _store(dependencies),
        cast(RunFilter, status),
        limit=100,
        search=q,
        sort=sort,
    )
    return _templates(request).TemplateResponse(
        request=request,
        name="queue.html",
        context={
            "request": request,
            "status_filter": status,
            "filters": RUN_FILTERS,
            "search_query": q,
            "sort_value": sort if sort in ("newest", "oldest", "company") else "newest",
            "replay_notice": _replay_notice(records),
            "runs": [
                {
                    "summary": record_summary(record),
                    "mode_badge": mode_badge(record.execution_mode),
                }
                for record in records
            ],
        },
    )


@router.get("/runs/{run_id}", response_class=HTMLResponse)
def run_detail(run_id: str, request: Request) -> HTMLResponse:
    """Full report, provenance, verdicts, and escalation detail."""
    dependencies = _dependencies(request)
    record = _store(dependencies).get(run_id)
    report = reconstruct_report(record)
    return _templates(request).TemplateResponse(
        request=request,
        name="run_detail.html",
        context={
            "request": request,
            "record": record,
            "summary": record_summary(record),
            "report": report,
            "mode_badge": mode_badge(record.execution_mode),
            "replay_notice": _replay_notice([record]),
            **_run_profile_context(record),
        },
    )


@router.get("/runs/{run_id}/pdf", response_class=HTMLResponse)
def run_pdf(run_id: str, request: Request) -> HTMLResponse:
    """Print-ready credit risk report (browser Save-as-PDF target).

    Presentation-only rendering of the same stored record and reconstructed
    report as the detail view; strengths/alerts are derived deterministically
    from the stored ratios by `report_analysis`. No new computations of
    credit outcomes happen here.
    """
    dependencies = _dependencies(request)
    record = _store(dependencies).get(run_id)
    report = reconstruct_report(record)
    ratios = record.bundle.financial_ratios or {}
    strengths, alerts = strengths_and_alerts(ratios, record.bundle.covenant_flags or ())
    pd_value = report.pd if report is not None else None
    if pd_value is None:
        panel_class = "panel-neutral"
        gauge_bucket = 0
    elif pd_value < 0.02:
        panel_class = "panel-low"
        gauge_bucket = min(9, int(pd_value * 100))
    elif pd_value < 0.10:
        panel_class = "panel-moderate"
        gauge_bucket = min(9, int(pd_value * 100))
    else:
        panel_class = "panel-high"
        gauge_bucket = 9
    response = _templates(request).TemplateResponse(
        request=request,
        name="report_print.html",
        context={
            "request": request,
            "record": record,
            "summary": record_summary(record),
            "report": report,
            "mode_badge": mode_badge(record.execution_mode),
            "replay_notice": _replay_notice([record]),
            "ratio_rows": diagnose_ratios(ratios),
            "strengths": strengths,
            "alerts": alerts,
            "revenue_growth_rate": record.bundle.revenue_growth_rate,
            "issued_date": str(record.created_at)[:10],
            "panel_class": panel_class,
            "gauge_bucket": gauge_bucket,
            "preview": request.query_params.get("preview") == "1",
            **_run_profile_context(record),
        },
    )
    # Allow same-origin embedding only (report preview iframe on the detail
    # page); the global DENY/`frame-ancestors 'none'` defaults stay for all
    # other pages. Middleware uses setdefault, so these route headers win.
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self'; "
        "img-src 'self' data:; connect-src 'self'; object-src 'none'; "
        "base-uri 'none'; frame-ancestors 'self'; form-action 'self'"
    )
    return response


@router.get("/runs/{run_id}/trace", response_class=HTMLResponse)
def run_trace(run_id: str, request: Request) -> HTMLResponse:
    """Trace, bounds, version manifest, and reconstruction action."""
    dependencies = _dependencies(request)
    record = _store(dependencies).get(run_id)
    return _templates(request).TemplateResponse(
        request=request,
        name="trace.html",
        context={
            "request": request,
            "record": record,
            "summary": record_summary(record),
            "mode_badge": mode_badge(record.execution_mode),
            "replay_notice": _replay_notice([record]),
            **_distribution_context(record),
            **_timeline_context(record),
            **_run_profile_context(record),
        },
    )
