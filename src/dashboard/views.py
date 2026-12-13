"""Server-rendered HTML views for the read-only Phase 6 dashboard.

Governed by:
    P6-02-FR-06..12: submission view, report detail with every required field,
        escalation queue, trace inspector, and explicit incomplete handling.
    P6-02-FR-15 / INV-10: governance disclosures and the decision-support notice
        are rendered on every page through `templates/base.html`.
    D6-03a (Option 1): read-only views; no disposition or mutation control.

Templates rely on Jinja2 auto-escaping. No view passes untrusted text through
`|safe`, and no scoring, divergence, threshold, or prompt logic lives here.
"""

from __future__ import annotations

from typing import cast

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from src.assessment.audit_store import AuditStore
from src.assessment.reconstruct import reconstruct_report
from src.dashboard.dependencies import DashboardDependencies
from src.dashboard.governance import LIVE_GATEWAY_BADGE, OFFLINE_REPLAY_BADGE
from src.dashboard.records import RUN_FILTERS, RunFilter, list_records, record_summary
from src.schemas.evidence_bundle import ACCOUNTING_PROFILE_KEYS

router = APIRouter(tags=["views"])

__all__ = ["router"]


def _dependencies(request: Request) -> DashboardDependencies:
    return cast(DashboardDependencies, request.app.state.dependencies)


def _templates(request: Request) -> Jinja2Templates:
    return cast(Jinja2Templates, request.app.state.templates)


def _store(dependencies: DashboardDependencies) -> AuditStore:
    return dependencies.audit_store


def _mode_badge(mode: str) -> str:
    return (
        OFFLINE_REPLAY_BADGE
        if mode == "offline_replay"
        else LIVE_GATEWAY_BADGE
    )


def _error_page(request: Request, status_code: int, message: str) -> HTMLResponse:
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
            "recent_runs": [
                {
                    "summary": record_summary(record),
                    "mode_badge": _mode_badge(record.execution_mode.value),
                }
                for record in recent
            ],
        },
    )


@router.get("/queue", response_class=HTMLResponse)
def queue(
    request: Request, status: str = "needs_review"
) -> HTMLResponse:
    """Read-only escalation queue filtered by outcome state."""
    if status not in RUN_FILTERS:
        return _error_page(request, 400, "Unknown queue filter.")
    dependencies = _dependencies(request)
    records = list_records(
        _store(dependencies), cast(RunFilter, status), limit=100
    )
    return _templates(request).TemplateResponse(
        request=request,
        name="queue.html",
        context={
            "request": request,
            "status_filter": status,
            "filters": RUN_FILTERS,
            "runs": [
                {
                    "summary": record_summary(record),
                    "mode_badge": _mode_badge(record.execution_mode.value),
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
            "mode_badge": _mode_badge(record.execution_mode.value),
        },
    )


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
            "mode_badge": _mode_badge(record.execution_mode.value),
        },
    )
