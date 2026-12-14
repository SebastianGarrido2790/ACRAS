"""Single source for dashboard governance disclosures (Phase 6 / P6-02).

Governed by:
    P6-02-FR-15: every dashboard page and assessment summary discloses the
        Tier 1 conservative CV Brier `0.022884` (vs. the selection-optimistic
        test `0.020766`, A-04), Tier 3 `provisional-phase5` / `Gate 4 not
        passed`, and the INV-10 no-auto-approval notice.
    INV-10: outcomes are decision support only; human review retains credit
        authority.

The Tier 1 values reuse the pinned constants from `src.assessment.models` so a
future change to the disclosed metric cannot diverge between the audit record
and the UI.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict

from src.assessment.models import (
    CONSERVATIVE_CV_BRIER,
    CV_BRIER_CAVEAT,
    ExecutionMode,
)
from src.config.loader import AppConfig

#: Selection-optimistic held-out test Brier disclosed with its caveat (A-04).
OPTIMISTIC_TEST_BRIER: Final[float] = 0.020766

#: Gate 4 is not passed; Phase 6 must not present provisional thresholds as validated.
GATE4_STATUS: Final[str] = "not passed"

#: Short label used by templates and API summaries.
GATE4_LABEL: Final[str] = "Gate 4 not passed"

#: INV-10 disclosure: success is a convergence state, never loan approval.
INV10_NOTICE: Final[str] = (
    "Decision support only. ACRAS does not approve loans; a human credit "
    "authority reviews every outcome and retains the final decision."
)

#: Execution-mode badges (D6-05). Replay must never read as live inference.
LIVE_GATEWAY_BADGE: Final[str] = "LIVE GATEWAY"
OFFLINE_REPLAY_BADGE: Final[str] = "OFFLINE REPLAY - NOT LIVE LLM INFERENCE"

__all__ = [
    "GATE4_LABEL",
    "GATE4_STATUS",
    "INV10_NOTICE",
    "LIVE_GATEWAY_BADGE",
    "OFFLINE_REPLAY_BADGE",
    "OPTIMISTIC_TEST_BRIER",
    "GovernanceDisclosure",
    "governance_disclosure",
    "mode_badge",
]


def mode_badge(mode: ExecutionMode) -> str:
    """Return the disclosure badge for one execution mode (`P6-02-FR-14`)."""
    if mode is ExecutionMode.OFFLINE_REPLAY:
        return OFFLINE_REPLAY_BADGE
    return LIVE_GATEWAY_BADGE


class GovernanceDisclosure(BaseModel):
    """Typed governance context attached to every API summary and HTML page."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    tier1_cv_brier: float = CONSERVATIVE_CV_BRIER
    tier1_test_brier: float = OPTIMISTIC_TEST_BRIER
    tier1_cv_brier_caveat: str = CV_BRIER_CAVEAT
    tier3_calibration: str
    gate4_status: str = GATE4_STATUS
    gate4_label: str = GATE4_LABEL
    inv10_notice: str = INV10_NOTICE
    decision_support_only: bool = True


def governance_disclosure(config: AppConfig) -> GovernanceDisclosure:
    """Build the disclosure context from the loaded project configuration."""
    return GovernanceDisclosure(tier3_calibration=config.tier3.calibration)
