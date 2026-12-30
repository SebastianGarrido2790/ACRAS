"""Stage 6 HTML view tests: submission, queue, report detail, trace, errors.

Governed by:
    P6-02-FR-06..12, FR-14, FR-15 (`002-risk-dashboard-api/spec.md`).
    D6-03a: read-only escalation surfacing; no disposition control.
    INV-10: every page states that the system is decision support only.

Views are rendered with `TestClient` over a `tmp_path` store and scripted runs.
"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import FastAPI
from fastapi.testclient import TestClient

BuildApp = Callable[..., FastAPI]
SeedRun = Callable[..., str]


def test_home_renders_presets_form_and_governance(build_app: BuildApp) -> None:
    with TestClient(build_app()) as client:
        response = client.get("/")

    assert response.status_code == 200
    text = response.text
    assert "Start an SME assessment" in text
    assert "Agentic Credit Risk &amp; Analysis System" in text
    assert text.index("<h1>How ACRAS works</h1>") < text.index("<h2>Who this is for</h2>")
    assert "Who this is for" in text
    assert "How ACRAS works" in text
    assert "Ana — SME Credit Analyst" in text
    assert "Offline replay" in text
    assert "Inputs are locked to the selected preset" in text
    assert "Advanced: submit a full JSON profile" in text
    assert "Financial information" in text
    assert "sme-manufacturing-stable" in text
    assert "sme-retail-stressed" in text
    # Footer is end-user copy: technical calibration metrics live in the trace/API.
    assert "0.022884" not in text
    assert "provisional-phase5" not in text
    assert "does not approve loans" in text
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in response.headers["content-security-policy"]


def test_queue_surfaces_escalate_and_incomplete(
    build_app: BuildApp, seed_run: SeedRun
) -> None:
    seed_run("success")
    escalate = seed_run("escalate")
    incomplete = seed_run("incomplete")

    with TestClient(build_app()) as client:
        response = client.get("/queue")

    assert response.status_code == 200
    text = response.text
    assert escalate in text
    assert incomplete in text
    assert "divergence_threshold" in text
    assert "gateway_failure" in text
    assert "OFFLINE REPLAY - NOT LIVE LLM INFERENCE" in text
    assert "read-only" in text.lower()
    assert "human review" in text.lower()
    assert "alert-replay" in text


def test_queue_filter_excludes_success(
    build_app: BuildApp, seed_run: SeedRun
) -> None:
    success = seed_run("success")
    escalate = seed_run("escalate")

    with TestClient(build_app()) as client:
        response = client.get("/queue?status=escalate")

    assert response.status_code == 200
    assert escalate in response.text
    assert success not in response.text


def test_queue_rejects_unknown_filter(build_app: BuildApp) -> None:
    with TestClient(build_app()) as client:
        response = client.get("/queue?status=bogus")

    assert response.status_code == 400
    assert "Unknown queue filter" in response.text


def test_report_detail_renders_every_required_field(
    build_app: BuildApp, seed_run: SeedRun
) -> None:
    run_id = seed_run("escalate")

    with TestClient(build_app()) as client:
        response = client.get(f"/runs/{run_id}")

    assert response.status_code == 200
    text = response.text
    assert "PD — probability of default" in text
    assert "Credit rating" in text
    assert "Probability of default range (P10 / P50 / P90)" in text
    assert "Persona divergence" in text
    assert "Model confidence" in text
    assert "Financial ratios" in text
    assert "Provenance" in text
    assert "CRO" in text
    assert "Growth" in text
    assert "Capital" in text
    assert "RATIONALE-CRO" in text
    assert "LIMITATION-CRO" in text
    assert "divergence_threshold" in text
    assert "HUMAN REVIEW REQUIRED" in text
    assert "does not approve loans" in text
    assert "OFFLINE REPLAY - NOT LIVE LLM INFERENCE" in text
    assert 'class="alert alert-replay"' in text


def test_incomplete_detail_shows_no_report(
    build_app: BuildApp, seed_run: SeedRun
) -> None:
    run_id = seed_run("incomplete")

    with TestClient(build_app()) as client:
        response = client.get(f"/runs/{run_id}")

    assert response.status_code == 200
    text = response.text
    assert "INCOMPLETE" in text
    assert "No report generated" in text
    assert "gateway_failure" in text
    assert "RATIONALE-CRO" not in text
    assert "Deterministic report" not in text


def test_trace_view_renders_manifest_bounds_and_verify_action(
    build_app: BuildApp, seed_run: SeedRun
) -> None:
    run_id = seed_run("success")

    with TestClient(build_app()) as client:
        response = client.get(f"/runs/{run_id}/trace")

    assert response.status_code == 200
    text = response.text
    assert "Version manifest" in text
    assert "Recorded execution trace" in text
    assert "Monte Carlo risk distribution" in text
    assert "What the Monte Carlo engine does" in text
    assert "How to read it" in text
    assert "Reading the percentiles" in text
    assert "What the scoring model returns" in text
    assert "groups scenarios with similar PDs into one small range" in text
    assert "Recomputed P10/P50/P90 match the stored band" in text
    assert "Reviewer prompt version" in text
    assert "Conservative CV Brier (audit)" in text
    assert "Bounds" in text
    assert "Gateway calls" in text
    assert "Provider attempts" in text
    assert "fake-provider" in text
    assert "Verify &amp; Reconstruct" in text
    assert f'data-run-id="{run_id}"' in text
    assert "0.022884" in text
    assert "OFFLINE REPLAY - NOT LIVE LLM INFERENCE" in text
    assert 'class="alert alert-replay"' in text


def test_home_page_flags_replay_runs(
    build_app: BuildApp, seed_run: SeedRun
) -> None:
    seed_run("success")

    with TestClient(build_app()) as client:
        response = client.get("/")

    assert response.status_code == 200
    assert "OFFLINE REPLAY - NOT LIVE LLM INFERENCE" in response.text
    assert 'class="alert alert-replay"' in response.text


def test_error_page_has_no_replay_disclaimer(build_app: BuildApp) -> None:
    with TestClient(build_app()) as client:
        response = client.get("/runs/missing-run")

    assert response.status_code == 404
    assert "OFFLINE REPLAY" not in response.text
    assert "0.022884" not in response.text


def test_unknown_run_renders_404_page(build_app: BuildApp) -> None:
    with TestClient(build_app()) as client:
        response = client.get("/runs/missing-run")

    assert response.status_code == 404
    assert "Audit record not found" in response.text
    assert "does not approve loans" in response.text


def test_pdf_report_renders_decision_layout(
    build_app: BuildApp, seed_run: SeedRun
) -> None:
    run_id = seed_run("escalate")

    with TestClient(build_app()) as client:
        pdf_page = client.get(f"/runs/{run_id}/pdf")
        detail = client.get(f"/runs/{run_id}")

    assert pdf_page.status_code == 200
    text = pdf_page.text
    assert "CREDIT RISK REPORT" in text
    assert "Executive summary" in text
    assert "Strengths" in text
    assert "Weaknesses &amp; alerts" in text
    assert "HUMAN REVIEW REQUIRED" in text or "Human review required" in text
    assert "OFFLINE REPLAY - NOT LIVE LLM INFERENCE" in text
    # Distribution chart is trace-only (owner direction 2026-12-24).
    assert "Monte Carlo risk distribution" not in text
    assert "Monte Carlo risk distribution" not in detail.text
    assert "Download PDF report" in detail.text
    assert f"/runs/{run_id}/pdf?auto=1" in detail.text
    # Detail page embeds a live preview instead of defaulting to raw Markdown.
    assert f"/runs/{run_id}/pdf?preview=1" in detail.text
    assert 'class="report-preview"' in detail.text
    assert "View raw Markdown (audit copy)" in detail.text
    assert 'id="copy-markdown"' in detail.text
    assert 'id="raw-markdown"' in detail.text
    # Download action sits in the Deterministic report section, after its heading.
    assert detail.text.index("Deterministic report") < detail.text.index("Download PDF report")
    # PDF route allows same-origin embedding for that preview (only there).
    assert pdf_page.headers["x-frame-options"] == "SAMEORIGIN"
    assert "frame-ancestors 'self'" in pdf_page.headers["content-security-policy"]


def test_pdf_report_handles_incomplete_without_report(
    build_app: BuildApp, seed_run: SeedRun
) -> None:
    run_id = seed_run("incomplete")

    with TestClient(build_app()) as client:
        response = client.get(f"/runs/{run_id}/pdf")

    assert response.status_code == 200
    assert "INCOMPLETE — HUMAN REVIEW REQUIRED" in response.text
    assert "gateway_failure" in response.text


def test_display_preferences_are_browser_local(build_app: BuildApp, seed_run: SeedRun) -> None:
    """A1 falsification: prefs live only in browser JS/localStorage.

    The panel and persistence key ship in static assets; the backend never
    receives them, so a seeded run's persisted hash is the known stable
    preset digest regardless of any display setting.
    """
    run_id = seed_run("success")

    with TestClient(build_app()) as client:
        home = client.get("/")
        app_js = client.get("/static/app.js")
        first = client.get(f"/runs/{run_id}")
        second = client.get(f"/runs/{run_id}")

    assert 'id="display-prefs"' in home.text
    assert 'id="pref-theme"' in home.text
    assert 'id="pref-numbers"' in home.text
    assert "acras.ui.prefs.v1" in app_js.text
    # Server rendering is prefs-independent: identical bytes, no prefs input channel.
    assert first.status_code == second.status_code == 200
    assert first.text == second.text


def test_queue_search_and_sort_preserve_defaults(
    build_app: BuildApp, seed_run: SeedRun
) -> None:
    first = seed_run("success", company_id="SME-ALPHA-001")
    second = seed_run("success", company_id="SME-BETA-002")

    with TestClient(build_app()) as client:
        default = client.get("/queue?status=all")
        searched = client.get("/queue?status=all&q=beta")
        oldest = client.get("/queue?status=all&sort=oldest")
        by_company = client.get("/queue?status=all&sort=company")
        bogus_sort = client.get("/queue?status=all&sort=bogus")

    # Default: newest first, both present (full ids; 8-char prefixes can collide).
    assert default.text.index(second) < default.text.index(first)
    # Search narrows to the matching company only.
    assert second in searched.text and first not in searched.text
    # Oldest reverses insertion order; company sorts A-Z.
    assert oldest.text.index(first) < oldest.text.index(second)
    assert by_company.text.index("SME-ALPHA-001") < by_company.text.index("SME-BETA-002")
    # Unknown sort falls back to newest (same order as default).
    assert bogus_sort.status_code == 200
    assert bogus_sort.text.index(second) < bogus_sort.text.index(first)
    assert 'id="saved-view-name"' in default.text
    assert "acras.ui.queueViews.v1" in default.text or "saved" in default.text.lower()


def test_profile_selectors_and_nondefault_banner(
    build_app: BuildApp, seed_run: SeedRun, dashboard_store, runner_factory
) -> None:
    """B3: home offers registry profiles; non-default runs carry banners."""
    default_id = seed_run("success")
    # Seed a strict-profile run through the real orchestrator runner.
    from src.assessment.models import ExecutionMode as _EM
    from src.assessment.profiles import build_request, load_sample_profiles

    profile = load_sample_profiles()["sme-manufacturing-stable"]
    request = build_request(profile, _EM.OFFLINE_REPLAY).model_copy(
        update={"threshold_profile": "strict"}
    )
    strict_id = runner_factory("success")(request)

    with TestClient(build_app()) as client:
        home = client.get("/")
        default_page = client.get(f"/runs/{default_id}")
        strict_page = client.get(f"/runs/{strict_id}")
        strict_trace = client.get(f"/runs/{strict_id}/trace")
        strict_pdf = client.get(f"/runs/{strict_id}/pdf")

    assert 'id="threshold-profile"' in home.text
    assert 'id="model-preset"' in home.text
    assert "promoted_xgboost_isotonic" not in home.text or "Brier" in home.text
    assert "Non-default profile" not in default_page.text
    assert "Non-default profile" in strict_page.text
    assert "strict" in strict_page.text
    assert "Non-default profile" in strict_trace.text
    assert "Non-default profile" in strict_pdf.text
