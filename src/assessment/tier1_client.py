"""Tier 1 scorer boundary for the assessment pipeline (Phase 6 / P6-01 Stage 1).

Governed by:
    D6-01a (approved 2026-12-10): Tier 1 scoring defaults to the existing
        in-process `Tier1ModelService` behind a narrow scorer boundary and
        supports an optional HTTP adapter for the standalone service.
    P6-01-FR-05..07: both paths are verified against the same Tier 1 contract;
        `src/tier1_ml/` and its container remain unchanged.
    INV-1 (ADR-001): Tier 1 output is deterministic; no LLM output enters it.

The HTTP adapter targets `POST /predict` on `ACRAS_TIER1_URL` and validates the
response with the same `InferenceResponse` schema the service enforces.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Protocol, TypedDict, runtime_checkable

import httpx

from src.tier1_ml.schemas import InferenceRequest, InferenceResponse
from src.tier1_ml.service import DEFAULT_BUNDLE_PATH, Tier1ModelService


class Tier1Meta(TypedDict):
    """Non-secret serving metadata returned alongside the Tier 1 score.

    `VersionManifest` pins these values. `brier_score`/`roc_auc` are the
    promoted bundle's held-out metrics, read from the in-process service or the
    Tier 1 `/health` endpoint; they are never inferred from the prediction.
    """

    model_family: str
    calibration_method: str
    model_version: str
    brier_score: float
    roc_auc: float


class _HttpPostClient(Protocol):
    """Minimal synchronous HTTP surface (httpx.Client or a TestClient)."""

    def post(self, url: str, *, json: object) -> Any:
        """POST a JSON body and return the response."""
        ...

    def get(self, url: str) -> Any:
        """GET a URL and return the response."""
        ...


__all__ = [
    "HttpTier1Scorer",
    "InProcessTier1Scorer",
    "Tier1Meta",
    "Tier1Scorer",
    "Tier1ScoringError",
]


class Tier1ScoringError(RuntimeError):
    """Raised when the HTTP Tier 1 adapter cannot produce a valid response."""


@runtime_checkable
class Tier1Scorer(Protocol):
    """Narrow boundary: score one validated feature mapping."""

    def score(
        self, company_id: str, raw_features: Mapping[str, float | int]
    ) -> tuple[float, str, Tier1Meta]:
        """Return `(pd, credit_rating, serving_metadata)` for one company."""
        ...


class InProcessTier1Scorer:
    """Default scorer wrapping the existing in-process `Tier1ModelService`."""

    def __init__(
        self,
        service: Tier1ModelService | None = None,
        *,
        bundle_path: str | Path = DEFAULT_BUNDLE_PATH,
    ) -> None:
        """Use an injected service, or load the promoted bundle at `bundle_path`."""
        self._service = service if service is not None else Tier1ModelService(bundle_path)

    def score(
        self, company_id: str, raw_features: Mapping[str, float | int]
    ) -> tuple[float, str, Tier1Meta]:
        """Score via the in-process service using the shared request contract."""
        request = InferenceRequest(company_id=company_id, raw_features=dict(raw_features))
        response = self._service.predict(request)
        return response.pd, response.credit_rating, _meta(
            response,
            brier_score=self._service.brier_score,
            roc_auc=self._service.roc_auc,
        )


class HttpTier1Scorer:
    """Optional adapter calling the standalone Tier 1 service over HTTP."""

    def __init__(
        self,
        base_url: str | None = None,
        *,
        client: _HttpPostClient | None = None,
        timeout_s: float = 5.0,
    ) -> None:
        """Configure the adapter from `base_url` or `ACRAS_TIER1_URL`.

        Args:
            base_url: Service origin (for example `http://localhost:8000`).
            client: Optional pre-built synchronous httpx client (tests inject a
                FastAPI `TestClient` so both paths share one contract).
            timeout_s: Timeout applied only when this adapter creates its client.

        Raises:
            ValueError: If neither `base_url` nor `ACRAS_TIER1_URL` is set.
        """
        resolved = base_url or os.environ.get("ACRAS_TIER1_URL", "").strip()
        if not resolved:
            raise ValueError(
                "HttpTier1Scorer requires `base_url` or the ACRAS_TIER1_URL environment variable."
            )
        self._base_url = resolved.rstrip("/")
        self._client = (
            client
            if client is not None
            else httpx.Client(base_url=self._base_url, timeout=timeout_s)
        )
        self._metrics: tuple[float, float] | None = None

    def score(
        self, company_id: str, raw_features: Mapping[str, float | int]
    ) -> tuple[float, str, Tier1Meta]:
        """POST `/predict` and validate the response against the Tier 1 schema."""
        request = InferenceRequest(company_id=company_id, raw_features=dict(raw_features))
        try:
            response = self._client.post("/predict", json=request.model_dump())
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise Tier1ScoringError(
                f"Tier 1 HTTP scoring failed at {self._base_url}/predict: {exc}"
            ) from exc
        try:
            payload = InferenceResponse.model_validate(response.json())
        except ValueError as exc:
            raise Tier1ScoringError(
                "Tier 1 HTTP response did not satisfy the inference contract."
            ) from exc
        if payload.company_id != company_id:
            raise Tier1ScoringError(
                "Tier 1 HTTP response company_id "
                f"{payload.company_id!r} does not match request {company_id!r}."
            )
        brier_score, roc_auc = self._bundle_metrics()
        return (
            payload.pd,
            payload.credit_rating,
            _meta(payload, brier_score=brier_score, roc_auc=roc_auc),
        )

    def _bundle_metrics(self) -> tuple[float, float]:
        """Read the promoted bundle's held-out metrics from `/health` once."""
        if self._metrics is not None:
            return self._metrics
        try:
            response = self._client.get("/health")
            response.raise_for_status()
            payload = response.json()
            self._metrics = (float(payload["brier_score"]), float(payload["roc_auc"]))
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
            raise Tier1ScoringError(
                f"Tier 1 health metadata unavailable at {self._base_url}/health: {exc}"
            ) from exc
        return self._metrics


def _meta(
    response: InferenceResponse, *, brier_score: float, roc_auc: float
) -> Tier1Meta:
    """Extract the non-secret serving metadata used by the version manifest."""
    return {
        "model_family": response.model_family,
        "calibration_method": response.calibration_method,
        "model_version": response.model_version,
        "brier_score": brier_score,
        "roc_auc": roc_auc,
    }
