"""Stage 7 tests: execution modes, scripted replay, pacing, and disclosures.

Governed by:
    P6-02-FR-13..16 (`002-risk-dashboard-api/spec.md`).
    Q-2 (owner-approved 2026-12-11): replay accepts only unmodified checked-in
        presets; arbitrary client edits are rejected.
    INV-6: live traffic routes through the shared `GatewayService`.
    INV-10: no mode yields an approval field.

All tests run offline through `TestClient` with a `tmp_path` SQLite store, the
real `run_assessment` path, and either the checked-in replay fixture or an
injected gateway double. No provider keys, network, bundle, or DVC dependency.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from src.assessment.audit_store import AuditStore
from src.assessment.models import ExecutionMode
from src.assessment.profiles import build_request, load_sample_profiles
from src.config.loader import Tier3Config, load_params
from src.dashboard.dependencies import (
    MAX_CALL_DELAY_S,
    GatewayNotConfiguredError,
    LazyGateway,
    PacedGatewayCompleter,
)
from src.dashboard.governance import (
    LIVE_GATEWAY_BADGE,
    OFFLINE_REPLAY_BADGE,
)
from src.dashboard.replay import (
    REPLAY_VERDICTS_PATH,
    OfflineReplayGateway,
    ReplayFixtureError,
    ReplayLibrary,
    ReplayProfileError,
    load_replay_verdicts,
)
from src.gateway.contracts import (
    GatewayError,
    GatewayErrorCategory,
    GatewayMessage,
    GatewayMessageRole,
    GatewayRequest,
    GatewayResult,
    ProviderUsage,
)

BuildApp = Callable[..., FastAPI]

STABLE = "sme-manufacturing-stable"
STRESSED = "sme-retail-stressed"
PARAMS = load_params("params.yaml")
PROVIDER_KEYS = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GROQ_API_KEY")


def _payload(preset_id: str = STABLE, mode: str = "offline_replay") -> dict[str, Any]:
    profile = load_sample_profiles()[preset_id]
    return {**profile.profile, "execution_mode": mode}


def test_fixture_covers_every_checked_in_preset() -> None:
    presets = load_sample_profiles()
    verdicts = load_replay_verdicts()

    assert set(verdicts) == set(presets)
    for preset_id, verdict_set in verdicts.items():
        assert set(verdict_set.as_mapping()) == {"cro", "growth", "capital"}
        for verdict in verdict_set.as_mapping().values():
            assert verdict.limitations


def test_replay_fixture_rejects_missing_file(tmp_path: Any) -> None:
    with pytest.raises(ReplayFixtureError):
        load_replay_verdicts(tmp_path / "absent.json")


def test_replay_fixture_rejects_non_object_payload(tmp_path: Any) -> None:
    path = tmp_path / "replay.json"
    path.write_text("[]", encoding="utf-8")

    with pytest.raises(ReplayFixtureError):
        load_replay_verdicts(path)


def test_replay_fixture_rejects_malformed_verdicts(tmp_path: Any) -> None:
    path = tmp_path / "replay.json"
    path.write_text(
        '{"schema_version": "1.0", "presets": {"x": {"cro": {}}}}',
        encoding="utf-8",
    )

    with pytest.raises(ReplayFixtureError):
        load_replay_verdicts(path)


def test_replay_fixture_rejects_persona_key_mismatch(tmp_path: Any) -> None:
    payload = json.loads(
        REPLAY_VERDICTS_PATH.read_text(encoding="utf-8")
    )
    preset = payload["presets"][STABLE]
    preset["cro"], preset["growth"] = preset["growth"], preset["cro"]
    path = tmp_path / "replay.json"
    path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ReplayFixtureError):
        load_replay_verdicts(path)


def test_replay_library_requires_verdicts_for_every_preset() -> None:
    presets = load_sample_profiles()
    request = build_request(presets[STABLE], ExecutionMode.OFFLINE_REPLAY)

    with pytest.raises(ReplayProfileError):
        ReplayLibrary(presets, {}).preset_id_for(request)


def test_lazy_gateway_requires_provider_pins() -> None:
    config = PARAMS.model_copy(update={"gateway": None})
    gateway = LazyGateway(config)

    with pytest.raises(GatewayNotConfiguredError):
        gateway()


def test_lazy_gateway_builds_once_and_is_reused() -> None:
    built: list[_RecordingGateway] = []

    def builder(_: Any) -> _RecordingGateway:
        gateway = _RecordingGateway()
        built.append(gateway)
        return gateway

    gateway = LazyGateway(PARAMS, builder)

    first = gateway()
    second = gateway()

    assert first is second
    assert len(built) == 1


def test_offline_replay_reproduces_preset_through_real_path(
    build_app: BuildApp, dashboard_store: AuditStore
) -> None:
    with TestClient(build_app(None)) as client:
        response = client.post("/api/v1/assessments", json=_payload())

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "success"
    assert body["execution_mode"] == "offline_replay"
    assert body["mode_badge"] == OFFLINE_REPLAY_BADGE
    assert body["report"] is not None
    assert dashboard_store.count_runs() == 1

    record = dashboard_store.get(body["run_id"])
    assert record.execution_mode is ExecutionMode.OFFLINE_REPLAY
    assert record.trace.provider_events
    assert {event.provider for event in record.trace.provider_events} == {
        "offline_replay"
    }
    assert {event.model for event in record.trace.provider_events} == {
        "scripted-preset"
    }
    assert all(
        event.usage is not None and event.usage.total_tokens == 0
        for event in record.trace.provider_events
    )


def test_offline_replay_stressed_preset_escalates(build_app: BuildApp) -> None:
    with TestClient(build_app(None)) as client:
        response = client.post("/api/v1/assessments", json=_payload(STRESSED))

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "escalate"
    assert body["human_review_required"] is True
    assert "divergence_threshold" in body["report"]["reasons"]
    assert body["mode_badge"] == OFFLINE_REPLAY_BADGE
    assert "approved" not in body


def test_offline_replay_rejects_divergent_edits(
    build_app: BuildApp, dashboard_store: AuditStore
) -> None:
    payload = _payload()
    accounting = dict(payload["accounting_profile"])
    key = sorted(accounting)[0]
    accounting[key] = accounting[key] + 1.0
    payload["accounting_profile"] = accounting

    with TestClient(build_app(None)) as client:
        response = client.post("/api/v1/assessments", json=payload)

    assert response.status_code == 422
    assert response.json()["category"] == "replay_profile_rejected"
    assert dashboard_store.count_runs() == 0


def test_offline_replay_rejects_unknown_profile(
    build_app: BuildApp, dashboard_store: AuditStore
) -> None:
    payload = _payload()
    payload["company_id"] = "SME-CUSTOM-999"

    with TestClient(build_app(None)) as client:
        response = client.post("/api/v1/assessments", json=payload)

    assert response.status_code == 422
    assert dashboard_store.count_runs() == 0


def test_offline_replay_never_calls_the_live_gateway(build_app: BuildApp) -> None:
    def _explode() -> Any:
        raise AssertionError("replay must not construct the live gateway")

    with TestClient(build_app(None, gateway_factory=_explode)) as client:
        response = client.post("/api/v1/assessments", json=_payload())

    assert response.status_code == 201
    assert response.json()["execution_mode"] == "offline_replay"


def test_live_gateway_without_keys_is_incomplete(
    build_app: BuildApp, dashboard_store: AuditStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    for key in PROVIDER_KEYS:
        monkeypatch.delenv(key, raising=False)

    with TestClient(build_app(None)) as client:
        response = client.post(
            "/api/v1/assessments", json=_payload(STABLE, "live_gateway")
        )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "incomplete"
    assert body["human_review_required"] is True
    assert body["report"] is None
    assert body["report_sha256"] is None
    assert body["mode_badge"] == LIVE_GATEWAY_BADGE

    record = dashboard_store.get(body["run_id"])
    assert record.execution_mode is ExecutionMode.LIVE_GATEWAY
    assert record.trace.provider_events
    assert {
        event.error_category for event in record.trace.provider_events
    } == {GatewayErrorCategory.CONFIG_OR_AUTH_ERROR}
    assert "gateway_failure" in {reason.value for reason in record.trace.reasons}


class _StaticGateway:
    """Completer double returning one fixed failure category."""

    def __init__(self, category: GatewayErrorCategory) -> None:
        self._category = category
        self.calls = 0

    def complete(self, request: GatewayRequest) -> GatewayResult:
        self.calls += 1
        raise GatewayError(
            self._category,
            "provider unavailable",
            correlation_id=request.correlation_id,
            provider="test",
        )


def test_live_mode_uses_injected_gateway_and_not_fixtures(
    build_app: BuildApp, dashboard_store: AuditStore
) -> None:
    gateway = _StaticGateway(GatewayErrorCategory.DUAL_PROVIDER_FAILURE)

    with TestClient(build_app(None, gateway_factory=lambda: gateway)) as client:
        response = client.post(
            "/api/v1/assessments", json=_payload(STABLE, "live_gateway")
        )

    assert response.status_code == 201
    assert response.json()["status"] == "incomplete"
    assert gateway.calls == 3
    record = dashboard_store.get(response.json()["run_id"])
    assert {event.provider for event in record.trace.provider_events} == {"test"}


class _RecordingGateway:
    """Completer double that succeeds without network I/O."""

    def __init__(self) -> None:
        self.calls = 0

    def complete(self, request: GatewayRequest) -> GatewayResult:
        self.calls += 1
        return GatewayResult(
            correlation_id=request.correlation_id,
            content='{"persona": "cro"}',
            provider="test",
            model="test-model",
            latency_ms=0.0,
            usage=ProviderUsage(
                prompt_tokens=0, completion_tokens=0, total_tokens=0
            ),
            cost_usd=0.0,
        )


def test_pacing_wrapper_delays_only_between_calls() -> None:
    sleeps: list[float] = []
    gateway = _RecordingGateway()
    paced = PacedGatewayCompleter(gateway, 1.5, sleep=sleeps.append)
    request = GatewayRequest(
        correlation_id="pace-1",
        messages=[
            GatewayMessage(role=GatewayMessageRole.SYSTEM, content="test")
        ],
    )

    for _ in range(3):
        paced.complete(request)

    assert gateway.calls == 3
    assert sleeps == [1.5, 1.5]


def test_pacing_default_is_zero_and_capped() -> None:
    assert PARAMS.tier3.call_delay_s == 0.0
    assert MAX_CALL_DELAY_S == 5.0

    with pytest.raises(ValidationError):
        Tier3Config.model_validate(
            {**PARAMS.tier3.model_dump(), "call_delay_s": MAX_CALL_DELAY_S + 0.1}
        )
    with pytest.raises(ValueError):
        PacedGatewayCompleter(_RecordingGateway(), MAX_CALL_DELAY_S + 0.1)


def test_replay_completer_rejects_request_without_persona() -> None:
    verdicts = load_replay_verdicts()[STABLE]
    gateway = OfflineReplayGateway(STABLE, verdicts)

    with pytest.raises(GatewayError) as excinfo:
        gateway.complete(
            GatewayRequest(
                correlation_id="no-persona",
                messages=[
                    GatewayMessage(
                        role=GatewayMessageRole.SYSTEM, content="no marker here"
                    )
                ],
            )
        )

    assert excinfo.value.category is GatewayErrorCategory.CALLER_INPUT_ERROR


def test_replay_library_rejects_unknown_request() -> None:
    presets = load_sample_profiles()
    library = ReplayLibrary.from_defaults(presets)
    request = build_request(presets[STABLE], ExecutionMode.OFFLINE_REPLAY)

    assert library.preset_id_for(request) == STABLE

    edited = request.model_copy(update={"company_id": "SME-OTHER"})
    with pytest.raises(ReplayProfileError):
        library.preset_id_for(edited)
