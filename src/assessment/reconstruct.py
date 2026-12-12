"""Deterministic Tier 3 report reconstruction from a stored audit record.

Governed by:
    D6-02 (approved 2026-12-10): a completed report is reconstructible byte for
        byte from `AuditRecord` data alone, with a SHA-256 integrity check.
    P6-01-FR-26..28: rebuild via the deterministic `build_report`, verify
        `report_sha256`, return `None` for `incomplete`, and never synthesize a
        partial report.
    INV-1/INV-10: reconstruction calls no Tier 1/2/3 path and no provider; the
        rebuilt report remains decision support only.

The function is pure apart from hashing: it reads only the stored bundle, the
unmodified trace, and the pinned thresholds on the trace.
"""

from __future__ import annotations

import hashlib

from src.agents.orchestration.escalation import EscalationResult
from src.agents.orchestration.report import Tier3Report, build_report
from src.assessment.models import AuditRecord

__all__ = [
    "ReconstructionError",
    "ReportIntegrityError",
    "compute_report_sha256",
    "reconstruct_report",
]


class ReconstructionError(ValueError):
    """Raised when a stored record cannot yield a verified report."""


class ReportIntegrityError(ReconstructionError):
    """Raised when the rebuilt Markdown hash differs from the stored digest."""


def compute_report_sha256(markdown: str) -> str:
    """Return the lowercase SHA-256 digest of a report's Markdown."""
    return hashlib.sha256(markdown.encode("utf-8")).hexdigest()


def reconstruct_report(record: AuditRecord) -> Tier3Report | None:
    """Rebuild the stored Tier 3 report and verify its Markdown digest.

    Args:
        record: The immutable audit envelope to reconstruct from.

    Returns:
        The rebuilt `Tier3Report` for `success`/`escalate`, or `None` for
        `incomplete` (which never has a report).

    Raises:
        ReconstructionError: If a completed record lacks the convergence values
            required by the deterministic report builder.
        ReportIntegrityError: If the rebuilt Markdown digest differs from
            `record.report_sha256`.
    """
    if record.trace.status == "incomplete":
        return None
    if record.trace.divergence is None or record.trace.tier1_confidence is None:
        raise ReconstructionError(
            "A completed audit record must carry `divergence` and "
            "`tier1_confidence` on its trace."
        )

    escalation = EscalationResult(
        status=record.trace.status,
        reasons=record.trace.reasons,
        human_review_required=record.trace.human_review_required,
    )
    report = build_report(
        record.bundle,
        record.trace.divergence_inputs,
        escalation,
        divergence=record.trace.divergence,
        divergence_threshold=record.trace.divergence_threshold,
        tier1_confidence=record.trace.tier1_confidence,
        tier1_confidence_proxy=record.trace.tier1_confidence_proxy,
    )
    if compute_report_sha256(report.markdown) != record.report_sha256:
        raise ReportIntegrityError(
            "Reconstructed report Markdown does not match the stored `report_sha256`."
        )
    return report
