"""Container Integration Tests for Tier 1 ML Service (Stage 7) and the
Phase 7 dashboard image (Stage 4).

Governed by:
    ADR-010: Pure serving container decoupled from training pipelines.
    ADR-022: Lean joblib bundle serving with zero MLflow runtime dependency.
    D7-03: dashboard image carries `--group tier3 --group dashboard` deps;
        the lean Tier 1 image must keep `jinja2` / `src.dashboard.app`
        absent (dependency boundary, ADR-010 / ADR-022).

Falsification & Gate 7 Checks:
    1. Verify MLflow is verifiably absent from the container (attempting import raises
       ModuleNotFoundError).
    2. Verify live HTTP requests against the containerized FastAPI service score correctly.
    3. Verify the dashboard image imports `jinja2` and serves `/health` with
       governance fields; verify both fail inside the lean Tier 1 image.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd
import pytest

from src.schemas.features import CANONICAL_FEATURES

IMAGE_TAG = "acras-tier1:stage7"
CONTAINER_NAME = "acras-tier1-integration-test"
CONTAINER_PORT = 8008

DASHBOARD_IMAGE_TAG = "acras-dashboard:stage7"
DASHBOARD_CONTAINER_NAME = "acras-dashboard-integration-test"
DASHBOARD_CONTAINER_PORT = 8088


@pytest.fixture(scope="module")
def docker_ready() -> str:
    """Ensure docker is available, daemon is running, and test image is built."""
    if not shutil.which("docker"):
        pytest.skip("Docker CLI not available on system.")

    res = subprocess.run(["docker", "info"], capture_output=True, text=True)
    if res.returncode != 0:
        pytest.skip("Docker daemon is not running.")

    res_img = subprocess.run(
        ["docker", "image", "inspect", IMAGE_TAG],
        capture_output=True,
        text=True,
    )
    if res_img.returncode != 0:
        pytest.skip(
            f"Docker image '{IMAGE_TAG}' not found locally. "
            f"Build it with 'docker build -t {IMAGE_TAG} .' first."
        )

    return IMAGE_TAG


def test_container_falsification_zero_mlflow(docker_ready: str) -> None:
    """Falsification: Attempting to import mlflow inside container MUST fail loudly.

    Proves that MLflow is verifiably absent from the runtime container (ADR-022).
    """
    res = subprocess.run(
        ["docker", "run", "--rm", docker_ready, "python", "-c", "import mlflow"],
        capture_output=True,
        text=True,
    )
    assert res.returncode != 0
    assert "ModuleNotFoundError" in res.stderr
    assert "mlflow" in res.stderr


def test_container_falsification_training_deps_absent(docker_ready: str) -> None:
    """Falsification: Training-only deps (DVC, Great Expectations) must be absent."""
    res_dvc = subprocess.run(
        ["docker", "run", "--rm", docker_ready, "python", "-c", "import dvc"],
        capture_output=True,
        text=True,
    )
    assert res_dvc.returncode != 0
    assert "ModuleNotFoundError" in res_dvc.stderr

    res_gx = subprocess.run(
        ["docker", "run", "--rm", docker_ready, "python", "-c", "import great_expectations"],
        capture_output=True,
        text=True,
    )
    assert res_gx.returncode != 0
    assert "ModuleNotFoundError" in res_gx.stderr


def test_live_container_service_scoring(docker_ready: str) -> None:
    """Gate 7: Live requests against containerized service return valid PD and rating."""
    subprocess.run(["docker", "rm", "-f", CONTAINER_NAME], capture_output=True)

    run_proc = subprocess.run(
        [
            "docker",
            "run",
            "-d",
            "--name",
            CONTAINER_NAME,
            "-p",
            f"{CONTAINER_PORT}:8000",
            docker_ready,
        ],
        capture_output=True,
        text=True,
    )
    assert run_proc.returncode == 0, f"Failed to start container: {run_proc.stderr}"

    try:
        base_url = f"http://localhost:{CONTAINER_PORT}"
        ready = False
        degraded = False
        for _ in range(20):
            try:
                with urllib.request.urlopen(f"{base_url}/health", timeout=2) as resp:
                    if resp.status == 200:
                        ready = True
                        break
            except urllib.error.HTTPError as err:
                if err.code == 503:
                    degraded = True
                    break
            except Exception:
                time.sleep(0.5)

        if degraded:
            pytest.skip(
                "Containerized service responded with HTTP 503 "
                "(promoted bundle absent at build time)."
            )

        assert ready, "Containerized service failed to reach healthy status within 10s."

        raw_path = Path("data/raw/data.csv")
        if not raw_path.is_file():
            pytest.skip("data/raw/data.csv not present.")

        df = pd.read_csv(raw_path, nrows=1)
        features = {col: float(df[col].iloc[0]) for col in CANONICAL_FEATURES}

        payload = {
            "company_id": "CONTAINER-INTEG-001",
            "raw_features": features,
        }
        post_req = urllib.request.Request(
            f"{base_url}/predict",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(post_req, timeout=5) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode())
            assert data["company_id"] == "CONTAINER-INTEG-001"
            assert 0.0 <= data["pd"] <= 1.0
            assert isinstance(data["credit_rating"], str)
            assert data["model_family"] == "xgboost"

        bad_features = dict(features)
        del bad_features[CANONICAL_FEATURES[0]]
        bad_req = urllib.request.Request(
            f"{base_url}/predict",
            data=json.dumps({"company_id": "PROBE", "raw_features": bad_features}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(bad_req, timeout=5)
        assert exc_info.value.code == 422

    finally:
        subprocess.run(["docker", "rm", "-f", CONTAINER_NAME], capture_output=True)


@pytest.fixture(scope="module")
def dashboard_docker_ready() -> str:
    """Ensure docker is available and the dashboard test image is built."""
    if not shutil.which("docker"):
        pytest.skip("Docker CLI not available on system.")

    res = subprocess.run(["docker", "info"], capture_output=True, text=True)
    if res.returncode != 0:
        pytest.skip("Docker daemon is not running.")

    res_img = subprocess.run(
        ["docker", "image", "inspect", DASHBOARD_IMAGE_TAG],
        capture_output=True,
        text=True,
    )
    if res_img.returncode != 0:
        pytest.skip(
            f"Docker image '{DASHBOARD_IMAGE_TAG}' not found locally. "
            f"Build it with 'docker build -f Dockerfile.dashboard "
            f"-t {DASHBOARD_IMAGE_TAG} .' first."
        )

    return DASHBOARD_IMAGE_TAG


def test_dashboard_image_imports_jinja2(dashboard_docker_ready: str) -> None:
    """Dashboard boundary (positive): jinja2 and the app entry import cleanly."""
    res = subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            dashboard_docker_ready,
            "python",
            "-c",
            "import jinja2; import src.dashboard.app",
        ],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, res.stderr
    assert "ModuleNotFoundError" not in res.stderr


def test_tier1_boundary_jinja2_and_dashboard_app_absent(docker_ready: str) -> None:
    """Falsification: jinja2 and the dashboard app must fail in the lean image.

    `src/dashboard/__init__.py` is a docstring-only package init and the Tier 1
    image copies all of `src/`; the enforced boundary is dependency-level, so
    the falsification targets `jinja2` itself and the real ASGI entrypoint
    `src.dashboard.app` (which imports Jinja2Templates).
    """
    res_jinja = subprocess.run(
        ["docker", "run", "--rm", docker_ready, "python", "-c", "import jinja2"],
        capture_output=True,
        text=True,
    )
    assert res_jinja.returncode != 0
    assert "ModuleNotFoundError" in res_jinja.stderr
    assert "jinja2" in res_jinja.stderr

    res_app = subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            docker_ready,
            "python",
            "-c",
            "import src.dashboard.app",
        ],
        capture_output=True,
        text=True,
    )
    assert res_app.returncode != 0
    assert "ModuleNotFoundError" in res_app.stderr


def test_dashboard_container_health_and_governance(
    dashboard_docker_ready: str,
) -> None:
    """Gate: dashboard `/health` is 200 when the bundle was baked at build time.

    Mirrors the Tier 1 live test: a 503 (promoted bundle absent at build time,
    e.g. CI) still must carry governance fields, then skips the 200 assert.
    """
    subprocess.run(["docker", "rm", "-f", DASHBOARD_CONTAINER_NAME], capture_output=True)

    run_proc = subprocess.run(
        [
            "docker",
            "run",
            "-d",
            "--name",
            DASHBOARD_CONTAINER_NAME,
            "-p",
            f"{DASHBOARD_CONTAINER_PORT}:8080",
            dashboard_docker_ready,
        ],
        capture_output=True,
        text=True,
    )
    assert run_proc.returncode == 0, f"Failed to start container: {run_proc.stderr}"

    try:
        base_url = f"http://localhost:{DASHBOARD_CONTAINER_PORT}"
        payload: dict[str, object] | None = None
        degraded = False
        for _ in range(20):
            try:
                with urllib.request.urlopen(f"{base_url}/health", timeout=2) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                    break
            except urllib.error.HTTPError as err:
                if err.code == 503:
                    raw = err.read().decode("utf-8")
                    payload = json.loads(raw) if raw else None
                    degraded = True
                    break
                time.sleep(0.5)
            except Exception:
                time.sleep(0.5)

        assert payload is not None, "Dashboard /health never responded."
        governance = payload.get("governance")
        assert isinstance(governance, dict), "Missing governance disclosure in /health."
        assert payload.get("audit_store") is not None
        assert payload.get("scorer") is not None

        if degraded:
            pytest.skip(
                "Dashboard responded with HTTP 503 "
                "(promoted bundle absent at build time)."
            )

        assert payload.get("ready") is True
    finally:
        subprocess.run(
            ["docker", "rm", "-f", DASHBOARD_CONTAINER_NAME], capture_output=True
        )
