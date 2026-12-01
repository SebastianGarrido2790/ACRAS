"""CRO (Chief Risk Officer) persona prompt builder — tail-risk mandate (P4-02 / T3-T10).

Governed by:
    INV-8 (ADR-008): the persona stays the domain-native Chief Risk Officer.
    T3-FR-05: reads only the shared bundle plus its own rubric.
    T3-FR-08: ``p90_pd``, ``covenant_flags``, and ``credit_rating`` are the
        required evidence; missing values are surfaced as limitations.
    T3-FR-09: uses the approved lean anchors and canonical recommendation literals.
"""

from __future__ import annotations

from typing import Final, Literal

from src.agents.prompts.digest import build_persona_messages, missing_evidence
from src.gateway.contracts import GatewayMessage
from src.schemas.evidence_bundle import EvidenceBundle

PERSONA: Final[Literal["cro"]] = "cro"
ROLE_NAME: Final[str] = "Chief Risk Officer (CRO)"
MANDATE: Final[str] = "Tail-risk exposure: protect the lender against adverse default outcomes."
REQUIRED_EVIDENCE: Final[tuple[str, ...]] = (
    "p90_pd",
    "covenant_flags",
    "credit_rating",
)
SUPPORTING_EVIDENCE: Final[tuple[str, ...]] = ()


def build_messages(bundle: EvidenceBundle) -> list[GatewayMessage]:
    """Build the isolated CRO request messages from the shared bundle."""
    return build_persona_messages(
        bundle,
        persona=PERSONA,
        role_name=ROLE_NAME,
        mandate=MANDATE,
        required_evidence=REQUIRED_EVIDENCE,
        supporting_evidence=SUPPORTING_EVIDENCE,
    )


def missing_required(bundle: EvidenceBundle) -> list[str]:
    """Return the CRO's required evidence that is not available on the bundle."""
    return missing_evidence(bundle, REQUIRED_EVIDENCE)
