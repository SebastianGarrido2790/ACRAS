"""Stage 6 security tests: XSS escaping, headers, and read-only surface.

Governed by:
    P6-02-FR-08/FR-11/FR-18 and D6-06: untrusted strings are escaped, no
        post-run mutation endpoint exists, and responses carry no secrets.
    INV-10: no approval field or approval wording is emitted.

Payloads are injected through the real assessment path (company id and persona
rationale) and asserted against rendered HTML.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

BuildApp = Callable[..., FastAPI]
SeedRun = Callable[..., str]


def test_company_id_and_rationale_are_escaped(
    build_app: BuildApp, seed_run: SeedRun
) -> None:
    script = "<script>alert(1)</script>"
    image = "<img src=x onerror=alert(1)>"
    run_id = seed_run(
        "success",
        company_id=f"SME-{script}",
        rationale=image,
        limitations=[script],
    )

    with TestClient(build_app()) as client:
        response = client.get(f"/runs/{run_id}")

    assert response.status_code == 200
    text = response.text
    assert script not in text
    assert image not in text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in text
    assert "&lt;img src=x onerror=alert(1)&gt;" in text


def test_security_headers_on_api_and_html(build_app: BuildApp) -> None:
    with TestClient(build_app()) as client:
        api = client.get("/api/v1/presets")
        page = client.get("/")

    for response in (api, page):
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["referrer-policy"] == "no-referrer"
        policy = response.headers["content-security-policy"]
        assert "script-src 'self'" in policy
        assert "object-src 'none'" in policy
        assert "frame-ancestors 'none'" in policy


def test_only_assessment_submission_exposes_a_mutation_method(
    build_app: BuildApp,
) -> None:
    schema = build_app().openapi()
    mutations: list[tuple[str, str]] = []
    for path, operations in schema["paths"].items():
        for method in ("post", "put", "patch", "delete"):
            if method in operations:
                mutations.append((method.upper(), path))

    assert mutations == [("POST", "/api/v1/assessments")]


def test_templates_never_mark_untrusted_text_safe() -> None:
    for template in Path("src/dashboard/templates").glob("*.html"):
        assert "|safe" not in template.read_text(encoding="utf-8")


def test_html_and_api_do_not_emit_secret_markers(
    build_app: BuildApp, seed_run: SeedRun
) -> None:
    run_id = seed_run("success")
    with TestClient(build_app()) as client:
        detail = client.get(f"/runs/{run_id}")
        trace = client.get(f"/api/v1/runs/{run_id}/trace")

    for response in (detail, trace):
        text = response.text.lower()
        for marker in ("api_key", "apikey", "bearer ", "password", "secret"):
            assert marker not in text


def test_no_approval_wording_on_report_view(
    build_app: BuildApp, seed_run: SeedRun
) -> None:
    run_id = seed_run("success")

    with TestClient(build_app()) as client:
        response = client.get(f"/runs/{run_id}")

    text = response.text.lower()
    assert "loan approved" not in text
    assert "approved:" not in text
    assert "does not approve loans" in text
