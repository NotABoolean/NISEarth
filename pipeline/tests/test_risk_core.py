"""Unit tests for INFORM geometric risk invariants and Monte Carlo stability."""

import numpy as np
from nisearth.core.risk import (
    classify_risk,
    combine_weighted,
    compute_hazard,
    geometric_risk,
    monte_carlo_stability,
)


def test_geometric_risk_invariants_and_zero_absorbing() -> None:
    h = np.array([0.0, 0.8, 1.5, 0.5])
    e = np.array([0.9, 0.0, 1.0, 0.5])
    v = np.array([0.9, 0.9, 1.0, 0.5])
    r = geometric_risk(h, e, v)
    assert r[0] == 0.0
    assert r[1] == 0.0
    assert r[2] == 1.0
    assert abs(r[3] - 0.5) < 1e-9
    assert np.all((r >= 0.0) & (r <= 1.0))


def test_classify_risk_boundaries() -> None:
    vals = np.array([0.0, 0.199, 0.20, 0.35, 0.50, 0.65, 1.0])
    assert list(classify_risk(vals)) == [0, 0, 1, 2, 3, 4, 4]


def test_compute_hazard_edge_cap_and_monte_carlo_determinism() -> None:
    shape = (4, 4)
    f_both = np.zeros(shape)
    f_both[0, 0] = 1.0
    f_ref = np.zeros(shape)
    f_radar = np.zeros(shape)
    edge = np.zeros(shape)
    edge[1, 1] = 1.0  # purely outside footprint, inside edge buffer
    intensity = np.ones(shape)

    h, h_direct = compute_hazard(f_both, f_ref, f_radar, edge, intensity, w_ref=0.7, w_radar=0.5, w_edge=0.25)
    assert h_direct[1, 1] == 0.0
    assert abs(float(h[1, 1]) - 0.25) < 1e-9

    e_parts = {"population": np.full(shape, 0.6), "built": np.full(shape, 0.4)}
    v_parts = {"physical": np.full(shape, 0.8), "social": np.full(shape, 0.5)}
    ew = {"population": 0.7, "built": 0.3}
    vw = {"physical": 0.6, "social": 0.4}
    hw = {"w_ref_only": 0.7, "w_radar_only": 0.5, "w_edge": 0.25}
    base = classify_risk(geometric_risk(h, combine_weighted(e_parts, ew), combine_weighted(v_parts, vw)))
    pop = np.full(shape, 100.0)
    keep = h >= 0.02

    s1, p1 = monte_carlo_stability(
        f_both=f_both,
        f_ref=f_ref,
        f_radar=f_radar,
        edge=edge,
        intensity=intensity,
        e_parts=e_parts,
        v_parts=v_parts,
        hz_weights=hw,
        exposure_weights=ew,
        vulnerability_weights=vw,
        pop=pop,
        keep=keep,
        baseline_cls=base,
        runs=50,
        seed=42,
    )
    s2, p2 = monte_carlo_stability(
        f_both=f_both,
        f_ref=f_ref,
        f_radar=f_radar,
        edge=edge,
        intensity=intensity,
        e_parts=e_parts,
        v_parts=v_parts,
        hz_weights=hw,
        exposure_weights=ew,
        vulnerability_weights=vw,
        pop=pop,
        keep=keep,
        baseline_cls=base,
        runs=50,
        seed=42,
    )
    assert np.array_equal(s1, s2)
    assert p1 == p2
    assert np.all((s1 >= 0.0) & (s1 <= 1.0))
