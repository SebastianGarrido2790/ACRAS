"""Capital persona prompt builder — cost-of-capital mandate (P4-02 / T3-T10).

Governed by:
    INV-8 (ADR-008): the persona stays the domain-native Capital role.
    T3-FR-05: reads only the shared bundle plus its own rubric.
    T3-FR-08: ``concentration_flag``, ``p90_pd``, and ``credit_rating`` are the
        required evidence; missing values are surfaced as limitations.
    T3-FR-09: uses the approved lean anchors and canonical recommendation literals.
"""

from __future__ import annotations

from typing import Final, Literal

from src.agents.prompts.digest import build_persona_messages, missing_evidence
from src.gateway.contracts import GatewayMessage
from src.schemas.evidence_bundle import EvidenceBundle

PERSONA: Final[Literal["capital"]] = "capital"
ROLE_NAME: Final[str] = "Capital"
MANDATE: Final[str] = (
    "Cost of capital and concentration: weigh loss severity and funding efficiency."
)
REQUIRED_EVIDENCE: Final[tuple[str, ...]] = (
    "concentration_flag",
    "p90_pd",
    "credit_rating",
)
SUPPORTING_EVIDENCE: Final[tuple[str, ...]] = ("financial_ratios",)

#: Evidence-to-stance guidance for the cost/funding mandate (PROMPT_VERSION v2).
DECISION_RUBRIC: Final[str] = (
    "- Concentration: if concentration_flag is true, treat funding efficiency "
    "as impaired and recommend conditional or reject with lean at or below "
    "-0.5.\n"
    "- Efficient funding: if concentration_flag is false, credit_rating is BB "
    "or better, interest_coverage is at least 3.0, and current_ratio is at "
    "least 1.5, recommend approve with lean between +0.2 and +0.6.\n"
    "- Funding stress: if interest_coverage is below 1.5 or current_ratio is "
    "below 1.0, recommend conditional or reject with a negative lean.\n"
    "- Otherwise recommend conditional with lean between -0.3 and +0.3; if "
    "required evidence is unavailable, keep lean near 0.0 and confidence low."
)


def build_messages(bundle: EvidenceBundle) -> list[GatewayMessage]:
    """Build the isolated Capital request messages from the shared bundle."""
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
    """Return the Capital persona's required evidence that is unavailable."""
    return missing_evidence(bundle, REQUIRED_EVIDENCE)
