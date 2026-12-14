"""Shared hermetic fixtures for the Phase 6 dashboard tests.

Governed by:
    P6-02-FR-01..12 and D6-06: dashboard tests run offline through the real
    `run_assessment` path with a scripted completer, a fake Tier 1 scorer, and a
    `tmp_path` SQLite store. No bundle, DVC data, provider keys, or network.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import FastAPI

from src.agents.persona_worker import GatewayCompleter
from src.assessment.audit_store import AuditStore
from src.assessment.models import AssessmentRequest, ExecutionMode
from src.assessment.orchestrator import run_assessment
from src.assessment.profiles import build_request, load_sample_profiles
from src.assessment.tier1_client import Tier1Meta
from src.config.loader import AppConfig, load_params
from src.dashboard.app import create_app
from src.gateway.contracts import (
    GatewayError,
    GatewayErrorCategory,
    GatewayRequest,
    GatewayResult,
    ProviderUsage,
)

PARAMS = load_params("params.yaml")
PERSONA_MARKER = re.compile(r'"persona": "(cro|growth|capital)"')
BASE_TIME = datetime(2026, 12, 1, tzinfo=UTC)


class FakeScorer:
    """Deterministic Tier 1 double returning full version metadata."""

    def score(
        self, company_id: str, raw_features: Mapping[str, float | int]
    ) -> tuple[float, str, Tier1Meta]:
        assert company_id
        assert len(raw_features) == 94
        return 0.01, "BBB", {
            "model_family": "xgboost",
            "calibration_method": "isotonic",
            "model_version": "v1",
            "brier_score": 0.020766,
            "roc_auc": 0.959496,
        }


def _verdict(
    persona: str,
    *,
    recommendation: str = "conditional",
    lean: float = 0.0,
    confidence: float = 0.8,
    rationale: str | None = None,
    limitations: list[str] | None = None,
) -> str:
    return json.dumps(
        {
            "persona": persona,
            "recommendation": recommendation,
            "lean": lean,
            "confidence": confidence,
            "rationale": rationale or f"RATIONALE-{persona.upper()} auditable reasoning.",
            "limitations": limitations or [f"LIMITATION-{persona.upper()}"],
        }
    )


def _agreed(
    rationale: str | None = None, limitations: list[str] | None = None
) -> dict[str, str | GatewayError]:
    return {
        persona: _verdict(persona, rationale=rationale, limitations=limitations)
        for persona in ("cro", "growth", "capital")
    }


def _diverged() -> dict[str, str | GatewayError]:
    return {
        "cro": _verdict("cro", recommendation="approve", lean=1.0),
        "growth": _verdict("growth", recommendation="conditional", lean=0.0),
        "capital": _verdict("capital", recommendation="reject", lean=-1.0),
    }


def _failed() -> dict[str, str | GatewayError]:
    return {
        persona: GatewayError(
            GatewayErrorCategory.CONFIG_OR_AUTH_ERROR,
            "provider key unavailable",
            provider="test",
        )
        for persona in ("cro", "growth", "capital")
    }


class ScriptedGateway:
    """Per-persona scripted completer for the real Tier 3 graph."""

    def __init__(self, replies: dict[str, str | GatewayError]) -> None:
        self.replies = replies
        self.requests: list[GatewayRequest] = []

    def complete(self, request: GatewayRequest) -> GatewayResult:
        self.requests.append(request)
        match = PERSONA_MARKER.search(request.messages[0].content)
        persona = match.group(1) if match else "unknown"
        reply = self.replies[persona]
        if isinstance(reply, GatewayError):
            raise reply
        return GatewayResult(
            correlation_id=request.correlation_id,
            content=reply,
            provider="fake-provider",
            model="fake-model",
            latency_ms=1.0,
            usage=ProviderUsage(
                prompt_tokens=10,
                completion_tokens=20,
                total_tokens=30,
            ),
            cost_usd=0.0,
        )


def _request(
    company_id: str | None = None, mode: ExecutionMode = ExecutionMode.OFFLINE_REPLAY
) -> AssessmentRequest:
    profile = load_sample_profiles()["sme-manufacturing-stable"]
    request = build_request(profile, mode)
    if company_id is not None:
        request = request.model_copy(update={"company_id": company_id})
    return request


@pytest.fixture()
def dashboard_params() -> AppConfig:
    """Validated project params for dashboard tests."""
    return PARAMS


@pytest.fixture()
def dashboard_store(tmp_path) -> AuditStore:
    """Initialized append-only store under `tmp_path`."""
    store = AuditStore(tmp_path / "audit.db")
    store.initialize()
    return store


SeedRun = Callable[..., str]


@pytest.fixture()
def seed_run(dashboard_store: AuditStore) -> SeedRun:
    """Seed a persisted run through the real orchestrator and return its id."""
    counter = 0

    def seed(
        outcome: str = "success",
        *,
        run_id: str | None = None,
        company_id: str | None = None,
        rationale: str | None = None,
        limitations: list[str] | None = None,
        execution_mode: ExecutionMode = ExecutionMode.OFFLINE_REPLAY,
    ) -> str:
        nonlocal counter
        counter += 1
        replies = {
            "success": _agreed(rationale, limitations),
            "escalate": _diverged(),
            "incomplete": _failed(),
        }[outcome]
        return run_assessment(
            _request(company_id, execution_mode),
            FakeScorer(),
            dashboard_store,
            ScriptedGateway(replies),
            PARAMS,
            run_id=run_id or f"run-dashboard-{counter:03d}",
            created_at=BASE_TIME + timedelta(minutes=counter),
        )

    return seed


@pytest.fixture()
def runner_factory(
    dashboard_store: AuditStore,
) -> Callable[..., Callable[[AssessmentRequest], str]]:
    """Build a real-orchestrator runner for a chosen scripted outcome."""

    def factory(outcome: str = "success") -> Callable[[AssessmentRequest], str]:
        replies = {
            "success": _agreed(),
            "escalate": _diverged(),
            "incomplete": _failed(),
        }[outcome]

        def run(request: AssessmentRequest) -> str:
            return run_assessment(
                request,
                FakeScorer(),
                dashboard_store,
                ScriptedGateway(replies),
                PARAMS,
            )

        return run

    return factory


@pytest.fixture()
def assessment_runner(
    runner_factory: Callable[..., Callable[[AssessmentRequest], str]],
) -> Callable[[AssessmentRequest], str]:
    """Real orchestrator bound to a scripted success completer."""
    return runner_factory("success")


BuildApp = Callable[..., FastAPI]


@pytest.fixture()
def build_app(
    dashboard_store: AuditStore,
    assessment_runner: Callable[[AssessmentRequest], str],
) -> BuildApp:
    """Factory returning the real app with injected test collaborators."""

    def build(
        runner: Callable[[AssessmentRequest], str] | None = assessment_runner,
        gateway_factory: Callable[[], GatewayCompleter] | None = None,
    ) -> FastAPI:
        return create_app(
            audit_store=dashboard_store,
            scorer=FakeScorer(),
            settings=PARAMS,
            gateway_factory=gateway_factory,
            orchestrator=runner,
        )

    return build
