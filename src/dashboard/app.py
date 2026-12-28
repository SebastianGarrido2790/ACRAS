"""FastAPI application factory for the Phase 6 dashboard (P6-02 / P6B-T01).

Governed by:
    P6-02-FR-05: `GET /health` reports audit-store and Tier 1 scorer readiness
        plus governance metadata without exposing secrets.
    P6-02-FR-15: the governance disclosure is a global template context value.
    P6-02-FR-17: Jinja2 lives in the optional `dashboard` dependency group, so
        this module is never imported by the lean Tier 1 serving image.
    D6-04 (approved): one FastAPI ASGI app serves the JSON API and the
        server-rendered HTML dashboard.

The factory accepts injected collaborators so `TestClient` runs fully offline
with a `tmp_path` SQLite store and deterministic doubles. `app` is the only
module-level instance and exists solely as the ASGI entrypoint.
"""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from src.assessment.audit_store import (
    AuditIntegrityError,
    AuditStore,
    AuditStoreError,
    DuplicateRunError,
    RecordNotFoundError,
)
from src.assessment.reconstruct import ReconstructionError
from src.assessment.tier1_client import Tier1Scorer
from src.config.loader import AppConfig
from src.config.profiles import ProfileRegistryError, validate_execution_profiles
from src.dashboard import api, views
from src.dashboard.dependencies import (
    AssessmentRunner,
    DashboardDependencies,
    GatewayFactory,
    build_dependencies,
    scorer_health,
)
from src.dashboard.governance import governance_disclosure
from src.dashboard.replay import ReplayLibrary
from src.dashboard.schemas import ComponentHealth, HealthResponse

_LOGGER = logging.getLogger(__name__)

_PACKAGE_DIR = Path(__file__).parent
_TEMPLATES_DIR = _PACKAGE_DIR / "templates"
_STATIC_DIR = _PACKAGE_DIR / "static"

__all__ = ["create_app"]


def create_app(
    *,
    audit_store: AuditStore | None = None,
    scorer: Tier1Scorer | None = None,
    settings: AppConfig | None = None,
    gateway_factory: GatewayFactory | None = None,
    orchestrator: AssessmentRunner | None = None,
    replay_library: ReplayLibrary | None = None,
) -> FastAPI:
    """Build the dashboard app with concrete defaults or injected collaborators."""
    dependencies = build_dependencies(
        audit_store=audit_store,
        scorer=scorer,
        settings=settings,
        gateway_factory=gateway_factory,
        orchestrator=orchestrator,
        replay_library=replay_library,
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        try:
            dependencies.audit_store.initialize()
        except Exception as exc:  # report via /health instead of refusing to boot
            _LOGGER.warning(
                "audit_store_initialize_failed category=%s", type(exc).__name__
            )
        # Phase 8 B1 (ADR-037): validate the governed profile registry at
        # startup. Failure degrades /health (fail closed) — never fall back
        # to an unvalidated model or threshold.
        registry_failed = False
        try:
            validate_execution_profiles(dependencies.config)
        except ProfileRegistryError as exc:
            registry_failed = True
            object.__setattr__(dependencies, "registry_error", type(exc).__name__)
            _LOGGER.warning("profile_registry_invalid category=%s", type(exc).__name__)
        if not registry_failed:
            object.__setattr__(dependencies, "registry_error", None)
        yield

    app = FastAPI(
        title="ACRAS Risk Dashboard",
        version="0.0.1.dev0",
        lifespan=lifespan,
    )
    app.state.dependencies = dependencies

    templates = Jinja2Templates(directory=str(_TEMPLATES_DIR))
    templates.env.globals["governance"] = governance_disclosure(dependencies.config)
    app.state.templates = templates

    app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")

    @app.middleware("http")
    async def security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        headers = response.headers
        headers.setdefault("X-Content-Type-Options", "nosniff")
        headers.setdefault("X-Frame-Options", "DENY")
        headers.setdefault("Referrer-Policy", "no-referrer")
        headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "img-src 'self' data:; connect-src 'self'; object-src 'none'; "
            "base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
        )
        return response

    @app.get("/health", response_model=HealthResponse, tags=["health"])
    def health(response: Response) -> HealthResponse:
        """Report dependency readiness and governance context; 503 if degraded."""
        payload = _health_payload(dependencies)
        response.status_code = 200 if payload.ready else 503
        return payload

    @app.exception_handler(RecordNotFoundError)
    async def not_found(request: Request, exc: RecordNotFoundError) -> Response:
        return _error_response(request, 404, "not_found", "Audit record not found.")

    @app.exception_handler(AuditIntegrityError)
    async def integrity(request: Request, exc: AuditIntegrityError) -> Response:
        return _error_response(
            request,
            422,
            "integrity_error",
            "Stored audit record failed integrity verification.",
        )

    @app.exception_handler(ReconstructionError)
    async def reconstruction(request: Request, exc: ReconstructionError) -> Response:
        return _error_response(
            request,
            422,
            "reconstruction_error",
            "Stored report could not be reconstructed and verified.",
        )

    @app.exception_handler(DuplicateRunError)
    async def duplicate(request: Request, exc: DuplicateRunError) -> Response:
        return _error_response(
            request, 409, "duplicate_run", "A run with this identifier already exists."
        )

    @app.exception_handler(AuditStoreError)
    async def store_error(request: Request, exc: AuditStoreError) -> Response:
        return _error_response(
            request, 503, "store_unavailable", "Audit store is unavailable."
        )

    @app.exception_handler(sqlite3.Error)
    async def sqlite_error(request: Request, exc: sqlite3.Error) -> Response:
        _LOGGER.warning("audit_store_failure category=%s", type(exc).__name__)
        return _error_response(
            request, 503, "store_unavailable", "Audit store is unavailable."
        )

    app.include_router(api.router)
    app.include_router(views.router)

    return app


def _error_response(
    request: Request, status_code: int, category: str, detail: str
) -> Response:
    """Render a typed JSON error for API paths and an escaped page for views."""
    _LOGGER.warning("dashboard_error category=%s status=%s", category, status_code)
    if request.url.path.startswith("/api/"):
        return JSONResponse(
            status_code=status_code,
            content={"detail": detail, "category": category},
        )
    templates: Jinja2Templates = request.app.state.templates
    return templates.TemplateResponse(
        request=request,
        name="error.html",
        context={
            "request": request,
            "status_code": status_code,
            "message": detail,
        },
        status_code=status_code,
    )


def _health_payload(dependencies: DashboardDependencies) -> HealthResponse:
    """Probe the store and scorer without leaking paths, secrets, or payloads."""
    store_ready, store_detail, run_count = _store_health(dependencies.audit_store)
    scorer_ready, scorer_detail = scorer_health(dependencies.scorer)
    registry_error = getattr(dependencies, "registry_error", None)
    if registry_error:
        scorer_ready = False
        scorer_detail = registry_error
    return HealthResponse(
        ready=store_ready and scorer_ready,
        audit_store=ComponentHealth(ready=store_ready, detail=store_detail),
        scorer=ComponentHealth(ready=scorer_ready, detail=scorer_detail),
        run_count=run_count,
        governance=governance_disclosure(dependencies.config),
    )


def _store_health(store: AuditStore) -> tuple[bool, str | None, int | None]:
    """Return `(ready, error_category, run_count)`; storage failures fail closed."""
    try:
        return True, None, store.count_runs()
    except Exception as exc:
        return False, type(exc).__name__, None


app = create_app()
