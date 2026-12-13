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
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from src.assessment.audit_store import AuditStore
from src.assessment.tier1_client import Tier1Scorer
from src.config.loader import AppConfig
from src.dashboard.dependencies import (
    DashboardDependencies,
    GatewayFactory,
    build_dependencies,
    scorer_health,
)
from src.dashboard.governance import governance_disclosure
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
) -> FastAPI:
    """Build the dashboard app with concrete defaults or injected collaborators."""
    dependencies = build_dependencies(
        audit_store=audit_store,
        scorer=scorer,
        settings=settings,
        gateway_factory=gateway_factory,
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        try:
            dependencies.audit_store.initialize()
        except Exception as exc:  # report via /health instead of refusing to boot
            _LOGGER.warning(
                "audit_store_initialize_failed category=%s", type(exc).__name__
            )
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

    @app.get("/health", response_model=HealthResponse, tags=["health"])
    def health(response: Response) -> HealthResponse:
        """Report dependency readiness and governance context; 503 if degraded."""
        payload = _health_payload(dependencies)
        response.status_code = 200 if payload.ready else 503
        return payload

    return app


def _health_payload(dependencies: DashboardDependencies) -> HealthResponse:
    """Probe the store and scorer without leaking paths, secrets, or payloads."""
    store_ready, store_detail, run_count = _store_health(dependencies.audit_store)
    scorer_ready, scorer_detail = scorer_health(dependencies.scorer)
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
