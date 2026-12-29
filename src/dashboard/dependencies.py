"""App-state wiring and execution-mode dispatch for the Phase 6 dashboard.

Governed by:
    P6-02-FR-05: `/health` reports audit-store and Tier 1 scorer readiness.
    P6-02-FR-13: `live_gateway` and `offline_replay` are explicit, isolated
        execution modes; replay validates against checked-in presets only.
    P6-02-FR-16: interactive Tier 3 pacing is a bounded runtime option; the
        graph's `60s` / `6`-call / `$0.05` caps stay untouched.
    D6-04 (approved): the dashboard is a separate presentation layer injected
        with `P6-01` components; `src/tier1_ml/` and the lean serving container
        stay untouched.
    INV-6: live Tier 3 traffic routes through the shared `GatewayService`.

Defaults are concrete so `create_app()` starts the real application, while tests
inject a `tmp_path` `AuditStore` and deterministic doubles. The Tier 1 scorer and
the live gateway are built lazily: importing the app must not require the
promoted bundle or provider credentials, and a missing artifact degrades
`/health` instead of crashing the process.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from src.agents.persona_worker import GatewayCompleter
from src.assessment.audit_store import AuditStore
from src.assessment.models import AssessmentRequest, ExecutionMode
from src.assessment.orchestrator import run_assessment
from src.assessment.profiles import SampleProfile, load_sample_profiles
from src.assessment.tier1_client import (
    InProcessTier1Scorer,
    Tier1Meta,
    Tier1Scorer,
    Tier1ScoringError,
)
from src.config.loader import AppConfig, load_params
from src.dashboard.replay import ReplayLibrary
from src.gateway.config import GatewayConfig
from src.gateway.contracts import GatewayRequest, GatewayResult
from src.gateway.service import GatewayService

ScorerFactory = Callable[[], Tier1Scorer]
GatewayFactory = Callable[[], GatewayCompleter]
AssessmentRunner = Callable[[AssessmentRequest], str]
GatewayBuilder = Callable[[GatewayConfig], GatewayCompleter]

#: Upper bound for interactive Tier 3 pacing (`P6-02-FR-16`).
MAX_CALL_DELAY_S: float = 5.0

__all__ = [
    "MAX_CALL_DELAY_S",
    "AssessmentExecutor",
    "AssessmentRunner",
    "DashboardDependencies",
    "GatewayFactory",
    "GatewayNotConfiguredError",
    "LazyGateway",
    "LazyTier1Scorer",
    "PacedGatewayCompleter",
    "ScorerFactory",
    "UnknownProfileError",
    "build_dependencies",
    "scorer_health",
]


class GatewayNotConfiguredError(RuntimeError):
    """Raised when a live assessment runs without gateway provider pins."""


class UnknownProfileError(ValueError):
    """Request named an unregistered threshold profile or model preset (422)."""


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
        self._by_preset: dict[str, Tier1Scorer] = {}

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

    def scorer_for_preset(self, bundle_path: str) -> Tier1Scorer:
        """Return a lazily built in-process scorer for a certified preset bundle.

        Only registry-validated preset paths may reach here (executor checks
        membership first); construction mirrors the default lazy path.
        """
        cached = self._by_preset.get(bundle_path)
        if cached is not None:
            return cached
        with self._lock:
            cached = self._by_preset.get(bundle_path)
            if cached is None:
                cached = InProcessTier1Scorer(bundle_path=bundle_path)
                self._by_preset[bundle_path] = cached
            return cached

    def health(self) -> tuple[bool, str | None]:
        """Return `(ready, error_category)`; never raises."""
        return self._load() is not None, self._error


class LazyGateway:
    """Build the shared `GatewayService` on first live call and reuse it.

    Reuse keeps the process-local circuit-breaker state meaningful across
    requests. Construction never resolves credentials, so an unconfigured or
    key-less environment fails only when a live call is attempted.
    """

    def __init__(
        self,
        config: AppConfig,
        builder: GatewayBuilder = GatewayService,
    ) -> None:
        self._config = config
        self._builder = builder
        self._gateway: GatewayCompleter | None = None
        self._lock = threading.Lock()

    def __call__(self) -> GatewayCompleter:
        """Return the cached gateway, building it once on demand."""
        if self._gateway is not None:
            return self._gateway
        with self._lock:
            if self._gateway is None:
                gateway_config = self._config.gateway
                if gateway_config is None:
                    raise GatewayNotConfiguredError(
                        "Live assessments require gateway provider pins."
                    )
                self._gateway = self._builder(gateway_config)
        return self._gateway


class PacedGatewayCompleter:
    """Serialize Tier 3 calls with a bounded delay between subsequent calls.

    Pacing is applied outside `graph.py`; the graph's own time, call, and cost
    caps continue to bound each report.
    """

    def __init__(
        self,
        gateway: GatewayCompleter,
        call_delay_s: float = 0.0,
        *,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not 0.0 <= call_delay_s <= MAX_CALL_DELAY_S:
            raise ValueError(
                f"`call_delay_s` must be within 0.0-{MAX_CALL_DELAY_S}, "
                f"got {call_delay_s!r}."
            )
        self._gateway = gateway
        self._delay = call_delay_s
        self._sleep = sleep
        self._calls = 0

    def complete(self, request: GatewayRequest) -> GatewayResult:
        """Pace and delegate one completion."""
        if self._delay > 0.0 and self._calls > 0:
            self._sleep(self._delay)
        self._calls += 1
        return self._gateway.complete(request)


@dataclass(frozen=True)
class AssessmentExecutor:
    """Dispatch one request to the configured execution mode.

    `offline_replay` requires an exact checked-in preset match and replays its
    scripted verdicts; `live_gateway` routes through the shared gateway. Both
    paths run real Tier 1, Tier 2, convergence, report, and persistence.
    """

    scorer: Tier1Scorer
    store: AuditStore
    config: AppConfig
    gateway_factory: GatewayFactory
    replay: ReplayLibrary

    def __call__(self, request: AssessmentRequest) -> str:
        """Execute and persist one assessment, returning its run id."""
        scorer = self._scorer_for(request)
        gateway = self._gateway_for(request)
        return run_assessment(request, scorer, self.store, gateway, self.config)

    def run_live_async(self, request: AssessmentRequest, channel: Any) -> None:
        """Run one live assessment in a daemon thread, emitting to `channel`.

        Phase 8 M2: observer-only streaming — the channel sink cannot
        influence scoring, verdicts, or persistence. Errors are emitted as
        `failed` events; the persisted record (when produced) is truth.
        """

        def _work() -> None:
            lock = threading.Lock()

            def sink(event_type: str, fields: dict[str, object]) -> None:
                with lock:
                    channel.emit(event_type, **fields)

            try:
                scorer = self._scorer_for(request)
                gateway = self._gateway_for(request)
                run_assessment(
                    request, scorer, self.store, gateway, self.config, event_sink=sink
                )
            except Exception as exc:  # surfaced as event, never swallowed silently
                sink("failed", {"error_category": type(exc).__name__})
            finally:
                channel.finish()

        thread = threading.Thread(
            target=_work, name=f"acras-live-{channel.run_id[:8]}", daemon=True
        )
        thread.start()

    def _scorer_for(self, request: AssessmentRequest) -> Tier1Scorer:
        """Resolve the certified preset scorer (ADR-037); unknown ids -> 422."""
        profiles = self.config.execution_profiles
        if profiles is None:
            if request.threshold_profile is not None or request.model_preset is not None:
                raise UnknownProfileError("Execution profiles are not configured.")
            return self.scorer
        threshold_id = request.threshold_profile or profiles.default_threshold_profile
        preset_id = request.model_preset or profiles.default_model_preset
        if threshold_id not in profiles.threshold_profile_ids:
            raise UnknownProfileError(f"Unknown threshold profile: {threshold_id!r}.")
        if preset_id not in profiles.model_preset_ids:
            raise UnknownProfileError(f"Unknown model preset: {preset_id!r}.")
        if preset_id == profiles.default_model_preset:
            return self.scorer
        preset = profiles.model_preset(preset_id)
        lazy = self.scorer
        scorer_for = getattr(lazy, "scorer_for_preset", None)
        if callable(scorer_for):
            return scorer_for(preset.bundle_path)  # type: ignore[no-any-return]
        return InProcessTier1Scorer(bundle_path=preset.bundle_path)

    def _gateway_for(self, request: AssessmentRequest) -> GatewayCompleter:
        if request.execution_mode is ExecutionMode.OFFLINE_REPLAY:
            return self.replay.completer(self.replay.preset_id_for(request))
        gateway = self.gateway_factory()
        if self.config.tier3.call_delay_s > 0.0:
            return PacedGatewayCompleter(gateway, self.config.tier3.call_delay_s)
        return gateway


@dataclass(frozen=True)
class DashboardDependencies:
    """Injected collaborators shared by the dashboard routes and views."""

    config: AppConfig
    audit_store: AuditStore
    scorer: Tier1Scorer
    presets: dict[str, SampleProfile]
    replay: ReplayLibrary
    gateway_factory: GatewayFactory
    runner: AssessmentRunner | None = None
    registry_error: str | None = None
    executor: AssessmentExecutor | None = None


def build_dependencies(
    *,
    audit_store: AuditStore | None = None,
    scorer: Tier1Scorer | None = None,
    settings: AppConfig | None = None,
    gateway_factory: GatewayFactory | None = None,
    orchestrator: AssessmentRunner | None = None,
    presets: dict[str, SampleProfile] | None = None,
    replay_library: ReplayLibrary | None = None,
) -> DashboardDependencies:
    """Build concrete defaults only where the caller did not inject a collaborator."""
    config = settings if settings is not None else load_params()
    store = audit_store if audit_store is not None else AuditStore()
    tier1_scorer = scorer if scorer is not None else LazyTier1Scorer()
    sample_profiles = presets if presets is not None else load_sample_profiles()
    replay = (
        replay_library
        if replay_library is not None
        else ReplayLibrary.from_defaults(sample_profiles)
    )
    live_gateway = (
        gateway_factory if gateway_factory is not None else LazyGateway(config)
    )
    runner = orchestrator
    executor: AssessmentExecutor | None = None
    if runner is None:
        executor = AssessmentExecutor(
            scorer=tier1_scorer,
            store=store,
            config=config,
            gateway_factory=live_gateway,
            replay=replay,
        )
        runner = executor
    return DashboardDependencies(
        config=config,
        audit_store=store,
        scorer=tier1_scorer,
        presets=sample_profiles,
        replay=replay,
        gateway_factory=live_gateway,
        runner=runner,
        executor=executor,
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
