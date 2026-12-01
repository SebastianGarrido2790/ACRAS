"""Deterministic Tier 3 executive report (P4-04 / T3-FR-15/16, D4-05).

Governed by:
    INV-1: report numbers come from typed Tier 1/2 bundle fields; persona
        output never feeds a calculation.
    INV-9/INV-10: ``escalate`` is flagged for human review, and no report
        approves credit.
    T3-FR-15: a deterministic template over typed fields, verdicts, and the
        convergence result; every number originates from a typed field, persona
        rationale is quoted verbatim and attributed, and no LLM is called.
    T3-FR-16: ``incomplete`` produces no report. No partial or averaged report
        exists.
    D4-05: deterministic template; persona prose stays attributed and unedited.

Rendering is pure and deterministic: no timestamp, random value, or model call.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.agents.orchestration.escalation import EscalationResult
from src.agents.prompts.digest import NOT_AVAILABLE, PersonaKey
from src.schemas.evidence_bundle import EvidenceBundle, PersonaVerdict

#: Canonical persona order for deterministic rendering.
CANONICAL_ORDER: tuple[PersonaKey, ...] = ("cro", "growth", "capital")

#: Display names used for attribution. These are labels, not model input.
PERSONA_LABELS: dict[PersonaKey, str] = {
    "cro": "CRO",
    "growth": "Growth",
    "capital": "Capital",
}

#: The only statuses that may carry a report.
ReportStatus = Literal["success", "escalate"]


def _format_number(value: float | None) -> str:
    """Format a typed number with fixed precision; absence stays explicit."""
    if value is None:
        return NOT_AVAILABLE
    return f"{value:.6f}"


class PersonaReportBlock(BaseModel):
    """One attributed persona section; rationale is copied verbatim."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    persona: PersonaKey
    label: str = Field(min_length=1)
    recommendation: str
    lean: float
    confidence: float
    rationale: str
    limitations: tuple[str, ...] = ()


class Tier3Report(BaseModel):
    """Structured report plus its deterministic Markdown rendering."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    company_id: str = Field(min_length=1)
    credit_rating: str | None = None
    pd: float | None = None
    pd_band_p10: float | None = None
    pd_band_p50: float | None = None
    pd_band_p90: float | None = None
    status: ReportStatus
    reasons: tuple[str, ...] = ()
    human_review_required: bool
    divergence: float = Field(ge=0.0, le=1.0)
    divergence_threshold: float = Field(ge=0.0, le=1.0)
    tier1_confidence: float = Field(ge=0.0, le=1.0)
    tier1_confidence_proxy: str = Field(min_length=1)
    personas: tuple[PersonaReportBlock, ...]
    markdown: str = Field(min_length=1)

    @model_validator(mode="after")
    def persona_blocks_are_canonical(self) -> Tier3Report:
        """Require exactly the three canonical persona blocks, once each."""
        personas = [block.persona for block in self.personas]
        if len(personas) != 3 or set(personas) != set(CANONICAL_ORDER):
            raise ValueError(
                "A report requires exactly the canonical personas "
                f"{sorted(CANONICAL_ORDER)}; got {sorted(personas)}."
            )
        return self


def _ordered_verdicts(verdicts: Sequence[PersonaVerdict]) -> dict[PersonaKey, PersonaVerdict]:
    """Index the three verdicts by persona, rejecting duplicates or gaps."""
    if len(verdicts) != 3:
        raise ValueError(f"A report requires exactly 3 verdicts; got {len(verdicts)}.")
    indexed: dict[PersonaKey, PersonaVerdict] = {
        verdict.persona: verdict for verdict in verdicts
    }
    if len(indexed) != 3 or set(indexed) != set(CANONICAL_ORDER):
        raise ValueError(
            "A report requires the canonical personas "
            f"{sorted(CANONICAL_ORDER)}; got {sorted(indexed)}."
        )
    return indexed


def build_report(
    bundle: EvidenceBundle,
    verdicts: Sequence[PersonaVerdict],
    escalation: EscalationResult,
    *,
    divergence: float,
    divergence_threshold: float,
    tier1_confidence: float,
    tier1_confidence_proxy: str,
) -> Tier3Report:
    """Assemble the deterministic executive report for a non-incomplete run.

    Args:
        bundle: The shared validated evidence bundle.
        verdicts: The three persona verdicts.
        escalation: The convergence outcome; must not be ``incomplete``.
        divergence: Deterministic divergence in ``[0, 1]``.
        divergence_threshold: Configured escalation threshold.
        tier1_confidence: Selected confidence proxy value in ``[0, 1]``.
        tier1_confidence_proxy: Configured proxy name.

    Returns:
        A ``Tier3Report`` whose Markdown is rendered from typed fields only.

    Raises:
        ValueError: If the outcome is ``incomplete`` or the verdict set is not
            exactly the three canonical personas (T3-FR-16).
    """
    if escalation.status == "incomplete":
        raise ValueError("An incomplete outcome produces no report (T3-FR-16).")

    indexed = _ordered_verdicts(verdicts)
    blocks = tuple(
        PersonaReportBlock(
            persona=persona,
            label=PERSONA_LABELS[persona],
            recommendation=indexed[persona].recommendation,
            lean=indexed[persona].lean,
            confidence=indexed[persona].confidence,
            rationale=indexed[persona].rationale,
            limitations=tuple(indexed[persona].limitations),
        )
        for persona in CANONICAL_ORDER
    )
    reasons = tuple(reason.value for reason in escalation.reasons)
    band = bundle.pd_band
    markdown = _render_markdown(
        bundle=bundle,
        blocks=blocks,
        status=escalation.status,
        reasons=reasons,
        human_review_required=escalation.human_review_required,
        divergence=divergence,
        divergence_threshold=divergence_threshold,
        tier1_confidence=tier1_confidence,
        tier1_confidence_proxy=tier1_confidence_proxy,
    )
    return Tier3Report(
        company_id=bundle.company_id,
        credit_rating=bundle.credit_rating,
        pd=bundle.pd,
        pd_band_p10=band.p10 if band is not None else None,
        pd_band_p50=band.p50 if band is not None else None,
        pd_band_p90=band.p90 if band is not None else None,
        status=escalation.status,
        reasons=reasons,
        human_review_required=escalation.human_review_required,
        divergence=divergence,
        divergence_threshold=divergence_threshold,
        tier1_confidence=tier1_confidence,
        tier1_confidence_proxy=tier1_confidence_proxy,
        personas=blocks,
        markdown=markdown,
    )


def _render_markdown(
    *,
    bundle: EvidenceBundle,
    blocks: tuple[PersonaReportBlock, ...],
    status: ReportStatus,
    reasons: tuple[str, ...],
    human_review_required: bool,
    divergence: float,
    divergence_threshold: float,
    tier1_confidence: float,
    tier1_confidence_proxy: str,
) -> str:
    """Render the fixed Markdown template from typed fields and blocks."""
    band = bundle.pd_band
    band_text = (
        " / ".join(
            _format_number(value)
            for value in (band.p10, band.p50, band.p90)
        )
        if band is not None
        else NOT_AVAILABLE
    )
    reasons_text = ", ".join(reasons) if reasons else "none"
    review_text = (
        "**Human review required.** This report is not an approval."
        if human_review_required
        else "**No escalation triggered.** Human review remains the decision authority."
    )

    lines: list[str] = [
        f"# Tier 3 Credit Risk Report — {bundle.company_id}",
        "",
        "## Evidence summary",
        "",
        f"- Credit rating: {bundle.credit_rating or NOT_AVAILABLE}",
        f"- Probability of default: {_format_number(bundle.pd)}",
        f"- PD band (P10 / P50 / P90): {band_text}",
        "",
        "## Convergence",
        "",
        f"- Outcome: {status}",
        f"- Divergence: {_format_number(divergence)} "
        f"(threshold {_format_number(divergence_threshold)})",
        f"- Tier 1 confidence ({tier1_confidence_proxy}): "
        f"{_format_number(tier1_confidence)}",
        f"- Escalation reasons: {reasons_text}",
        "",
        "## Persona interpretations",
        "",
    ]
    for block in blocks:
        limitations = "; ".join(block.limitations) if block.limitations else "none"
        lines.extend(
            [
                f"### {block.label} — {block.recommendation} "
                f"(lean {_format_number(block.lean)}, "
                f"confidence {_format_number(block.confidence)})",
                "",
                f"> {block.rationale}",
                "",
                f"Limitations: {limitations}",
                "",
            ]
        )
    lines.extend(
        [
            "## Review notice",
            "",
            review_text,
            "",
            "Decision support only. This report does not approve credit (INV-10).",
        ]
    )
    return "\n".join(lines)
