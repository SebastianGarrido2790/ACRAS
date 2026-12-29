"""Read-only JSON API for assessments, runs, traces, and reconstruction.

Governed by:
    P6-02-FR-01..04 (`002-risk-dashboard-api/spec.md`): submit an
        `AssessmentRequest`, list presets/runs, read a stored record, inspect its
        trace, and reconstruct the report deterministically.
    P6-02-FR-11 / INV-10: no response model carries an approval field.
    P6-02-FR-13/14: submission dispatches on the explicit execution mode and
        every run-bearing response carries the mode badge.
    D6-03a (Option 1): read-only surface; no post-run mutation route exists.
    Stage 6 decision: integrity/hash mismatch returns `422` per the approved
        feature spec; store failures return `503`; unknown runs return `404`.
    Stage 7: `offline_replay` requests that do not exactly reproduce a
        checked-in preset are rejected with `422` before any Tier 1 work; a
        missing gateway configuration fails closed with `503`.
"""

from __future__ import annotations

import logging
from typing import Annotated, cast

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse

from src.assessment.audit_store import AuditStore
from src.assessment.models import AssessmentRequest, ExecutionMode
from src.assessment.reconstruct import reconstruct_report
from src.assessment.tier1_client import Tier1ScoringError
from src.dashboard.dependencies import (
    DashboardDependencies,
    GatewayNotConfiguredError,
    UnknownProfileError,
)
from src.dashboard.exports import record_to_csv, record_to_json
from src.dashboard.governance import governance_disclosure
from src.dashboard.live import format_sse, get_live_registry
from src.dashboard.records import RunFilter, list_records, record_summary
from src.dashboard.replay import ReplayProfileError
from src.dashboard.schemas import (
    AssessmentResponse,
    PresetListResponse,
    PresetSummary,
    ReconstructionResponse,
    RunDetailResponse,
    RunListResponse,
    RunSummary,
    TraceResponse,
)
from src.tier2_simulation.engine import SimulationConfigError
from src.tier2_simulation.service import InvalidTier1InputError

_LOGGER = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["api"])

__all__ = ["router"]


def _dependencies(request: Request) -> DashboardDependencies:
    return cast(DashboardDependencies, request.app.state.dependencies)


def _store(dependencies: DashboardDependencies) -> AuditStore:
    return dependencies.audit_store


def _error(status_code: int, category: str, detail: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"detail": detail, "category": category},
    )


@router.get("/presets", response_model=PresetListResponse)
def list_presets(request: Request) -> PresetListResponse:
    """Return the checked-in 94-feature sample profiles."""
    dependencies = _dependencies(request)
    return PresetListResponse(
        presets=tuple(
            PresetSummary(
                preset_id=profile.preset_id,
                description=profile.description,
                profile=profile.profile,
            )
            for _, profile in sorted(dependencies.presets.items())
        )
    )


@router.post("/assessments", response_model=AssessmentResponse, status_code=201)
def submit_assessment(
    payload: AssessmentRequest, request: Request, stream: bool = False
) -> AssessmentResponse | JSONResponse:
    """Run one assessment in the requested mode and return its recorded outcome."""
    dependencies = _dependencies(request)
    if dependencies.runner is None:
        return _error(
            503,
            "execution_not_configured",
            "Assessment execution is not configured in this build.",
        )

    # Phase 8 M2: live streaming opt-in (?stream=true). Offline replay stays
    # synchronous (too fast to observe; exactness is enforced as before).
    if stream and payload.execution_mode is ExecutionMode.LIVE_GATEWAY:
        if payload.threshold_profile is not None or payload.model_preset is not None:
            profiles = dependencies.config.execution_profiles
            if profiles is None:
                return _error(
                    422,
                    "unknown_execution_profile",
                    "Unknown threshold profile or model preset.",
                )
            known_t = payload.threshold_profile or profiles.default_threshold_profile
            known_p = payload.model_preset or profiles.default_model_preset
            if (
                known_t not in profiles.threshold_profile_ids
                or known_p not in profiles.model_preset_ids
            ):
                return _error(
                    422,
                    "unknown_execution_profile",
                    "Unknown threshold profile or model preset.",
                )

        executor = dependencies.executor
        if executor is None:
            return _error(
                503,
                "execution_not_configured",
                "Live streaming execution is not configured.",
            )
        channel = get_live_registry().create()
        executor.run_live_async(payload, channel)
        return JSONResponse(
            status_code=202,
            content={"stream_id": channel.run_id, "status": "running"},
        )

    try:
        run_id = dependencies.runner(payload)
    except ReplayProfileError:
        return _error(
            422,
            "replay_profile_rejected",
            "Offline replay accepts only unmodified checked-in sample presets.",
        )
    except UnknownProfileError:
        return _error(
            422,
            "unknown_execution_profile",
            "Unknown threshold profile or model preset.",
        )
    except ValueError as exc:
        # Orchestrator profile resolution (injected runners bypass the
        # executor pre-check): unknown ids fail closed as 422, never 500.
        if "Unknown threshold profile" in str(exc) or "Unknown model preset" in str(exc):
            return _error(
                422,
                "unknown_execution_profile",
                "Unknown threshold profile or model preset.",
            )
        raise
    except GatewayNotConfiguredError:
        return _error(
            503,
            "execution_not_configured",
            "Live execution requires gateway provider configuration.",
        )
    except (
        Tier1ScoringError,
        InvalidTier1InputError,
        SimulationConfigError,
        FileNotFoundError,
    ) as exc:
        _LOGGER.warning(
            "assessment_pre_tier3_failure category=%s", type(exc).__name__
        )
        return _error(
            503,
            "pre_tier3_failure",
            "Assessment failed before Tier 3; no audit record was written.",
        )

    record = _store(dependencies).get(run_id)
    report = reconstruct_report(record)
    return AssessmentResponse(
        run_id=record.run_id,
        status=record.trace.status,
        human_review_required=record.trace.human_review_required,
        execution_mode=record.execution_mode,
        report_sha256=record.report_sha256,
        report=report,
        governance=governance_disclosure(dependencies.config),
    )


@router.get("/runs", response_model=RunListResponse)
def list_runs(
    request: Request,
    status: RunFilter = "all",
    limit: Annotated[int, Query(ge=1, le=1000)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> RunListResponse:
    """List persisted runs newest-first, optionally filtered by outcome state."""
    dependencies = _dependencies(request)
    records = list_records(
        _store(dependencies), status, limit=limit, offset=offset
    )
    return RunListResponse(
        runs=tuple(
            RunSummary.model_validate(record_summary(record)) for record in records
        ),
        governance=governance_disclosure(dependencies.config),
    )


@router.get("/runs/{run_id}", response_model=RunDetailResponse)
def get_run(run_id: str, request: Request) -> RunDetailResponse:
    """Return stored metadata and the verified report for one run."""
    dependencies = _dependencies(request)
    record = _store(dependencies).get(run_id)
    report = reconstruct_report(record)
    return RunDetailResponse(
        run=RunSummary.model_validate(record_summary(record)),
        report=report,
        governance=governance_disclosure(dependencies.config),
    )


@router.get("/runs/{run_id}/trace", response_model=TraceResponse)
def get_trace(run_id: str, request: Request) -> TraceResponse:
    """Return the immutable `AuditRecord`, including the unmodified trace."""
    dependencies = _dependencies(request)
    record = _store(dependencies).get(run_id)
    return TraceResponse(
        record=record,
        governance=governance_disclosure(dependencies.config),
    )


@router.get("/live/{stream_id}")
def stream_live_run(stream_id: str, request: Request, since: int = 0) -> StreamingResponse:
    """SSE stream of stage-boundary events for one live run (M2).

    Reconnect with `?since=<events_seen>` to resume without duplicates;
    unknown/completed streams replay buffered events then close. Events
    are observations only — the persisted audit record is the truth.
    """
    channel = get_live_registry().get(stream_id)
    if channel is None:
        return StreamingResponse(
            iter([format_sse({"type": "failed", "error_category": "unknown_stream"})]),
            media_type="text/event-stream",
            status_code=404,
        )

    def _gen():  # type: ignore[no-untyped-def]
        for event in channel.stream(offset=max(0, since)):
            yield format_sse(event)

    return StreamingResponse(
        _gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/runs/{run_id}/export.json")
def export_run_json(run_id: str, request: Request) -> Response:
    """Download the stored audit record as canonical JSON (read-only)."""
    record = _store(_dependencies(request)).get(run_id)
    return Response(
        content=record_to_json(record),
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="acras-run-{run_id}.json"'
        },
    )


@router.get("/runs/{run_id}/export.csv")
def export_run_csv(run_id: str, request: Request) -> Response:
    """Download flattened run summary fields as CSV (read-only)."""
    record = _store(_dependencies(request)).get(run_id)
    return Response(
        content=record_to_csv(record),
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="acras-run-{run_id}.csv"'
        },
    )


@router.get("/runs/{run_id}/reconstruct", response_model=ReconstructionResponse)
def reconstruct(
    run_id: str, request: Request
) -> ReconstructionResponse:
    """Rebuild the report from the stored record and verify its SHA-256."""
    dependencies = _dependencies(request)
    record = _store(dependencies).get(run_id)
    report = reconstruct_report(record)
    return ReconstructionResponse(
        run_id=record.run_id,
        execution_mode=record.execution_mode,
        verified=None if report is None else True,
        report_sha256=record.report_sha256,
        report=report,
        governance=governance_disclosure(dependencies.config),
    )
