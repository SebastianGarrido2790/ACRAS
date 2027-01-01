"""Phase 9 Stage 2 engine-floor falsification tests (ADR-038).

Governed falsifications:
- PD = 0.0 -> every scenario strictly positive with a micro-band at the
  epsilon scale (no all-zero collapse).
- PD = 1.0 -> symmetric ceiling (band just below 1.0).
- Non-degenerate PDs inside (eps, 1-eps) are bit-identical to the Stage 0
  regression pin (PD 0.032 @ seed 42).
- Stored-band recomputation from scenario samples matches the band.
"""

from __future__ import annotations

import numpy as np

from src.config.loader import load_params
from src.tier2_simulation.engine import (
    monte_carlo_scenario_pds,
    run_monte_carlo_simulation,
)


def test_zero_pd_floors_to_positive_micro_spread() -> None:
    config = load_params().simulation
    samples = monte_carlo_scenario_pds(0.0, config)
    band = run_monte_carlo_simulation(0.0, config)
    assert config.pd_floor == 1e-4
    assert int((samples > 0).sum()) == len(samples)
    assert 0.0 < band.p10 <= band.p50 <= band.p90 < 0.01
    recomputed = np.percentile(samples, [10, 50, 90], method="weibull")
    assert [float(v) for v in recomputed] == [band.p10, band.p50, band.p90]


def test_unit_pd_ceiling_is_symmetric() -> None:
    config = load_params().simulation
    band = run_monte_carlo_simulation(1.0, config)
    assert 0.99 < band.p10 <= band.p50 <= band.p90 <= 1.0


def test_nondegenerate_band_unchanged_from_stage0_pin() -> None:
    config = load_params().simulation
    band = run_monte_carlo_simulation(0.032, config)
    assert (round(band.p10, 6), round(band.p50, 6), round(band.p90, 6)) == (
        0.006882,
        0.022468,
        0.061888,
    )


def test_legacy_snapshot_without_floor_key_recomputes_degenerate_band() -> None:
    """Pre-Phase-9 snapshots (no pd_floor key) keep legacy chart semantics."""
    config = load_params().simulation.model_copy(update={"pd_floor": 0.0})
    samples = monte_carlo_scenario_pds(0.0, config)
    assert float(samples.max()) == 0.0
    # Defaulted validation: a snapshot dict without pd_floor still validates.
    dumped = load_params().simulation.model_dump()
    dumped.pop("pd_floor")
    from src.config.loader import SimulationConfig

    assert SimulationConfig.model_validate(dumped).pd_floor == 1e-4
