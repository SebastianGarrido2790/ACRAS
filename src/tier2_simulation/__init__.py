"""Tier 2 simulation package.

This package contains the analytical benchmark and downstream Monte Carlo engine used
for P10/P50/P90 default-probability validation.
"""

from src.tier2_simulation.benchmark import (
    vasicek_cdf,
    vasicek_pdf,
    vasicek_quantile,
    verify_simulation_benchmark,
)
from src.tier2_simulation.engine import SimulationConfigError, run_monte_carlo_simulation
from src.tier2_simulation.ratios import compute_financial_ratios
from src.tier2_simulation.service import (
    InvalidTier1InputError,
    Tier2SimulationService,
    run_simulation_pipeline,
    run_v2_simulation_pipeline,
)

__all__ = [
    "InvalidTier1InputError",
    "SimulationConfigError",
    "Tier2SimulationService",
    "compute_financial_ratios",
    "run_monte_carlo_simulation",
    "run_simulation_pipeline",
    "run_v2_simulation_pipeline",
    "vasicek_cdf",
    "vasicek_pdf",
    "vasicek_quantile",
    "verify_simulation_benchmark",
]
