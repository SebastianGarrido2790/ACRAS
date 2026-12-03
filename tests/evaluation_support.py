"""Strict, test-only loaders for the separated Phase 5 evaluation evidence."""

from __future__ import annotations

import json
import math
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
        fixture_path = (root / record.bundle_fixture).resolve()
        if not fixture_path.is_relative_to(root):
            raise ValueError(
                f"Bundle fixture escapes the fixture directory: {record.bundle_fixture}"
            )
        if not fixture_path.is_file():
            raise FileNotFoundError(f"Tier 3 bundle fixture not found: {fixture_path}")

        bundle_data = json.loads(fixture_path.read_text(encoding="utf-8"))
        bundle_data.pop("_fixture", None)
        bundle_data.pop("_version", None)
        bundle = EvidenceBundle.model_validate(bundle_data)
        if bundle.schema_version != "v2":
            raise ValueError(
                f"Tier 3 fixture {record.bundle_fixture!r} must use EvidenceBundle v2."
            )
        if bundle.persona_verdicts is None:
            raise ValueError(
                f"Tier 3 fixture {record.bundle_fixture!r} must contain recorded verdicts."
            )

        loaded_cases.append(LoadedTier3GoldenCase(record=record, bundle=bundle))

    return LoadedTier3GoldenSet(
        set_version=manifest.set_version,
        cases=tuple(loaded_cases),
    )
