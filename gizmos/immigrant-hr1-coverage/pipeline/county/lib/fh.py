"""Fay-Herriot area-level model: REML fit, EBLUP, and prediction-error terms.

  y_i = x_i' beta + v_i + e_i,  v_i ~ N(0, s2),  e_i ~ N(0, psi_i) with psi known.
EBLUP: theta_i = x_i' beta + gamma_i (y_i - x_i' beta), gamma_i = s2 / (s2 + psi_i).
Leading MSE term g1_i = gamma_i psi_i (Prasad-Rao), which tends to s2 for
areas with no sample (psi -> infinity, gamma -> 0).
Areas with observed=False contribute nothing to the fit and get the
synthetic prediction x_i' beta.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize_scalar


@dataclass
class FHFit:
    beta: np.ndarray
    s2: float
    gamma: np.ndarray
    eblup: np.ndarray
    synthetic: np.ndarray
    g1: np.ndarray


def _gls(y, X, d):
    Vi = 1.0 / d
    XtVX = X.T @ (X * Vi[:, None])
    XtVy = X.T @ (y * Vi)
    beta = np.linalg.lstsq(XtVX, XtVy, rcond=None)[0]
    return beta, XtVX


def _neg_reml(s2, y, X, psi):
    d = s2 + psi
    beta, XtVX = _gls(y, X, d)
    r = y - X @ beta
    # log|X'V^-1 X| via Cholesky (slogdet overflowed for tiny psi).
    L = np.linalg.cholesky(XtVX)
    logdet_xvx = 2.0 * np.log(np.diag(L)).sum()
    val = 0.5 * (np.log(d).sum() + logdet_xvx + (r * r / d).sum())
    if not np.isfinite(val):
        raise FloatingPointError("non-finite REML objective")
    return val


def drop_empty_columns(X: np.ndarray, observed: np.ndarray) -> np.ndarray:
    """Columns (e.g. a state dummy) with no observed area cannot be estimated."""
    keep = np.abs(X[observed]).sum(axis=0) > 0
    return keep


def fit(y, X, psi, observed=None, s2_max=None) -> FHFit:
    y = np.asarray(y, float)
    X = np.asarray(X, float)
    psi = np.asarray(psi, float)
    obs = np.ones(len(y), bool) if observed is None else np.asarray(observed, bool)
    keep = drop_empty_columns(X, obs)
    Xo = X[obs][:, keep]
    yo, po = y[obs], psi[obs]
    hi = s2_max if s2_max is not None else max(1e-8, 10 * np.var(yo))
    res = minimize_scalar(_neg_reml, bounds=(0.0, hi), args=(yo, Xo, po), method="bounded",
                          options={"xatol": 1e-12})
    s2 = float(res.x)
    # Boundary check: compare with s2 = 0 explicitly.
    if _neg_reml(0.0, yo, Xo, po) <= res.fun:
        s2 = 0.0
    beta_k, _ = _gls(yo, Xo, s2 + po)
    beta = np.zeros(X.shape[1])
    beta[keep] = beta_k
    return predict(y, X, psi, obs, beta, s2)


def predict(y, X, psi, obs, beta, s2) -> FHFit:
    syn = X @ beta
    gamma = np.where(obs, s2 / (s2 + psi), 0.0) if s2 > 0 else np.zeros(len(y))
    yy = np.where(obs, y, syn)
    eblup = syn + gamma * (yy - syn)
    g1 = np.where(obs, gamma * psi, s2)
    return FHFit(beta=beta, s2=s2, gamma=gamma, eblup=eblup, synthetic=syn, g1=g1)


def refit_beta(y, X, psi, obs, s2) -> np.ndarray:
    keep = drop_empty_columns(X, obs)
    beta_k, _ = _gls(y[obs], X[obs][:, keep], s2 + psi[obs])
    beta = np.zeros(X.shape[1])
    beta[keep] = beta_k
    return beta
