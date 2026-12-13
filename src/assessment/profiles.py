"""Checked-in, self-contained SME sample profiles (Phase 6 / P6-01 Stage 4).

Governed by:
    P6-01-FR-15: each sample carries a valid 94-feature Tier 1 vector, the 11
        accounting amounts, the optional Tier 3 fields, and explicit provenance.
    P6-01-FR-16: profiles are synthetic, checked in, and require no DVC data,
        provider credentials, network access, or pre-existing audit database.
    D6-01 (approved): the two input blocks stay structurally separate; no
        94 <-> 11 derivation exists.

The JSON file stores the request fields without `execution_mode`; the caller
chooses the mode when building the validated `AssessmentRequest`, so a profile
cannot mislabel how its Tier 3 calls were executed.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from src.assessment.models import AssessmentRequest, ExecutionMode

#: Default location of the checked-in sample profile bundle.
SAMPLE_PROFILES_PATH: Path = Path(__file__).with_name("sample_profiles.json")

__all__ = [
    "SAMPLE_PROFILES_PATH",
    "SampleProfile",
    "build_request",
    "load_sample_profiles",
]


class SampleProfile(BaseModel):
    """One self-contained sample profile entry from `sample_profiles.json`."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    preset_id: str = Field(min_length=1)
    description: str = Field(min_length=1)
    profile: dict[str, Any]


def load_sample_profiles(
    path: Path | str = SAMPLE_PROFILES_PATH,
) -> dict[str, SampleProfile]:
    """Load and validate every sample profile, keyed by `preset_id`.

    Each profile is validated as an `AssessmentRequest` so a malformed entry
    fails at load time rather than during an assessment.

    Raises:
        ValueError: If the payload shape is invalid or a `preset_id` repeats.
        ValidationError: If any profile violates the dual-block contract.
    """
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    entries = payload.get("profiles") if isinstance(payload, dict) else None
    if not isinstance(entries, list) or not entries:
        raise ValueError(
            "`sample_profiles.json` must contain a non-empty `profiles` list."
        )

    profiles: dict[str, SampleProfile] = {}
    for item in entries:
        entry = SampleProfile.model_validate(item)
        if entry.preset_id in profiles:
            raise ValueError(f"duplicate sample `preset_id` {entry.preset_id!r}.")
        build_request(entry, ExecutionMode.OFFLINE_REPLAY)
        profiles[entry.preset_id] = entry
    return profiles


def build_request(
    profile: SampleProfile, execution_mode: ExecutionMode
) -> AssessmentRequest:
    """Build a validated `AssessmentRequest` in the requested execution mode."""
    return AssessmentRequest.model_validate(
        {**profile.profile, "execution_mode": execution_mode}
    )
