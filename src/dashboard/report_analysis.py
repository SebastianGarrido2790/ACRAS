"""Deterministic strengths/alerts derivation for the printable risk report.

Presentation-only: thresholds are conservative credit heuristics applied to
already-computed deterministic ratios (`compute_financial_ratios`, ADR-033).
This module invents no numbers and changes no verdicts — it only labels
supplied ratio values for display in `report_print.html`, so a risk manager
can see at a glance what supports or endangers the credit case.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

__all__ = ["diagnose_ratios", "strengths_and_alerts"]

# (strong_at_or_above, weak_below) per ratio; margins are fractions.
_THRESHOLDS: dict[str, tuple[float, float]] = {
    "current_ratio": (1.5, 1.0),
    "quick_ratio": (1.0, 0.8),
    "debt_to_equity": (1.0, 2.0),  # inverted: strong when low, handled below
    "interest_coverage": (3.0, 1.5),
    "ebitda_margin": (0.15, 0.05),
    "net_profit_margin": (0.10, 0.0),
    "asset_turnover": (1.0, 0.5),
}

_LABELS: dict[str, str] = {
    "current_ratio": "Liquidity (current ratio)",
    "quick_ratio": "Quick ratio",
    "debt_to_equity": "Leverage (debt / equity)",
    "interest_coverage": "Interest coverage",
    "ebitda_margin": "Operating (EBITDA) margin",
    "net_profit_margin": "Net profit margin",
    "asset_turnover": "Asset turnover",
}

_INVERTED = frozenset({"debt_to_equity"})


def diagnose_ratios(
    ratios: Mapping[str, float],
) -> list[tuple[str, float, str]]:
    """Return (label, formatted value, diagnosis) rows in display order.

    Diagnosis is Strong / Moderate / Weak from the fixed thresholds above;
    `debt_to_equity` is inverted (low leverage is strong).
    """
    rows: list[tuple[str, float, str]] = []
    for name in _LABELS:
        if name not in ratios:
            continue
        value = float(ratios[name])
        strong_at, weak_at = _THRESHOLDS[name]
        if name in _INVERTED:
            diagnosis = (
                "Strong" if value <= strong_at else "Weak" if value > weak_at else "Moderate"
            )
        else:
            diagnosis = (
                "Strong" if value >= strong_at else "Weak" if value < weak_at else "Moderate"
            )
        rows.append((_LABELS[name], value, diagnosis))
    return rows


def strengths_and_alerts(
    ratios: Mapping[str, float],
    covenant_flags: Sequence[str] = (),
) -> tuple[list[str], list[str]]:
    """Derive display bullets from ratio diagnoses and covenant flags.

    Strong ratios become strengths; Weak ratios and covenant breaches become
    alerts. Moderate ratios appear in neither list (they are visible as
    "Moderate" in the snapshot table).
    """
    strengths: list[str] = []
    alerts: list[str] = []
    for label, value, diagnosis in diagnose_ratios(ratios):
        if diagnosis == "Strong":
            strengths.append(f"{label}: {value:.2f} — { _strength_text(label, value) }")
        elif diagnosis == "Weak":
            alerts.append(f"{label}: {value:.2f} — { _weak_text(label, value) }")
    for flag in covenant_flags:
        alerts.append(
            f"Covenant flag: {flag} — flagged breach requires mitigation before approval."
        )
    return strengths, alerts


def _strength_text(label: str, value: float) -> str:
    name = label.lower()
    if "liquidity" in name or "quick" in name:
        return "short-term obligations comfortably covered"
    if "leverage" in name:
        return "leverage is controlled relative to equity"
    if "coverage" in name:
        return "earnings comfortably cover interest expense"
    return "healthy level supports debt service"


def _weak_text(label: str, value: float) -> str:
    name = label.lower()
    if "liquidity" in name or "quick" in name:
        return "short-term obligations are not fully covered"
    if "leverage" in name:
        return "high leverage relative to equity cushion"
    if "coverage" in name:
        return "earnings provide thin cover over interest expense"
    if "margin" in name:
        return "thin profitability limits debt-service capacity"
    return "efficiency is low relative to the asset base"
