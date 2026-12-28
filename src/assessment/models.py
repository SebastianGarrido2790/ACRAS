"""Dual-block assessment input contract (Phase 6 / P6-01 Stage 1).

Governed by:
    D6-01 (approved 2026-12-10): one structured assessment request carries the
        `94` canonical Tier 1 features and the `11` accounting keys as explicit,
        structurally separate blocks. No `94 <-> 11` derivation or fallback.
    P6-01-FR-01..04: exact key sets, finite values, explicit provenance, and
        rejection of partial/single-block input before any scoring.
    INV-1 (ADR-001): raw inputs feed deterministic code only.
    INV-2 (ADR-002): the assembled `EvidenceBundle` remains the sole inter-tier
        channel; this module imports the v2 provenance contract constants.

Stage 1 defines only the request contract. The audit envelope types
(`AuditRecord`, `VersionManifest`) arrive in Stage 2.
"""

from __future__ import annotations

import hashlib
import math
from datetime import datetime, timedelta
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Any, Final, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from src.agents.orchestration.trace import Tier3Trace
from src.config.loader import SimulationConfig
from src.schemas.evidence_bundle import (
    ACCOUNTING_PROFILE_KEYS,
    DEFINED_DERIVATIONS,
    EvidenceBundle,
)
from src.schemas.features import CANONICAL_FEATURES, DROPPED_DUPLICATE_FEATURE

#: Tier 3 fields whose provenance the caller must state explicitly. The v2
#: bundle contract requires a tag for each of these whether the value is present
#: or `None` (None is preserved, never coerced).
INTERPRETATION_PROVENANCE_KEYS: frozenset[str] = frozenset(
    {
        "covenant_flags",
        "revenue_growth_rate",
        "pipeline_value_estimate",
        "concentration_flag",
    }
)

#: Values computed by Tier 2. Callers may omit their tags; when supplied they
#: must be `derived`, because the assessment never accepts them as input.
DERIVED_PROVENANCE_KEYS: frozenset[str] = frozenset(DEFINED_DERIVATIONS)

#: Complete set of provenance tags accepted on an assessment request.
ALLOWED_PROVENANCE_KEYS: frozenset[str] = (
    INTERPRETATION_PROVENANCE_KEYS | DERIVED_PROVENANCE_KEYS
)

ProvenanceTag = Literal["observed", "derived", "synthetic"]

#: A-04 disclosed conservative 5-fold CV Brier for the frozen Tier 1 artifact.
CONSERVATIVE_CV_BRIER: Final[float] = 0.022884

#: Required caveat: the lower held-out test Brier is selection-optimistic.
CV_BRIER_CAVEAT: Final[str] = (
    "Conservative out-of-fold 5-fold CV Brier; the test-set Brier 0.020766 is "
    "selection-optimistic and not an independent final estimate (A-04)."
)

#: Prompt modules hashed by the Phase 5 candidate identity recipe. Order is fixed.
PROMPT_MODULES: Final[tuple[str, ...]] = ("digest", "cro", "growth", "capital")


class ExecutionMode(StrEnum):
    """How the assessment's Tier 3 calls are executed (D6-05 / P6-02 UI scope)."""

    LIVE_GATEWAY = "live_gateway"
    OFFLINE_REPLAY = "offline_replay"


def _validate_exact_keys(name: str, mapping: dict[str, Any], expected: frozenset[str]) -> None:
    """Reject missing or unknown keys for a fixed-contract input block."""
    provided = set(mapping.keys())
    if name == "raw_features" and DROPPED_DUPLICATE_FEATURE in provided:
        raise ValueError(
            f"`raw_features` must not contain the dropped duplicate "
            f"{DROPPED_DUPLICATE_FEATURE!r} (ADR-024)."
        )
    missing = expected - provided
    extra = provided - expected
    if missing or extra:
        detail = []
        if missing:
            detail.append(f"missing={sorted(missing)[:5]}")
        if extra:
            detail.append(f"extra={sorted(extra)[:5]}")
        raise ValueError(
            f"`{name}` must contain exactly the {len(expected)} contract keys; "
            + "; ".join(detail)
        )


def _validate_finite_mapping(name: str, mapping: dict[str, Any]) -> None:
    """Reject non-numeric, boolean, NaN, and infinite values without coercion."""
    for key, value in mapping.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"`{name}[{key!r}]` must be a finite number, got {value!r}.")
        if not math.isfinite(float(value)):
            raise ValueError(f"`{name}[{key!r}]` must be finite, got {value!r}.")


def _validate_optional_finite(name: str, value: Any) -> None:
    """Validate an optional numeric Tier 3 field when it is supplied."""
    if value is None:
        return
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"`{name}` must be a finite number or None, got {value!r}.")
    if not math.isfinite(float(value)):
        raise ValueError(f"`{name}` must be finite or None, got {value!r}.")


class AssessmentRequest(BaseModel):
    """Validated dual-block company profile submitted for assessment.

    The two blocks stay structurally separate: `raw_features` must be exactly
    the `94` canonical Tier 1 features, and `accounting_profile` must be exactly
    the `11` accounting keys. Neither block is derived from the other.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    company_id: Annotated[str, Field(min_length=1, description="Unique company identifier")]
    raw_features: Annotated[
        dict[str, float | int],
        Field(description="Exactly the 94 canonical Tier 1 feature keys"),
    ]
    accounting_profile: Annotated[
        dict[str, float],
        Field(description="Exactly the 11 required accounting amounts"),
    ]
    covenant_flags: Annotated[
        list[str] | None,
        Field(description="Covenant breach/observation flags; None when unavailable."),
    ] = None
    revenue_growth_rate: Annotated[
        float | None,
        Field(description="Revenue growth rate as a fraction; None when unavailable."),
    ] = None
    pipeline_value_estimate: Annotated[
        float | None,
        Field(description="Deal pipeline value estimate; None when unavailable."),
    ] = None
    concentration_flag: Annotated[
        bool | None,
        Field(description="Customer/revenue concentration flag; None when unavailable."),
    ] = None
    provenance: Annotated[
        dict[str, ProvenanceTag],
        Field(description="Explicit provenance for Tier 3 fields and computed Tier 2 outputs"),
    ]
    synthetic_assumptions: Annotated[
        dict[str, str] | None,
        Field(description="Required assumption text for every field tagged `synthetic`."),
    ] = None
    execution_mode: Annotated[
        ExecutionMode,
        Field(description="Recorded execution mode; dashboard behavior is owned by P6-02."),
    ]
    threshold_profile: Annotated[
        str | None,
        Field(
            description=(
                "Named divergence-threshold profile id (ADR-037); "
                "None = registered default."
            )
        ),
    ] = None
    model_preset: Annotated[
        str | None,
        Field(description="Certified model preset id (ADR-037); None = registered default."),
    ] = None

    @model_validator(mode="before")
    @classmethod
    def validate_input_blocks(cls, data: Any) -> Any:
        """Validate both blocks and optional numbers before Pydantic coercion."""
        if not isinstance(data, dict):
            return data
        raw = data.get("raw_features")
        if isinstance(raw, dict):
            _validate_exact_keys("raw_features", raw, frozenset(CANONICAL_FEATURES))
            _validate_finite_mapping("raw_features", raw)
        accounting = data.get("accounting_profile")
        if isinstance(accounting, dict):
            _validate_exact_keys("accounting_profile", accounting, ACCOUNTING_PROFILE_KEYS)
            _validate_finite_mapping("accounting_profile", accounting)
        _validate_optional_finite("revenue_growth_rate", data.get("revenue_growth_rate"))
        _validate_optional_finite(
            "pipeline_value_estimate", data.get("pipeline_value_estimate")
        )
        return data

    @model_validator(mode="after")
    def validate_provenance(self) -> AssessmentRequest:
        """Enforce the v2 provenance contract on the supplied request tags.

        - Unknown tags are rejected; the four Tier 3 fields must always be tagged.
        - `financial_ratios` and `p90_pd` are computed by Tier 2, so a supplied
          tag must be `derived`.
        - `derived` is legal only for the contract's defined derivations.
        - Every `synthetic` tag needs non-empty assumption text.
        """
        tags = set(self.provenance.keys())
        unknown = tags - ALLOWED_PROVENANCE_KEYS
        if unknown:
            raise ValueError(
                f"`provenance` contains unknown tags {sorted(unknown)}; "
                f"allowed keys are {sorted(ALLOWED_PROVENANCE_KEYS)}."
            )
        missing = INTERPRETATION_PROVENANCE_KEYS - tags
        if missing:
            raise ValueError(f"`provenance` missing tags: {sorted(missing)}.")
        for key in DERIVED_PROVENANCE_KEYS & tags:
            if self.provenance[key] != "derived":
                raise ValueError(
                    f"`provenance[{key!r}]` is computed by Tier 2 and must be tagged "
                    f"'derived', got {self.provenance[key]!r}."
                )
        for key, tag in self.provenance.items():
            if tag == "derived" and key not in DEFINED_DERIVATIONS:
                raise ValueError(
                    f"`provenance[{key!r}]` is tagged 'derived', but the contract "
                    f"defines only {sorted(DEFINED_DERIVATIONS)} as derivations."
                )
            if tag == "synthetic":
                assumptions = self.synthetic_assumptions or {}
                if not assumptions.get(key, "").strip():
                    raise ValueError(
                        f"`provenance[{key!r}]` is tagged 'synthetic' but has no "
                        "`synthetic_assumptions` entry."
                    )
        return self

    def resolved_provenance(self) -> dict[str, ProvenanceTag]:
        """Return complete v2 provenance, defaulting computed outputs to `derived`."""
        tags: dict[str, ProvenanceTag] = dict(self.provenance)
        for key in DERIVED_PROVENANCE_KEYS:
            tags.setdefault(key, "derived")
        return tags


def compute_prompt_digest() -> str:
    """Return the SHA-256 digest of the Tier 3 prompt modules.

    Uses the same file-order recipe as the Phase 5 candidate runner so an
    `AuditRecord` pins the prompt set that was actually evaluated.
    """
    prompt_dir = Path(__file__).resolve().parents[1] / "agents" / "prompts"
    hasher = hashlib.sha256()
    for name in PROMPT_MODULES:
        hasher.update((prompt_dir / f"{name}.py").read_bytes())
        hasher.update(b"\0")
    return hasher.hexdigest()


class Tier1VersionInfo(BaseModel):
    """Pinned Tier 1 serving metadata, including the A-04 disclosure."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    model_family: Annotated[str, Field(min_length=1)]
    calibration_method: Annotated[str, Field(min_length=1)]
    model_version: Annotated[str, Field(min_length=1)]
    brier_score: Annotated[float, Field(ge=0.0, le=1.0)]
    roc_auc: Annotated[float, Field(ge=0.0, le=1.0)]
    cv_brier_score: float = CONSERVATIVE_CV_BRIER
    cv_brier_caveat: str = CV_BRIER_CAVEAT

    @field_validator("cv_brier_score")
    @classmethod
    def pin_conservative_cv_brier(cls, value: float) -> float:
        """Refuse any CV Brier other than the disclosed conservative estimate."""
        if value != CONSERVATIVE_CV_BRIER:
            raise ValueError(
                f"`cv_brier_score` must be the disclosed A-04 value "
                f"{CONSERVATIVE_CV_BRIER}, got {value!r}."
            )
        return value

    @field_validator("cv_brier_caveat")
    @classmethod
    def require_optimism_caveat(cls, value: str) -> str:
        """Keep the selection-optimistic caveat attached to the CV Brier."""
        if "selection-optimistic" not in value.lower():
            raise ValueError(
                "`cv_brier_caveat` must state that the test Brier is "
                "selection-optimistic."
            )
        return value


class Tier3VersionInfo(BaseModel):
    """Pinned Tier 3 prompt identity, thresholds, and provider/model routing."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    prompt_version: Annotated[str, Field(min_length=1)]
    prompt_sha256: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    calibration: Annotated[str, Field(min_length=1)]
    divergence_threshold: Annotated[float, Field(ge=0.0, le=1.0)]
    tier1_confidence_threshold: Annotated[float, Field(ge=0.0, le=1.0)]
    tier1_confidence_proxy: Annotated[str, Field(min_length=1)]
    primary_provider: Annotated[str, Field(min_length=1)]
    primary_model: Annotated[str, Field(min_length=1)]
    fallback_provider: Annotated[str, Field(min_length=1)]
    fallback_model: Annotated[str, Field(min_length=1)]
    # Phase 8 B2 (ADR-037): effective governed profile identity. Defaulted so
    # pre-Phase-8 records parse/reconstruct identically (standard/promoted).
    threshold_profile: Annotated[str, Field(min_length=1)] = "standard"
    model_preset: Annotated[str, Field(min_length=1)] = "promoted_xgboost_isotonic"


class VersionManifest(BaseModel):
    """Typed version pins carried by every audit record (P6-01-FR-19)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    tier1: Tier1VersionInfo
    simulation: SimulationConfig
    tier3: Tier3VersionInfo


class AuditRecord(BaseModel):
    """Immutable, versioned audit envelope for one Tier 3 assessment outcome.

    The unmodified trace plus the validated v2 bundle are sufficient to rebuild
    the report deterministically. `report_sha256` is the lowercase SHA-256 of
    `Tier3Report.markdown` and is `None` exactly when the outcome is incomplete.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    audit_schema_version: Literal["1.0"] = "1.0"
    run_id: Annotated[str, Field(min_length=1)]
    created_at: Annotated[
        AwareDatetime,
        Field(description="Run creation timestamp; must be UTC."),
    ]
    execution_mode: ExecutionMode
    bundle: EvidenceBundle
    trace: Tier3Trace
    versions: VersionManifest
    report_sha256: (
        Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")] | None
    ) = None

    @field_validator("created_at")
    @classmethod
    def require_utc(cls, value: datetime) -> datetime:
        """Accept only timezone-aware timestamps at UTC offset zero."""
        if value.utcoffset() != timedelta(0):
            raise ValueError(f"`created_at` must be UTC, got {value.isoformat()}.")
        return value

    @model_validator(mode="after")
    def require_v2_bundle(self) -> AuditRecord:
        """The envelope only carries the validated v2 evidence contract."""
        if self.bundle.schema_version != "v2":
            raise ValueError(
                "`AuditRecord.bundle` must have `schema_version='v2'`, "
                f"got {self.bundle.schema_version!r}."
            )
        return self

    @model_validator(mode="after")
    def report_digest_matches_status(self) -> AuditRecord:
        """`report_sha256` is present for reports and absent for incomplete runs."""
        if self.trace.status == "incomplete":
            if self.report_sha256 is not None:
                raise ValueError("An incomplete audit record must not carry `report_sha256`.")
        elif self.report_sha256 is None:
            raise ValueError(
                f"A {self.trace.status} audit record requires `report_sha256`."
            )
        return self


__all__ = [
    "ALLOWED_PROVENANCE_KEYS",
    "CONSERVATIVE_CV_BRIER",
    "CV_BRIER_CAVEAT",
    "DERIVED_PROVENANCE_KEYS",
    "INTERPRETATION_PROVENANCE_KEYS",
    "PROMPT_MODULES",
    "AssessmentRequest",
    "AuditRecord",
    "ExecutionMode",
    "ProvenanceTag",
    "Tier1VersionInfo",
    "Tier3VersionInfo",
    "VersionManifest",
    "compute_prompt_digest",
]
