"""Scripted offline-replay completers for the Phase 6 dashboard (P6-02 / P6B-T04).

Governed by:
    P6-02-FR-13: `offline_replay` executes real Tier 1 + Tier 2 and replays
        scripted persona verdicts through the real convergence, report, and
        persistence path; it never fabricates an outcome outside that path.
    P6-02-FR-14: replay carries an explicit offline badge so it is never
        mistaken for live model inference.
    Q-2 (owner-approved 2026-12-11): only verdicts bundled with the checked-in
        sample presets are replayable; arbitrary client edits are rejected.
    INV-2 / INV-6: the replay gateway implements the same completer contract as
        `GatewayService`; it performs no Tier 1/2 calculation and no network I/O.

The completer identifies the persona from the system prompt exactly as the live
worker does, then returns that preset's scripted verdict JSON. Provider and
model identifiers make the mode explicit in the recorded trace, and usage/cost
are zero so replay cannot masquerade as metered provider inference.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from src.assessment.models import AssessmentRequest, ExecutionMode
from src.assessment.profiles import SampleProfile, build_request
from src.gateway.contracts import (
    GatewayError,
    GatewayErrorCategory,
    GatewayRequest,
    GatewayResult,
    ProviderUsage,
)
from src.schemas.evidence_bundle import PersonaVerdict

#: Checked-in scripted verdicts keyed by sample `preset_id`.
REPLAY_VERDICTS_PATH: Path = Path(__file__).with_name("data") / "replay_verdicts.json"

#: Trace-visible identity of a replayed completion (never a live provider).
REPLAY_PROVIDER: str = "offline_replay"
REPLAY_MODEL: str = "scripted-preset"

#: Persona marker emitted by the Tier 3 system prompts (`"persona": "cro"`).
PERSONA_MARKER = re.compile(r'"persona": "(cro|growth|capital)"')

__all__ = [
    "PERSONA_MARKER",
    "REPLAY_MODEL",
    "REPLAY_PROVIDER",
    "REPLAY_VERDICTS_PATH",
    "OfflineReplayGateway",
    "ReplayFixtureError",
    "ReplayLibrary",
    "ReplayProfileError",
    "load_replay_verdicts",
]


class ReplayProfileError(ValueError):
    """Raised when an `offline_replay` request matches no checked-in preset."""


class ReplayFixtureError(ValueError):
    """Raised when the checked-in replay fixture is missing or malformed."""


class ReplayVerdictSet(BaseModel):
    """The three scripted persona verdicts for one preset."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    cro: PersonaVerdict
    growth: PersonaVerdict
    capital: PersonaVerdict

    def for_persona(self, persona: str) -> PersonaVerdict | None:
        """Return the scripted verdict for a canonical persona, if present."""
        return {
            "cro": self.cro,
            "growth": self.growth,
            "capital": self.capital,
        }.get(persona)

    def as_mapping(self) -> dict[str, PersonaVerdict]:
        """Return `{persona: verdict}` for the three scripted personas."""
        return {"cro": self.cro, "growth": self.growth, "capital": self.capital}


class ReplayFixture(BaseModel):
    """Versioned container for the checked-in scripted verdicts."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: str = Field(min_length=1)
    presets: dict[str, ReplayVerdictSet]


def load_replay_verdicts(
    path: Path | str = REPLAY_VERDICTS_PATH,
) -> dict[str, ReplayVerdictSet]:
    """Load and validate the checked-in replay fixture.

    Args:
        path: Fixture location; defaults to the packaged `data/` file.

    Returns:
        Scripted verdict sets keyed by preset id.

    Raises:
        ReplayFixtureError: If the file is missing, unreadable, or invalid.
        ValidationError: If a scripted verdict violates the persona contract.
    """
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ReplayFixtureError(
            f"Replay verdict fixture is missing or unreadable: {type(exc).__name__}."
        ) from exc
    if not isinstance(payload, dict):
        raise ReplayFixtureError("Replay verdict fixture must be a JSON object.")
    try:
        fixture = ReplayFixture.model_validate(payload)
    except ValidationError as exc:
        raise ReplayFixtureError("Replay verdict fixture failed validation.") from exc
    for preset_id, verdicts in fixture.presets.items():
        for persona, verdict in verdicts.as_mapping().items():
            if verdict.persona != persona:
                raise ReplayFixtureError(
                    f"Replay verdict for preset {preset_id!r} keyed {persona!r} "
                    f"declares persona {verdict.persona!r}."
                )
    return dict(fixture.presets)


class OfflineReplayGateway:
    """Replay one preset's scripted verdicts behind the completer contract."""

    def __init__(self, preset_id: str, verdicts: ReplayVerdictSet) -> None:
        self.preset_id = preset_id
        self._verdicts = verdicts

    def complete(self, request: GatewayRequest) -> GatewayResult:
        """Return the scripted verdict for the persona named in the prompt.

        Raises:
            GatewayError: If the prompt names no canonical persona or the preset
                carries no verdict for it; the graph then records an incomplete
                outcome instead of inventing a reply.
        """
        persona = _persona_from(request)
        verdict = self._verdicts.for_persona(persona) if persona else None
        if persona is None or verdict is None:
            raise GatewayError(
                GatewayErrorCategory.CALLER_INPUT_ERROR,
                "Scripted replay has no verdict for the requested persona.",
                correlation_id=request.correlation_id,
                provider=REPLAY_PROVIDER,
            )
        return GatewayResult(
            correlation_id=request.correlation_id,
            content=verdict.model_dump_json(),
            provider=REPLAY_PROVIDER,
            model=REPLAY_MODEL,
            latency_ms=0.0,
            usage=ProviderUsage(
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
            ),
            cost_usd=0.0,
        )


class ReplayLibrary:
    """Preset-only replay index: exact-match validation plus completers."""

    def __init__(
        self,
        presets: Mapping[str, SampleProfile],
        verdicts: Mapping[str, ReplayVerdictSet],
    ) -> None:
        self._presets = dict(presets)
        self._verdicts = dict(verdicts)

    @classmethod
    def from_defaults(
        cls,
        presets: Mapping[str, SampleProfile],
        path: Path | str = REPLAY_VERDICTS_PATH,
    ) -> ReplayLibrary:
        """Build the library from the packaged fixture, failing closed if invalid."""
        return cls(presets, load_replay_verdicts(path))

    def preset_id_for(self, request: AssessmentRequest) -> str:
        """Return the preset id this request reproduces exactly.

        Args:
            request: A validated `offline_replay` assessment request.

        Returns:
            The matching checked-in preset id.

        Raises:
            ReplayProfileError: If no preset matches the submitted values or the
                matching preset has no scripted verdicts.
        """
        # ADR-037 (Phase 8 B4): replay is exact-preset only. Any governed
        # profile selection makes the request differ from the checked-in
        # preset as recorded, so fail closed here for every caller.
        if request.threshold_profile is not None or request.model_preset is not None:
            raise ReplayProfileError(
                "Offline replay accepts only unmodified checked-in sample presets."
            )
        for preset_id, profile in self._presets.items():
            if build_request(profile, ExecutionMode.OFFLINE_REPLAY) == request:
                if preset_id in self._verdicts:
                    return preset_id
                raise ReplayProfileError(
                    f"Preset {preset_id!r} has no scripted replay verdicts."
                )
        raise ReplayProfileError(
            "Offline replay accepts only unmodified checked-in sample presets."
        )

    def completer(self, preset_id: str) -> OfflineReplayGateway:
        """Return a completer bound to one preset's scripted verdicts."""
        return OfflineReplayGateway(preset_id, self._verdicts[preset_id])


def _persona_from(request: GatewayRequest) -> str | None:
    """Extract the canonical persona declared by the request's system prompt."""
    for message in request.messages:
        match = PERSONA_MARKER.search(message.content)
        if match is not None:
            return match.group(1)
    return None
