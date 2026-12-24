"""Presentation-layer derivation tests for the printable risk report.

Governed by: `report_analysis` thresholds are display heuristics over
deterministic ratios (ADR-033); they must never change a verdict. These
tests pin the Strong/Moderate/Weak boundaries and strengths/alerts split.
"""

from __future__ import annotations

from src.dashboard.report_analysis import (
    diagnose_ratios,
    distribution_histogram,
    strengths_and_alerts,
)
from src.tier2_simulation.engine import monte_carlo_scenario_pds, run_monte_carlo_simulation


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


def test_histogram_bins_and_degenerate_case() -> None:
    hist = distribution_histogram([0.0, 0.5, 0.5, 1.0], band=(0.1, 0.5, 0.9), bins=4)
    bars = hist["bars"]
    assert isinstance(bars, list) and len(bars) == 4
    assert hist["min"] == 0.0 and hist["max"] == 1.0
    assert hist["p50_pct"] == 50.0
    degenerate = distribution_histogram([0.0, 0.0, 0.0], band=(0.0, 0.0, 0.0))
    assert degenerate["bars"] == [{"left_pct": 0.0, "width_pct": 100.0, "height_pct": 35.0}]


def test_scenario_samples_reproduce_stored_band() -> None:
    """Falsification (M1): read-time recompute must reproduce the band exactly."""
    from src.config.loader import load_params

    config = load_params().simulation
    import numpy as np

    for pd_value in (0.0, 0.032, 0.25):
        samples = monte_carlo_scenario_pds(pd_value, config)
        band = run_monte_carlo_simulation(pd_value, config)
        recomputed = np.percentile(samples, [10, 50, 90], method="weibull")
        assert [float(v) for v in recomputed] == [band.p10, band.p50, band.p90]
        hist = distribution_histogram(samples, (band.p10, band.p50, band.p90))
        assert hist["bars"]
