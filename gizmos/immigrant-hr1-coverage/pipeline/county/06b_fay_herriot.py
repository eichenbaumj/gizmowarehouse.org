"""Stage 06b: Fay-Herriot smoothing at the PUMA level, then split to counties.

Per specification:
  rate theta_p = key mass / base (noncitizens; foreign-born for refugee_only),
  both from PUMS, so their sampling errors partly cancel.
  z_p = arcsin(sqrt(theta_p)) (variance-stabilizing).
  Sampling variance psi_p: the 80 replicate weights give
  v_p = 4/80 * sum_r (z_r - z)^2. Single-PUMA replicate variances are noisy
  and are 0 where no sampled person carries key mass, so psi is smoothed with
  a generalized variance function psi_p = kappa / n_p (n_p = base respondents),
  kappa = median(v_p * n_p) over PUMAs with positive direct estimates.
  Covariates: state fixed effects; x_syn = arcsin sqrt(synthetic rate), the
  synthetic rate being PUMA B05006 place-of-birth counts x national key mass
  per foreign-born person from each place; x_rec = arcsin sqrt(share of
  noncitizens who entered 2010 or later, B05005).
  EBLUP back-transformed (sin^2) and multiplied by the published PUMA base
  (B05005 / B05006 PUMA tables), then split to counties (stage 06 factors).

Draws (band specs): for replicate r, beta is re-fit with s2 and psi fixed,
EBLUP_r = x beta_r + gamma (z_r - x beta_r), and
  draw_r = EBLUP + 2 (EBLUP_r - EBLUP) + e_r,  e_r ~ N(0, g1 - gamma^2 psi)
The factor 2 turns a replicate deviation into a draw with the estimate's
sampling variance (4/80 sum of squares); e_r adds the prediction error the
replicates cannot see (g1 = gamma psi, which is s2 for unsampled PUMAs).

Outputs: output/county_draws.parquet (spec, draw, fips, value; draw 0 = central),
output/puma_fh.parquet (per spec x PUMA diagnostics), output/fh_fit.csv.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import config as C
from lib import fh

NC_COLS = ["B05005_006E", "B05005_011E", "B05005_016E", "B05005_021E"]
FB_COLS = ["B05005_004E", "B05005_009E", "B05005_014E", "B05005_019E"]
DRAW_SPECS = C.BAND_SPECS
CENTRAL_ONLY = C.SENSITIVITY_SPECS + ["refugee_only"]


def published_bases() -> pd.DataFrame:
    p = pd.read_parquet(C.RAW_ACS / "B05005_puma.parquet")
    p["state"] = p.state.map(C.STATES)
    p["nc_pub"] = p[NC_COLS].sum(axis=1)
    p["fb_pub"] = p[FB_COLS].sum(axis=1)
    p["recent_share"] = np.where(p.nc_pub > 0, p.B05005_006E / p.nc_pub, 0.0)
    return p[["state", "puma", "nc_pub", "fb_pub", "recent_share"]]


def synthetic_mass(spec: str, b06: pd.DataFrame, gm: pd.DataFrame) -> pd.Series:
    nat_mass = gm[gm.spec == spec].groupby("group").value.sum()
    total_mass = nat_mass.sum()
    fb_total = b06.B05006_001E.sum()
    mapped_mass, mapped_fb = 0.0, 0.0
    syn = np.zeros(len(b06))
    other_fb = b06.B05006_001E.to_numpy(dtype=float).copy()
    for g, leaves in C.B05006_LEAVES.items():
        cols = list(leaves)
        fb_g = b06[cols].sum(axis=1).to_numpy(dtype=float)
        nat_fb = fb_g.sum()
        m = float(nat_mass.get(g, 0.0))
        if nat_fb > 0:
            syn += fb_g * (m / nat_fb)
            mapped_mass += m
            mapped_fb += nat_fb
            other_fb -= fb_g
    other_rate = (total_mass - mapped_mass) / (fb_total - mapped_fb)
    syn += np.clip(other_fb, 0, None) * other_rate
    return pd.Series(syn, index=b06.index)


def asin_sqrt(x):
    return np.arcsin(np.sqrt(np.clip(x, 0.0, 1.0)))


def run_spec(spec, key, base, pub, b06, gm, factors, rng, fit_rows, puma_rows):
    k = key[key.spec == spec].pivot_table(index=["state", "puma"], columns="rep", values="value", fill_value=0.0)
    bname = "fb" if spec == "refugee_only" else "nc"
    b = base[base.spec == bname].pivot_table(index=["state", "puma"], columns="rep", values="value", fill_value=0.0)
    n = base[(base.spec == f"n_{bname}") & (base.rep == 0)].set_index(["state", "puma"]).value
    idx = pub.set_index(["state", "puma"]).index
    k = k.reindex(idx, fill_value=0.0)
    b = b.reindex(idx, fill_value=0.0)
    n = n.reindex(idx, fill_value=0.0).to_numpy()
    reps = list(range(1, C.N_REPLICATES + 1))
    with np.errstate(divide="ignore", invalid="ignore"):
        theta = np.where(b[0] > 0, k[0] / b[0], 0.0)
        theta_r = np.where(b[reps].to_numpy() > 0, k[reps].to_numpy() / b[reps].to_numpy(), 0.0)
    z = asin_sqrt(theta)
    z_r = asin_sqrt(theta_r)
    obs = n >= C.FH_MIN_N
    v = (4.0 / C.N_REPLICATES) * ((z_r - z[:, None]) ** 2).sum(axis=1)
    ok = obs & (theta > 0) & (v > 0)
    # Variance function. For a sparse weighted rate, Var(arcsin sqrt(theta)) is
    # about deff * q / (4 n), q = sum(w m^2) / sum(w m), the mean contribution
    # per unit of key mass (it is large where a few heavily weighted people,
    # e.g. 2024 entrants with cohort factor 10, carry the mass). Two versions:
    # q per PUMA (zero-mass PUMAs take their state's q) and q pooled by state.
    # kappa = median(v n / q); the version whose fitted psi tracks the
    # replicate variances better (log correlation) is used. Both are reported.
    sq = key[(key.spec == f"{spec}__sq")].set_index(["state", "puma"]).value.reindex(idx, fill_value=0.0).to_numpy()
    mass = k[0].to_numpy()
    st_arr = np.array([s for s, _ in idx])
    q_state = pd.Series(sq).groupby(st_arr).sum() / pd.Series(mass).groupby(st_arr).sum()
    q_state = q_state.fillna(np.nansum(sq) / np.nansum(mass))
    qs = q_state.reindex(st_arr).to_numpy()
    qp = np.where(mass > 0, sq / np.where(mass > 0, mass, 1), qs)
    gvf = {}
    for label, q in (("q_puma", qp), ("q_state", qs)):
        kap = float(np.median(v[ok] * n[ok] / q[ok]))
        fitted = kap * q / np.maximum(n, 1)
        gvf[label] = (kap, float(np.corrcoef(np.log(v[ok]), np.log(fitted[ok]))[0, 1]), fitted)
    choice = max(gvf, key=lambda kk: gvf[kk][1])
    kappa, gvf_corr, fitted = gvf[choice]
    psi = np.where(obs, fitted, np.inf)

    pub_base = (pub.fb_pub if bname == "fb" else pub.nc_pub).to_numpy(dtype=float)
    syn = synthetic_mass(spec, b06, gm).to_numpy()
    with np.errstate(divide="ignore", invalid="ignore"):
        x_syn = asin_sqrt(np.where(pub_base > 0, syn / pub_base, 0.0))
    x_rec = asin_sqrt(pub.recent_share.to_numpy())
    states = pub.state.to_numpy()
    sd = pd.get_dummies(states).to_numpy(dtype=float)
    X = np.column_stack([sd, x_syn, x_rec])
    psi_fit = np.where(obs, psi, 1.0)
    f = fh.fit(z, X, psi_fit, observed=obs)
    fit_rows.append(dict(spec=spec, s2=f.s2, kappa=kappa, gvf_log_corr=gvf_corr, gvf_choice=choice,
                         gvf_log_corr_q_puma=gvf["q_puma"][1], gvf_log_corr_q_state=gvf["q_state"][1],
                         gvf_log_corr_n_only=float(np.corrcoef(np.log(v[ok]), np.log(1 / n[ok]))[0, 1]),
                         beta_syn=f.beta[-2], beta_rec=f.beta[-1], n_pumas=len(z),
                         n_observed=int(obs.sum()), mean_gamma=float(f.gamma[obs].mean()),
                         corr_direct_synthetic=float(np.corrcoef(z[obs], f.synthetic[obs])[0, 1])))

    def to_county(zz):
        mass = np.sin(np.clip(zz, 0, np.pi / 2)) ** 2 * pub_base
        pm = pd.DataFrame({"state": states, "puma": pub.puma.to_numpy(), "m": mass})
        j = factors.merge(pm, on=["state", "puma"], how="left")
        assert j.m.notna().all(), "PUMA in factors without an estimate"
        return (j.m * j.factor).groupby(j.fips).sum()

    draws = [to_county(f.eblup).rename(0)]
    puma_rows.append(pd.DataFrame({"spec": spec, "state": states, "puma": pub.puma.to_numpy(), "n": n,
                                   "direct_rate": theta, "z_direct": z, "psi": np.where(obs, psi, np.nan),
                                   "gamma": f.gamma, "z_synthetic": f.synthetic, "z_eblup": f.eblup,
                                   "mass_direct": k[0].to_numpy(),
                                   "mass_eblup": np.sin(np.clip(f.eblup, 0, np.pi / 2)) ** 2 * pub_base}))
    if spec in DRAW_SPECS:
        extra_sd = np.sqrt(np.clip(f.g1 - f.gamma ** 2 * np.where(obs, psi, 0.0), 0, None))
        for i, r in enumerate(reps):
            zr = np.where(obs, z_r[:, i], 0.0)
            beta_r = fh.refit_beta(zr, X, psi_fit, obs, f.s2)
            e_r = fh.predict(zr, X, psi_fit, obs, beta_r, f.s2).eblup
            d = f.eblup + C.REPLICATE_SCALE * (e_r - f.eblup) + rng.normal(0, 1, len(z)) * extra_sd
            draws.append(to_county(d).rename(r))
    out = pd.concat(draws, axis=1)
    out.columns.name = "draw"
    return out.stack().rename("value").reset_index().assign(spec=spec)


def main() -> None:
    key = pd.read_parquet(C.OUT / "puma_key.parquet")
    base = pd.read_parquet(C.OUT / "puma_base.parquet")
    gm = pd.read_csv(C.OUT / "group_mass.csv")
    pub = published_bases()
    b06 = pd.read_parquet(C.RAW_ACS / "B05006_puma.parquet")
    b06["state"] = b06.state.map(C.STATES)
    b06 = b06.set_index(["state", "puma"]).reindex(pub.set_index(["state", "puma"]).index).reset_index()
    assert b06.B05006_001E.notna().all()
    factors = pd.read_csv(C.OUT / "puma_county_factors.csv", dtype={"fips": str, "puma": str})
    rng = np.random.default_rng(C.RANDOM_SEED)
    fit_rows, puma_rows, parts = [], [], []
    for spec in DRAW_SPECS + CENTRAL_ONLY:
        parts.append(run_spec(spec, key, base, pub, b06, gm, factors, rng, fit_rows, puma_rows))
        print(f"  {spec}: done", flush=True)
    draws = pd.concat(parts, ignore_index=True)
    draws.to_parquet(C.OUT / "county_draws.parquet", index=False)
    pd.concat(puma_rows).to_parquet(C.OUT / "puma_fh.parquet", index=False)
    fits = pd.DataFrame(fit_rows)
    fits.to_csv(C.OUT / "fh_fit.csv", index=False)
    print("stage 06b:")
    print(fits.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
