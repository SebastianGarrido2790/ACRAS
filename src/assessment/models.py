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

import math
from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.schemas.evidence_bundle import ACCOUNTING_PROFILE_KEYS, DEFINED_DERIVATIONS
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


__all__ = [
    "ALLOWED_PROVENANCE_KEYS",
    "DERIVED_PROVENANCE_KEYS",
    "INTERPRETATION_PROVENANCE_KEYS",
    "AssessmentRequest",
    "ExecutionMode",
    "ProvenanceTag",
]
