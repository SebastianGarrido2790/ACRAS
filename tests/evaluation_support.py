"""Strict, test-only loaders for the separated Phase 5 evaluation evidence."""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator

from src.agents.orchestration.escalation import EscalationReason
from src.schemas.evidence_bundle import EvidenceBundle

Tier1Scenario = Literal["pass", "calibration_failure", "discrimination_failure"]
GateExpectation = Literal["pass", "block"]
Tier3CaseClass = Literal[
    "converge",
    "diverge",
    "boundary",
    "confidence_only",
    "evidence_gap",
    "incomplete_evidence",
]
ExpectedDivergence = Literal["expected_diverge", "expected_converge"]


class Tier1GateControl(BaseModel):
    """Synthetic input vector used only to verify Tier 1 gate behavior."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    case_id: str = Field(min_length=1)
    scenario: Tier1Scenario
    y_true: tuple[StrictInt, ...]
    y_prob: tuple[float, ...]
    expected_gate: GateExpectation

    @model_validator(mode="after")
    def validate_vectors(self) -> Tier1GateControl:
        """Reject incomplete or malformed gate-control vectors."""
        if not self.y_true or len(self.y_true) != len(self.y_prob):
            raise ValueError("y_true and y_prob must be non-empty and have equal lengths.")
        if any(label not in (0, 1) for label in self.y_true):
            raise ValueError("y_true labels must be binary (0 or 1).")
        if any(not math.isfinite(prob) or not 0.0 <= prob <= 1.0 for prob in self.y_prob):
            raise ValueError("y_prob values must be finite and lie in [0.0, 1.0].")
        if len(set(self.y_true)) != 2:
            raise ValueError("y_true must contain both binary classes.")
        expected = "pass" if self.scenario == "pass" else "block"
        if self.expected_gate != expected:
            raise ValueError(f"scenario {self.scenario!r} requires expected_gate={expected!r}.")
        return self


class Tier1GateControlSet(BaseModel):
    """Versioned collection of synthetic Tier 1 gate-sensitivity controls."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    set_version: str = Field(min_length=1)
    source_type: Literal["synthetic_gate_control"]
    cases: tuple[Tier1GateControl, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def require_unique_case_ids(self) -> Tier1GateControlSet:
        """Prevent duplicate control IDs from silently overwriting evidence."""
        ids = [case.case_id for case in self.cases]
        if len(ids) != len(set(ids)):
            raise ValueError("Tier 1 gate-control case_id values must be unique.")
        return self


class Tier3GoldenCaseRecord(BaseModel):
    """Authored expectations and provenance for one Tier 3 golden case."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    case_id: str = Field(min_length=1)
    bundle_fixture: str = Field(min_length=1)
    case_class: Tier3CaseClass
    expected_divergence: ExpectedDivergence
    expected_review_reasons: tuple[EscalationReason, ...] = ()
    label_rationale: str = Field(min_length=1)
    source_type: Literal["synthetic"]

    @field_validator("bundle_fixture")
    @classmethod
    def require_fixture_basename(cls, value: str) -> str:
        """Disallow absolute paths and traversal outside the fixture directory."""
        path = Path(value)
        if (
            path.name != value
            or "/" in value
            or "\\" in value
            or path.suffix != ".json"
        ):
            raise ValueError("bundle_fixture must be a JSON filename, not a path.")
        return value


class Tier3GoldenManifest(BaseModel):
    """Versioned sidecar manifest; labels remain outside EvidenceBundle v2."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["tier3-golden-v1"]
    set_version: str = Field(min_length=1)
    cases: tuple[Tier3GoldenCaseRecord, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def require_unique_case_references(self) -> Tier3GoldenManifest:
        """Reject duplicate case IDs and duplicate bundle references."""
        case_ids = [case.case_id for case in self.cases]
        if len(case_ids) != len(set(case_ids)):
            raise ValueError("Tier 3 case_id values must be unique.")
        fixtures = [case.bundle_fixture for case in self.cases]
        if len(fixtures) != len(set(fixtures)):
            raise ValueError("Tier 3 bundle_fixture references must be unique.")
        return self


@dataclass(frozen=True)
class LoadedTier3GoldenCase:
    """A validated manifest record paired with its EvidenceBundle v2 payload."""

    record: Tier3GoldenCaseRecord
    bundle: EvidenceBundle


@dataclass(frozen=True)
class LoadedTier3GoldenSet:
    """A validated, ordered Tier 3 case set with its version metadata."""

    set_version: str
    cases: tuple[LoadedTier3GoldenCase, ...]


def load_tier1_gate_controls(path: str | Path) -> Tier1GateControlSet:
    """Load and validate a versioned, synthetic Tier 1 control asset."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return Tier1GateControlSet.model_validate(data)


def load_tier3_golden_set(
    manifest_path: str | Path,
    *,
    fixture_dir: str | Path | None = None,
) -> LoadedTier3GoldenSet:
    """Load a manifest and validate each referenced EvidenceBundle v2 fixture."""
    manifest_file = Path(manifest_path)
    data = json.loads(manifest_file.read_text(encoding="utf-8"))
    manifest = Tier3GoldenManifest.model_validate(data)

    root = Path(fixture_dir) if fixture_dir is not None else manifest_file.parent
    root = root.resolve()
    loaded_cases: list[LoadedTier3GoldenCase] = []

    for record in manifest.cases:
        bundle = _load_v2_bundle(root, record.bundle_fixture)
        if bundle.persona_verdicts is None:
            raise ValueError(
                f"Tier 3 fixture {record.bundle_fixture!r} must contain recorded verdicts."
            )

        loaded_cases.append(LoadedTier3GoldenCase(record=record, bundle=bundle))

    return LoadedTier3GoldenSet(
        set_version=manifest.set_version,
        cases=tuple(loaded_cases),
    )


def _load_v2_bundle(root: Path, fixture_name: str) -> EvidenceBundle:
    """Resolve one EvidenceBundle v2 fixture strictly inside ``root``."""
    fixture_path = (root / fixture_name).resolve()
    if not fixture_path.is_relative_to(root):
        raise ValueError(f"Bundle fixture escapes the fixture directory: {fixture_name}")
    if not fixture_path.is_file():
        raise FileNotFoundError(f"Bundle fixture not found: {fixture_path}")
    bundle_data = json.loads(fixture_path.read_text(encoding="utf-8"))
    bundle_data.pop("_fixture", None)
    bundle_data.pop("_version", None)
    bundle = EvidenceBundle.model_validate(bundle_data)
    if bundle.schema_version != "v2":
        raise ValueError(f"Fixture {fixture_name!r} must use EvidenceBundle v2.")
    return bundle


# ---------------------------------------------------------------------------
# Grounding qualification (P5-04 / Stage 5)
# ---------------------------------------------------------------------------

GroundingClaimClass = Literal["numeric", "categorical", "qualitative"]
GroundingSupportLabel = Literal["supported", "unsupported"]
GroundingOperator = Literal["equals", "not_equals", "gte", "lte"]

#: The approved P5-04 qualification set: ten cases, balanced 5/5.
GROUNDING_APPROVED_CASE_COUNT = 10
GROUNDING_REQUIRED_SUPPORTED = 5
GROUNDING_REQUIRED_UNSUPPORTED = 5

_FIELD_PATH = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$")


def _require_bundle_basename(value: str) -> str:
    """Disallow absolute paths and traversal outside the fixture directory."""
    path = Path(value)
    if path.name != value or "/" in value or "\\" in value or path.suffix != ".json":
        raise ValueError("bundle_fixture must be a JSON filename, not a path.")
    return value


def _require_field_path(value: str) -> str:
    """Require a dotted, identifier-only path into an EvidenceBundle."""
    if not _FIELD_PATH.fullmatch(value):
        raise ValueError(f"evidence field path is malformed: {value!r}")
    return value


class GroundingDeterministicCheck(BaseModel):
    """A typed-field assertion the deterministic baseline can verify exactly."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    field: str = Field(min_length=1)
    operator: GroundingOperator
    value: bool | int | float | str | list[str]

    @model_validator(mode="after")
    def validate_check(self) -> GroundingDeterministicCheck:
        """Reject malformed paths and non-numeric ordered comparisons."""
        _require_field_path(self.field)
        if self.operator in ("gte", "lte"):
            if isinstance(self.value, bool) or not isinstance(self.value, (int, float)):
                raise ValueError("gte/lte require a numeric comparison value.")
        return self


class GroundingClaimCase(BaseModel):
    """One synthetic claim with its label, source bundle, and check definition."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    case_id: str = Field(min_length=1)
    claim_text: str = Field(min_length=10)
    claim_class: GroundingClaimClass
    support_label: GroundingSupportLabel
    label_rationale: str = Field(min_length=1)
    bundle_fixture: str = Field(min_length=1)
    evidence_fields: tuple[str, ...] = Field(min_length=1)
    deterministic_check: GroundingDeterministicCheck | None = None

    @model_validator(mode="after")
    def validate_case(self) -> GroundingClaimCase:
        """Keep the deterministic baseline honest and the labels traceable."""
        _require_bundle_basename(self.bundle_fixture)
        for field in self.evidence_fields:
            _require_field_path(field)
        if len(set(self.evidence_fields)) != len(self.evidence_fields):
            raise ValueError("evidence_fields must be unique.")
        has_check = self.deterministic_check is not None
        if self.claim_class == "qualitative" and has_check:
            raise ValueError("qualitative claims must not declare a deterministic check.")
        if self.claim_class in ("numeric", "categorical") and not has_check:
            raise ValueError("numeric/categorical claims require a deterministic check.")
        if has_check and self.deterministic_check is not None:
            if self.deterministic_check.field not in self.evidence_fields:
                raise ValueError(
                    "the deterministic check field must appear in evidence_fields."
                )
        return self


class GroundingQualificationManifest(BaseModel):
    """Versioned, synthetic-only claim set for the P5-04 qualification."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["grounding-qualification-v1"]
    set_version: str = Field(min_length=1)
    source_type: Literal["synthetic"]
    cases: tuple[GroundingClaimCase, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_manifest(self) -> GroundingQualificationManifest:
        """Enforce the approved case count, balance, and unique IDs."""
        ids = [case.case_id for case in self.cases]
        if len(ids) != len(set(ids)):
            raise ValueError("grounding case_id values must be unique.")
        if len(self.cases) != GROUNDING_APPROVED_CASE_COUNT:
            raise ValueError(
                f"the approved grounding set requires exactly "
                f"{GROUNDING_APPROVED_CASE_COUNT} cases."
            )
        supported = sum(case.support_label == "supported" for case in self.cases)
        if supported != GROUNDING_REQUIRED_SUPPORTED:
            raise ValueError(
                f"the approved grounding set requires "
                f"{GROUNDING_REQUIRED_SUPPORTED} supported cases."
            )
        return self


@dataclass(frozen=True)
class LoadedGroundingCase:
    """A validated grounding claim paired with its EvidenceBundle v2 payload."""

    record: GroundingClaimCase
    bundle: EvidenceBundle


@dataclass(frozen=True)
class LoadedGroundingSet:
    """A validated, ordered grounding set with its version metadata."""

    set_version: str
    cases: tuple[LoadedGroundingCase, ...]


def resolve_bundle_field(bundle: EvidenceBundle, path: str) -> object:
    """Resolve a dotted field path against a bundle, raising ``KeyError`` if absent."""
    current: object = bundle
    for part in path.split("."):
        if isinstance(current, BaseModel):
            if not hasattr(current, part):
                raise KeyError(path)
            current = getattr(current, part)
        elif isinstance(current, dict):
            if part not in current:
                raise KeyError(path)
            current = current[part]
        else:
            raise KeyError(path)
    return current


def load_grounding_set(
    manifest_path: str | Path,
    *,
    fixture_dir: str | Path | None = None,
) -> LoadedGroundingSet:
    """Load a grounding manifest and validate every referenced bundle field."""
    manifest_file = Path(manifest_path)
    data = json.loads(manifest_file.read_text(encoding="utf-8"))
    manifest = GroundingQualificationManifest.model_validate(data)

    root = Path(fixture_dir) if fixture_dir is not None else manifest_file.parent
    root = root.resolve()
    loaded: list[LoadedGroundingCase] = []
    for record in manifest.cases:
        bundle = _load_v2_bundle(root, record.bundle_fixture)
        for field in record.evidence_fields:
            try:
                resolve_bundle_field(bundle, field)
            except KeyError as exc:
                raise ValueError(
                    f"grounding case {record.case_id!r} references missing field {field!r}."
                ) from exc
        loaded.append(LoadedGroundingCase(record=record, bundle=bundle))

    return LoadedGroundingSet(set_version=manifest.set_version, cases=tuple(loaded))
