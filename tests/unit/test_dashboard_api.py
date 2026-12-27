"""Stage 6-7 API tests: presets, submission, run listing, trace, reconstruction.

Governed by:
    P6-02-FR-01..04, FR-08, FR-11..14 (`002-risk-dashboard-api/spec.md`).
    Stage 6 decision: integrity mismatch returns `422`; store failures fail
        closed with typed `503`; no approval field is emitted.
    Stage 7: run-bearing responses carry the execution-mode badge, including
        `OFFLINE REPLAY - NOT LIVE LLM INFERENCE`.

All requests run offline through `TestClient` with a `tmp_path` SQLite store and
a scripted completer; no provider, network, bundle, or DVC dependency.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.assessment.audit_store import AuditStore
from src.assessment.models import AssessmentRequest
from src.assessment.profiles import load_sample_profiles

BuildApp = Callable[..., FastAPI]
RunnerFactory = Callable[..., Callable[[AssessmentRequest], str]]
SeedRun = Callable[..., str]

PRESET = "sme-manufacturing-stable"


def _payload(preset_id: str = PRESET, mode: str = "offline_replay") -> dict[str, Any]:
    profile = load_sample_profiles()[preset_id]
    return {**profile.profile, "execution_mode": mode}


def _assert_no_approval_field(node: object) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            assert key not in {"approved", "approval", "loan_approved"}
            _assert_no_approval_field(value)
    elif isinstance(node, list):
        for item in node:
            _assert_no_approval_field(item)


def test_presets_return_checked_in_dual_blocks(build_app: BuildApp) -> None:
    with TestClient(build_app()) as client:
        response = client.get("/api/v1/presets")

    assert response.status_code == 200
    presets = response.json()["presets"]
    assert {preset["preset_id"] for preset in presets} == {
        "sme-manufacturing-stable",
        "sme-retail-stressed",
    }
    for preset in presets:
        assert len(preset["profile"]["raw_features"]) == 94
        assert len(preset["profile"]["accounting_profile"]) == 11


def test_submit_assessment_returns_verified_success(build_app: BuildApp) -> None:
    with TestClient(build_app()) as client:
        response = client.post("/api/v1/assessments", json=_payload())

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "success"
    assert body["human_review_required"] is False
    assert body["execution_mode"] == "offline_replay"
    assert body["mode_badge"] == "OFFLINE REPLAY - NOT LIVE LLM INFERENCE"
    assert body["report"] is not None
    assert len(body["report"]["personas"]) == 3
    assert body["report_sha256"] is not None
    assert body["governance"]["tier1_cv_brier"] == 0.022884
    assert body["governance"]["gate4_status"] == "not passed"
    _assert_no_approval_field(body)


def test_submit_incomplete_returns_null_report(
    build_app: BuildApp, runner_factory: RunnerFactory
) -> None:
    with TestClient(build_app(runner_factory("incomplete"))) as client:
        response = client.post("/api/v1/assessments", json=_payload())

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "incomplete"
    assert body["human_review_required"] is True
    assert body["report"] is None
    assert body["report_sha256"] is None


def test_submit_without_injected_runner_uses_mode_dispatcher(
    build_app: BuildApp, dashboard_store: AuditStore
) -> None:
    with TestClient(build_app(None)) as client:
        response = client.post("/api/v1/assessments", json=_payload())

    assert response.status_code == 201
    body = response.json()
    assert body["execution_mode"] == "offline_replay"
    assert body["mode_badge"] == "OFFLINE REPLAY - NOT LIVE LLM INFERENCE"
    assert body["governance"]["tier1_cv_brier"] == 0.022884
    assert dashboard_store.count_runs() == 1


def test_invalid_request_returns_422_without_record(
    build_app: BuildApp, dashboard_store: AuditStore
) -> None:
    payload = _payload()
    del payload["accounting_profile"]

    with TestClient(build_app()) as client:
        response = client.post("/api/v1/assessments", json=payload)

    assert response.status_code == 422
    assert dashboard_store.count_runs() == 0


def test_list_runs_filters_and_orders_newest_first(
    build_app: BuildApp, seed_run: SeedRun
) -> None:
    success = seed_run("success")
    escalate = seed_run("escalate")
    incomplete = seed_run("incomplete")

    with TestClient(build_app()) as client:
        all_runs = client.get("/api/v1/runs").json()["runs"]
        escalated = client.get("/api/v1/runs?status=escalate").json()["runs"]
        needs_review = client.get("/api/v1/runs?status=needs_review").json()["runs"]

    assert [run["run_id"] for run in all_runs] == [incomplete, escalate, success]
    assert [run["run_id"] for run in escalated] == [escalate]
    assert [run["run_id"] for run in needs_review] == [incomplete, escalate]
    assert needs_review[0]["reasons"]
    assert "approved" not in needs_review[0]
    assert {run["mode_badge"] for run in all_runs} == {
        "OFFLINE REPLAY - NOT LIVE LLM INFERENCE"
    }


def test_run_detail_returns_verified_report(
    build_app: BuildApp, seed_run: SeedRun
) -> None:
    run_id = seed_run("escalate")

    with TestClient(build_app()) as client:
        response = client.get(f"/api/v1/runs/{run_id}")

    assert response.status_code == 200
    body = response.json()
    assert body["run"]["status"] == "escalate"
    assert body["run"]["reasons"] == ["divergence_threshold"]
    assert body["run"]["mode_badge"] == "OFFLINE REPLAY - NOT LIVE LLM INFERENCE"
    assert body["report"]["status"] == "escalate"
    assert len(body["report"]["personas"]) == 3
    assert body["governance"]["gate4_label"] == "Gate 4 not passed"
    _assert_no_approval_field(body)


def test_unknown_run_returns_404(build_app: BuildApp) -> None:
    with TestClient(build_app()) as client:
        response = client.get("/api/v1/runs/does-not-exist")

    assert response.status_code == 404
    assert response.json()["category"] == "not_found"


def test_trace_returns_full_audit_record(
    build_app: BuildApp, seed_run: SeedRun
) -> None:
    run_id = seed_run("success")

    with TestClient(build_app()) as client:
        response = client.get(f"/api/v1/runs/{run_id}/trace")

    assert response.status_code == 200
    record = response.json()["record"]
    assert record["run_id"] == run_id
    assert record["audit_schema_version"] == "1.0"
    assert record["trace"]["status"] == "success"
    assert "bounds" in record["trace"]
    assert record["versions"]["tier3"]["prompt_version"]
    assert response.json()["mode_badge"] == "OFFLINE REPLAY - NOT LIVE LLM INFERENCE"
    assert response.json()["governance"]["tier1_cv_brier"] == 0.022884
    assert "api_key" not in response.text.lower()
    assert "secret" not in response.text.lower()


def test_reconstruct_verifies_and_handles_incomplete(
    build_app: BuildApp, seed_run: SeedRun
) -> None:
    success = seed_run("success")
    incomplete = seed_run("incomplete")

    with TestClient(build_app()) as client:
        verified = client.get(f"/api/v1/runs/{success}/reconstruct")
        absent = client.get(f"/api/v1/runs/{incomplete}/reconstruct")

    assert verified.status_code == 200
    assert verified.json()["verified"] is True
    assert verified.json()["execution_mode"] == "offline_replay"
    assert verified.json()["mode_badge"] == "OFFLINE REPLAY - NOT LIVE LLM INFERENCE"
    assert verified.json()["report"] is not None

    assert absent.status_code == 200
    assert absent.json()["verified"] is None
    assert absent.json()["mode_badge"] == "OFFLINE REPLAY - NOT LIVE LLM INFERENCE"
    assert absent.json()["report"] is None


def test_tampered_record_returns_422_integrity_error(
    build_app: BuildApp, seed_run: SeedRun, dashboard_store: AuditStore
) -> None:
    run_id = seed_run("success")
    with sqlite3.connect(str(dashboard_store.db_path)) as connection:
        connection.execute("DROP TRIGGER audit_runs_no_update")
        connection.execute(
            "UPDATE audit_runs SET record_sha256 = ? WHERE run_id = ?",
            ("0" * 64, run_id),
        )

    with TestClient(build_app()) as client:
        response = client.get(f"/api/v1/runs/{run_id}")

    assert response.status_code == 422
    assert response.json()["category"] == "integrity_error"


def test_invalid_status_filter_returns_422(build_app: BuildApp) -> None:
    with TestClient(build_app()) as client:
        response = client.get("/api/v1/runs?status=unknown")

    assert response.status_code == 422


def test_run_export_json_and_csv_from_stored_record(
    build_app: BuildApp, seed_run: SeedRun
) -> None:
    run_id = seed_run("success")

    with TestClient(build_app()) as client:
        as_json = client.get(f"/api/v1/runs/{run_id}/export.json")
        as_csv = client.get(f"/api/v1/runs/{run_id}/export.csv")
        missing = client.get("/api/v1/runs/nope/export.json")

    assert as_json.status_code == 200
    assert as_json.headers["content-type"].startswith("application/json")
    assert f'acras-run-{run_id}.json' in as_json.headers["content-disposition"]
    payload = as_json.json()
    assert payload["run_id"] == run_id
    assert payload["bundle"]["financial_ratios"]  # stored record, not recomputed

    assert as_csv.status_code == 200
    assert as_csv.headers["content-type"].startswith("text/csv")
    lines = as_csv.text.strip().splitlines()
    assert lines[0].startswith("run_id,created_at,company_id")
    assert run_id in lines[1]
    assert missing.status_code == 404
