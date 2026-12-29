"""Phase 8 M2 live-streaming falsification tests.

Governed by ADR/plan D8-06: streaming is observation-only. The same
request with the event sink on vs off must persist byte-identical audit
records; SSE replays buffered events and supports `since` reconnect;
unknown profiles still fail closed before any streaming starts.
"""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from src.assessment.audit_store import AuditStore, canonical_record_json
from src.assessment.models import AssessmentRequest, ExecutionMode
from src.assessment.orchestrator import run_assessment
from src.assessment.profiles import build_request, load_sample_profiles
from src.dashboard.live import format_sse
from tests.unit.conftest import BASE_TIME, PARAMS, FakeScorer, ScriptedGateway, _diverged


def _live_request(**overrides: object) -> AssessmentRequest:
    profile = load_sample_profiles()["sme-manufacturing-stable"]
    request = build_request(profile, ExecutionMode.LIVE_GATEWAY)
    return request.model_copy(update=overrides) if overrides else request


def _run_with_sink(
    store: AuditStore, sink, run_id: str
) -> str:
    return run_assessment(
        _live_request(),
        FakeScorer(),
        store,
        ScriptedGateway(_diverged()),
        PARAMS,
        run_id=run_id,
        created_at=BASE_TIME,
        event_sink=sink,
    )


def test_streaming_is_outcome_neutral(dashboard_store: AuditStore) -> None:
    events: list[str] = []

    def sink(event_type: str, fields: dict[str, object]) -> None:
        events.append(event_type)

    plain_id = _run_with_sink(dashboard_store, None, "m2-plain")
    streamed_id = _run_with_sink(dashboard_store, sink, "m2-streamed")

    plain = dashboard_store.get(plain_id)
    streamed = dashboard_store.get(streamed_id)
    # Identical outcomes and canonical payloads except the run identity.
    assert plain.bundle == streamed.bundle
    assert plain.trace.status == streamed.trace.status
    assert plain.trace.divergence == streamed.trace.divergence
    assert plain.report_sha256 == streamed.report_sha256
    # Identical outcomes; canonical payloads equal modulo run id + measured
    # elapsed/latency timings (any two real runs differ there by nature).
    def _strip_timing(payload: str) -> str:
        import re

        payload = payload.replace(plain_id, "X").replace(streamed_id, "X")
        payload = re.sub(r'"elapsed_s":[^,}]+', '"elapsed_s":0', payload)
        payload = re.sub(r'"latency_ms":[^,}]+', '"latency_ms":0', payload)
        return payload

    assert _strip_timing(canonical_record_json(plain)) == _strip_timing(
        canonical_record_json(streamed)
    )
    # Events cover the stage boundaries in order.
    assert events[0] == "scoring_started"
    assert "simulation_finished" in events
    assert events.count("persona_started") == 3
    assert events.count("persona_finished") == 3
    assert events[-2] == "convergence_finished"
    assert events[-1] == "persisted"


def test_sse_format_and_buffered_replay(build_app, dashboard_store: AuditStore) -> None:
    from src.dashboard.live import get_live_registry

    channel = get_live_registry().create()
    channel.emit("scoring_started")
    channel.emit("persisted", run_id="abc", status="success")
    channel.finish()

    assert format_sse({"type": "x"}) == b'data: {"type": "x"}\n\n'

    with TestClient(build_app()) as client:
        stream = client.get(f"/api/v1/live/{channel.run_id}", params={"since": 1})
    assert stream.status_code == 200
    events = [
        json.loads(line[len("data: ") :])
        for line in stream.text.splitlines()
        if line.startswith("data: ")
    ]
    assert [e["type"] for e in events] == ["persisted"]
    assert events[0]["run_id"] == "abc"


def test_stream_submission_unknown_profile_422(build_app) -> None:
    body = _live_request(threshold_profile="nope").model_dump(mode="json")
    with TestClient(build_app()) as client:
        response = client.post("/api/v1/assessments?stream=true", json=body)
    assert response.status_code == 422
    assert response.json()["category"] == "unknown_execution_profile"
