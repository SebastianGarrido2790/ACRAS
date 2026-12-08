"""Growth persona prompt builder — commercial/relationship mandate (P4-02 / T3-T10).

Governed by:
    INV-8 (ADR-008): the persona stays the domain-native Growth role.
    T3-FR-05: reads only the shared bundle plus its own rubric.
    T3-FR-08: ``revenue_growth_rate`` and ``pipeline_value_estimate`` are the
        required evidence; missing values are surfaced as limitations.
    T3-FR-09: uses the approved lean anchors and canonical recommendation literals.
"""

from __future__ import annotations

from typing import Final, Literal

from src.agents.prompts.digest import build_persona_messages, missing_evidence
from src.gateway.contracts import GatewayMessage
from src.schemas.evidence_bundle import EvidenceBundle

PERSONA: Final[Literal["growth"]] = "growth"
ROLE_NAME: Final[str] = "Growth and Commercial Value"
MANDATE: Final[str] = (
    "Commercial value: weigh revenue trajectory, pipeline, and relationship value."
)
REQUIRED_EVIDENCE: Final[tuple[str, ...]] = (
    "revenue_growth_rate",
    "pipeline_value_estimate",
)
SUPPORTING_EVIDENCE: Final[tuple[str, ...]] = ("credit_rating", "financial_ratios")

#: Evidence-to-stance guidance for the commercial mandate (PROMPT_VERSION v2).
DECISION_RUBRIC: Final[str] = (
    "- Contracting and thin: if revenue_growth_rate is negative and "
    "pipeline_value_estimate is below 100000, recommend reject with lean at or "
    "below -0.6.\n"
    "- Strong expansion: if revenue_growth_rate is at least 0.15 and "
    "pipeline_value_estimate is at least 500000, recommend approve with lean at "
    "or above +0.6.\n"
    "- Positive trajectory: if revenue_growth_rate is non-negative and "
    "pipeline_value_estimate is at least 150000, recommend approve with lean "
    "between +0.2 and +0.6.\n"
    "- Otherwise recommend conditional with lean between -0.1 and +0.3; if "
    "required evidence is unavailable, keep lean near 0.0 and confidence low."
)


def build_messages(bundle: EvidenceBundle) -> list[GatewayMessage]:
    """Build the isolated Growth request messages from the shared bundle."""
    return build_persona_messages(
        bundle,
        persona=PERSONA,
        role_name=ROLE_NAME,
        mandate=MANDATE,
        required_evidence=REQUIRED_EVIDENCE,
        supporting_evidence=SUPPORTING_EVIDENCE,
        decision_rubric=DECISION_RUBRIC,
    )


def missing_required(bundle: EvidenceBundle) -> list[str]:
    """Return the Growth persona's required evidence that is unavailable."""
    return missing_evidence(bundle, REQUIRED_EVIDENCE)
