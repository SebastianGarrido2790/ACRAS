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


def build_messages(bundle: EvidenceBundle) -> list[GatewayMessage]:
    """Build the isolated Capital request messages from the shared bundle."""
    return build_persona_messages(
        bundle,
        persona=PERSONA,
        role_name=ROLE_NAME,
        mandate=MANDATE,
        required_evidence=REQUIRED_EVIDENCE,
        supporting_evidence=SUPPORTING_EVIDENCE,
    )


def missing_required(bundle: EvidenceBundle) -> list[str]:
    """Return the Capital persona's required evidence that is unavailable."""
    return missing_evidence(bundle, REQUIRED_EVIDENCE)
