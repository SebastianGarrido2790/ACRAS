"""Presentation-layer derivation tests for the printable risk report.

Governed by: `report_analysis` thresholds are display heuristics over
deterministic ratios (ADR-033); they must never change a verdict. These
tests pin the Strong/Moderate/Weak boundaries and strengths/alerts split.
"""

from __future__ import annotations

from src.dashboard.report_analysis import diagnose_ratios, strengths_and_alerts


def _diagnosis(ratios: dict[str, float], label: str) -> str:
    return {row[0]: row[2] for row in diagnose_ratios(ratios)}[label]


def test_strong_and_weak_boundaries() -> None:
    assert _diagnosis({"current_ratio": 1.5}, "Liquidity (current ratio)") == "Strong"
    assert _diagnosis({"current_ratio": 1.49}, "Liquidity (current ratio)") == "Moderate"
    assert _diagnosis({"current_ratio": 0.99}, "Liquidity (current ratio)") == "Weak"
    assert _diagnosis({"interest_coverage": 3.0}, "Interest coverage") == "Strong"
    assert _diagnosis({"interest_coverage": 1.49}, "Interest coverage") == "Weak"


def test_leverage_is_inverted() -> None:
    assert _diagnosis({"debt_to_equity": 0.5}, "Leverage (debt / equity)") == "Strong"
    assert _diagnosis({"debt_to_equity": 1.5}, "Leverage (debt / equity)") == "Moderate"
    assert _diagnosis({"debt_to_equity": 2.5}, "Leverage (debt / equity)") == "Weak"


def test_strengths_and_alerts_split_and_covenants() -> None:
    strengths, alerts = strengths_and_alerts(
        {"current_ratio": 2.0, "interest_coverage": 0.8, "ebitda_margin": 0.10},
        covenant_flags=["minimum_interest_coverage: breach"],
    )
    assert any("current ratio" in item.lower() or "liquidity" in item.lower() for item in strengths)
    # Moderate EBITDA margin (0.10) appears in neither list.
    assert not any("ebitda" in item.lower() for item in strengths + alerts)
    assert any("interest coverage" in item.lower() for item in alerts)
    assert any("Covenant flag" in item for item in alerts)
