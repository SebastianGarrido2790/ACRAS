"""Deterministic persona-neutral evidence digest and shared prompt scaffolding.

Governed by:
    INV-2 (ADR-002): personas read the shared typed ``EvidenceBundle``; no ad hoc
        context is injected.
    INV-5 (ADR-005): the three personas share one evidence rendering and a uniform
        low temperature; divergence comes from role-conditioned rubrics only.
    T3-FR-05: a persona is built from the shared bundle plus its own rubric only.
    T3-FR-08: missing required evidence is rendered as an explicit
        ``not available`` marker, never coerced to ``0.0``, ``False``, or an
        invented value.
    T3-FR-09: every persona prompt carries the approved lean anchor table and the
        canonical ``approve`` / ``conditional`` / ``reject`` literals.
    ``plan.md`` §4: one digest shared by the three persona builders.

The digest deliberately excludes ``persona_verdicts`` and ``raw_features`` so a
persona cannot see a peer's verdict or the raw evidence-gathering trace.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Final, Literal

from src.gateway.contracts import GatewayMessage, GatewayMessageRole
from src.schemas.evidence_bundle import EvidenceBundle

#: Canonical persona keys (INV-8 / ADR-008).
PersonaKey = Literal["cro", "growth", "capital"]

#: Versioned prompt-set identity for candidate evaluations (P5-03 evidence).
PROMPT_VERSION: Final[str] = "tier3-prompts-v2"

#: Explicit marker for evidence that is absent. Never render absence as a value.
NOT_AVAILABLE: Final[str] = "not available"

#: The four Tier 3 interpretation fields added by ADR-016.
TIER3_EVIDENCE: Final[tuple[str, ...]] = (
    "concentration_flag",
    "covenant_flags",
    "pipeline_value_estimate",
    "revenue_growth_rate",
)

#: Approved lean anchors (`plan.md` §4.1 / Q-4). ``lean`` is directional support,
#: independent of the categorical ``recommendation``.
LEAN_ANCHOR_TABLE: Final[tuple[tuple[str, str], ...]] = (
    ("+1.0", "Mandate strongly favors approval; no material mitigant."),
    ("+0.5", "Favorable, with identified but manageable concerns."),
    ("0.0", "Genuinely balanced; cannot lean either way on available evidence."),
    ("-0.5", "Opposed, though specific mitigants could change the view."),
    ("-1.0", "Mandate strongly opposes; material unmitigated risk or breach."),
)


def _format_float(value: float) -> str:
    """Render a float with a fixed precision so the digest is byte-stable."""
    return f"{value:.6f}"


def _format_flags(flags: list[str] | None) -> str:
    """Render covenant flags deterministically; ``None`` is not an empty list."""
    if flags is None:
        return NOT_AVAILABLE
    return "[" + ", ".join(sorted(flags)) + "]"


def _format_bool(value: bool | None) -> str:
    """Render a tri-state flag; ``None`` is not ``False``."""
    if value is None:
        return NOT_AVAILABLE
    return "true" if value else "false"


def render_digest(bundle: EvidenceBundle) -> str:
    """Render the shared, deterministic evidence digest for every persona.

    Field order and float precision are fixed. A missing value is rendered as
    ``not available``; it is never replaced by a zero-like default.
    """
    band = bundle.pd_band
    lines: list[str] = [
        "EVIDENCE DIGEST",
        f"company_id: {bundle.company_id}",
        f"schema_version: {bundle.schema_version}",
        "tier_1:",
        f"  pd: {_format_float(bundle.pd) if bundle.pd is not None else NOT_AVAILABLE}",
        "  credit_rating: "
        + (bundle.credit_rating if bundle.credit_rating is not None else NOT_AVAILABLE),
        "tier_2:",
        f"  pd_band_p10: {_format_float(band.p10) if band is not None else NOT_AVAILABLE}",
        f"  pd_band_p50: {_format_float(band.p50) if band is not None else NOT_AVAILABLE}",
        f"  pd_band_p90: {_format_float(band.p90) if band is not None else NOT_AVAILABLE}",
        "  p90_pd: "
        + (_format_float(bundle.p90_pd) if bundle.p90_pd is not None else NOT_AVAILABLE),
        "  financial_ratios:",
    ]
    if bundle.financial_ratios:
        lines.extend(
            f"    {key}: {_format_float(bundle.financial_ratios[key])}"
            for key in sorted(bundle.financial_ratios)
        )
    else:
        lines.append(f"    {NOT_AVAILABLE}")

    lines.extend(
        [
            "tier_3:",
            f"  covenant_flags: {_format_flags(bundle.covenant_flags)}",
            "  revenue_growth_rate: "
            + (
                _format_float(bundle.revenue_growth_rate)
                if bundle.revenue_growth_rate is not None
                else NOT_AVAILABLE
            ),
            "  pipeline_value_estimate: "
            + (
                _format_float(bundle.pipeline_value_estimate)
                if bundle.pipeline_value_estimate is not None
                else NOT_AVAILABLE
            ),
            f"  concentration_flag: {_format_bool(bundle.concentration_flag)}",
            "provenance:",
        ]
    )
    if bundle.provenance:
        lines.extend(f"  {key}: {bundle.provenance[key]}" for key in sorted(bundle.provenance))
    else:
        lines.append(f"  {NOT_AVAILABLE}")
    return "\n".join(lines)


def missing_evidence(bundle: EvidenceBundle, fields: Iterable[str]) -> list[str]:
    """Return the named bundle fields whose value is ``None``.

    ``p90_pd`` is a computed property, so it is read through ``getattr`` like the
    stored fields. The result preserves the caller's field order.
    """
    return [field for field in fields if getattr(bundle, field, None) is None]


def build_system_prompt(
    *,
    persona: PersonaKey,
    role_name: str,
    mandate: str,
    required_evidence: tuple[str, ...],
    supporting_evidence: tuple[str, ...] = (),
    decision_rubric: str = "",
) -> str:
    """Compose one persona's system prompt, including the shared rules.

    Only the role framing and rubric differ between personas. The system prompt
    names no other persona, so a request cannot reveal a peer's mandate.
    ``decision_rubric`` is the persona's own evidence-to-stance guidance; it must
    not reference another persona or its evidence.
    """
    anchors = "\n".join(f"  {lean}: {description}" for lean, description in LEAN_ANCHOR_TABLE)
    supporting = ", ".join(supporting_evidence) if supporting_evidence else "none"
    rubric = (
        f"\nDecision rubric for this mandate:\n{decision_rubric.strip()}\n"
        if decision_rubric.strip()
        else ""
    )
    return (
        f"You are the {role_name} persona in ACRAS, one of three independent "
        "credit-risk personas.\n"
        f"Mandate: {mandate}\n"
        f"Required evidence: {', '.join(required_evidence)}\n"
        f"Supporting evidence: {supporting}\n\n"
        "You evaluate the same evidence digest as the other personas, but you must "
        "apply only your own mandate. You must not see, request, or infer another "
        "persona's view, verdict, or rationale.\n\n"
        "Return exactly one JSON object and nothing else:\n"
        f'{{"persona": "{persona}", "recommendation": '
        '"<approve|conditional|reject>", "lean": <float -1.0..1.0>, '
        '"confidence": <float 0.0..1.0>, "rationale": "<1-3 sentences>", '
        '"limitations": ["<unverifiable or missing evidence>", ...]}\n\n'
        "Rules:\n"
        "- Use only the evidence digest. Never invent a value.\n"
        f'- If a required field is "{NOT_AVAILABLE}", add a limitations entry '
        "naming it and lower confidence if appropriate.\n"
        "- recommendation and lean are separate fields; they may diverge.\n"
        "- Lean anchors:\n"
        f"{anchors}\n"
        "- Lean calibration:\n"
        "  * Scale lean to the strength of your own mandate evidence; do not "
        "default to a mild value when that evidence is decisive.\n"
        "  * Decisive, unmitigated evidence must use a magnitude at or beyond "
        "0.5. Reserve magnitudes below 0.2 for genuinely balanced evidence.\n"
        "  * Absent required evidence keeps lean near 0.0 and confidence low; do "
        "not guess a direction.\n"
        "  * Keep the recommendation consistent with the direction and magnitude "
        "of lean.\n"
        f"{rubric}"
    )


def build_persona_messages(
    bundle: EvidenceBundle,
    *,
    persona: PersonaKey,
    role_name: str,
    mandate: str,
    required_evidence: tuple[str, ...],
    supporting_evidence: tuple[str, ...] = (),
    decision_rubric: str = "",
) -> list[GatewayMessage]:
    """Build the isolated system-plus-digest message pair for one persona."""
    return [
        GatewayMessage(
            role=GatewayMessageRole.SYSTEM,
            content=build_system_prompt(
                persona=persona,
                role_name=role_name,
                mandate=mandate,
                required_evidence=required_evidence,
                supporting_evidence=supporting_evidence,
                decision_rubric=decision_rubric,
            ),
        ),
        GatewayMessage(role=GatewayMessageRole.USER, content=render_digest(bundle)),
    ]
