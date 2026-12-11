"""The Fay-Herriot estimator recovers known parameters on simulated data, and
shrinks noisy areas toward the synthetic prediction."""
import numpy as np

from lib import fh


def test_recovers_parameters():
    rng = np.random.default_rng(1)
    n = 3000
    X = np.column_stack([np.ones(n), rng.normal(size=n)])
    beta = np.array([0.3, 0.1])
    s2 = 0.004
    psi = rng.uniform(0.001, 0.02, n)
    y = X @ beta + rng.normal(0, np.sqrt(s2), n) + rng.normal(0, np.sqrt(psi))
    f = fh.fit(y, X, psi)
    assert abs(f.s2 - s2) / s2 < 0.25
    assert np.allclose(f.beta, beta, atol=0.01)
    assert np.all((f.gamma > 0) & (f.gamma < 1))
    # Noisier areas are shrunk more.
    assert np.corrcoef(psi, f.gamma)[0, 1] < -0.5


def test_unobserved_areas_get_synthetic():
    rng = np.random.default_rng(2)
    n = 500
    X = np.column_stack([np.ones(n), rng.normal(size=n)])
    psi = np.full(n, 0.01)
    y = X @ np.array([0.2, 0.05]) + rng.normal(0, 0.1, n)
    obs = np.ones(n, bool)
    obs[:20] = False
    f = fh.fit(y, X, psi, observed=obs)
    assert np.allclose(f.eblup[:20], f.synthetic[:20])
    assert np.allclose(f.g1[:20], f.s2)


def test_zero_variance_component_gives_synthetic():
    rng = np.random.default_rng(3)
    n = 400
    X = np.column_stack([np.ones(n), rng.normal(size=n)])
    psi = np.full(n, 0.05)
    y = X @ np.array([0.2, 0.05]) + rng.normal(0, np.sqrt(0.05), n)  # no area effect
    f = fh.fit(y, X, psi)
    assert f.s2 < 0.01
