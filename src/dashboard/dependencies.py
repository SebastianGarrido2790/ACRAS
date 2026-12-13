"""App-state wiring for the Phase 6 dashboard (P6-02 / P6B-T01).

Governed by:
    P6-02-FR-05: `/health` reports audit-store and Tier 1 scorer readiness.
    D6-04 (approved): the dashboard is a separate presentation layer injected
        with `P6-01` components; `src/tier1_ml/` and the lean serving container
        stay untouched.
    INV-6: live Tier 3 traffic must route through the shared `GatewayService`;
        the factory is injected here but constructed only by the caller.

Defaults are concrete so `create_app()` starts the real application, while tests
inject a `tmp_path` `AuditStore` and deterministic doubles. The Tier 1 scorer is
built lazily: importing the app must not require the promoted bundle, and a
missing artifact degrades `/health` instead of crashing the process.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from src.agents.persona_worker import GatewayCompleter
from src.assessment.audit_store import AuditStore
from src.assessment.models import AssessmentRequest
from src.assessment.profiles import SampleProfile, load_sample_profiles
from src.assessment.tier1_client import (
    InProcessTier1Scorer,
    Tier1Meta,
    Tier1Scorer,
    Tier1ScoringError,
)
from src.config.loader import AppConfig, load_params

ScorerFactory = Callable[[], Tier1Scorer]
GatewayFactory = Callable[[], GatewayCompleter]
AssessmentRunner = Callable[[AssessmentRequest], str]


class LazyTier1Scorer:
    """Build the default in-process scorer on first use and cache the outcome.

    A missing or corrupt promoted bundle is remembered as an error category so
    `/health` can report `ready=false` and every later `score` fails closed with
    the same category instead of retrying disk I/O on each request.
    """

    def __init__(self, factory: ScorerFactory = InProcessTier1Scorer) -> None:
        self._factory = factory
        self._scorer: Tier1Scorer | None = None
        self._error: str | None = None
        self._lock = threading.Lock()

    def _load(self) -> Tier1Scorer | None:
        if self._scorer is not None or self._error is not None:
            return self._scorer
        with self._lock:
            if self._scorer is None and self._error is None:
                try:
                    self._scorer = self._factory()
                except Exception as exc:  # fail closed; category only, no paths
                    self._error = type(exc).__name__
        return self._scorer

    def score(
        self, company_id: str, raw_features: Mapping[str, float | int]
    ) -> tuple[float, str, Tier1Meta]:
        """Score through the lazily built scorer, or raise if it is unavailable."""
        scorer = self._load()
        if scorer is None:
            raise Tier1ScoringError(
                f"Tier 1 scorer unavailable ({self._error or 'uninitialized'})."
            )
        return scorer.score(company_id, raw_features)

    def health(self) -> tuple[bool, str | None]:
        """Return `(ready, error_category)`; never raises."""
        return self._load() is not None, self._error


@dataclass(frozen=True)
class DashboardDependencies:
    """Injected collaborators shared by the dashboard routes and views."""

    config: AppConfig
    audit_store: AuditStore
    scorer: Tier1Scorer
    presets: dict[str, SampleProfile]
    gateway_factory: GatewayFactory | None = field(default=None)
    runner: AssessmentRunner | None = field(default=None)


def build_dependencies(
    *,
    audit_store: AuditStore | None = None,
    scorer: Tier1Scorer | None = None,
    settings: AppConfig | None = None,
    gateway_factory: GatewayFactory | None = None,
    orchestrator: AssessmentRunner | None = None,
    presets: dict[str, SampleProfile] | None = None,
) -> DashboardDependencies:
    """Build concrete defaults only where the caller did not inject a collaborator."""
    return DashboardDependencies(
        config=settings if settings is not None else load_params(),
        audit_store=audit_store if audit_store is not None else AuditStore(),
        scorer=scorer if scorer is not None else LazyTier1Scorer(),
        presets=presets if presets is not None else load_sample_profiles(),
        gateway_factory=gateway_factory,
        runner=orchestrator,
    )


def scorer_health(scorer: Tier1Scorer) -> tuple[bool, str | None]:
    """Probe a scorer without scoring; injected doubles are assumed ready."""
    probe: Any = getattr(scorer, "health", None)
    if callable(probe):
        result = probe()
        if (
            isinstance(result, tuple)
            and len(result) == 2
            and isinstance(result[0], bool)
        ):
            return result[0], result[1] if isinstance(result[1], str) else None
    return True, None


__all__ = [
    "AssessmentRunner",
    "DashboardDependencies",
    "GatewayFactory",
    "LazyTier1Scorer",
    "ScorerFactory",
    "build_dependencies",
    "scorer_health",
]
