"""Person-level pieces of the allocation key: group membership, eligibility
weight, cohort reweighting. Pure functions on a PUMS person frame, so tests
can exercise them on hand-built rows.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import config as C


def assign_groups(df: pd.DataFrame) -> pd.Series:
    """Humanitarian group per person (first matching rule in config.GROUPS wins).

    A person belongs to group g if POBP is one of g's places of birth, or if
    POBP is one of g's listed third countries AND their first or second
    ancestry or their language marks them as g (e.g. born in Pakistan, Afghan
    ancestry or Dari speaker -> AFG). Everyone else is OTHER.
    """
    pob = df.POBP.fillna(-1).astype(int).to_numpy()
    a1 = df.ANC1P.fillna(-1).astype(int).to_numpy()
    a2 = df.ANC2P.fillna(-1).astype(int).to_numpy()
    lan = df.LANP.fillna(-1).astype(int).to_numpy()
    out = np.full(len(df), C.OTHER_GROUP, dtype=object)
    assigned = np.zeros(len(df), dtype=bool)
    # Pass 1: third-country rules (ancestry/language) for groups that have them.
    for g in C.GROUPS:
        tc = g.get("third_country_pobp")
        if not tc:
            continue
        marker = np.isin(a1, g.get("anc", [])) | np.isin(a2, g.get("anc", [])) | np.isin(lan, g.get("lanp", []))
        hit = ~assigned & np.isin(pob, tc) & marker
        out[hit] = g["id"]
        assigned |= hit
    # Pass 2: place of birth.
    for g in C.GROUPS:
        hit = ~assigned & np.isin(pob, g["pobp"])
        out[hit] = g["id"]
        assigned |= hit
    return pd.Series(out, index=df.index, name="group")


def eligibility_weight(df: pd.DataFrame, abbr: str, ichia_child: bool, ichia_preg: bool,
                       parent_limit_pct: float) -> np.ndarray:
    """Rule-based weight in {0, 1}: would this person have had federally funded
    Medicaid as a lawfully present humanitarian immigrant, and lost it?

    - Children under 19: 0 in ICHIA-children states (they keep federal
      funding), else 1.
    - Women who gave birth in the past 12 months (FER=1, the pregnancy proxy):
      0 in ICHIA-pregnancy states, else 1 (pregnancy pathway).
    - Adults 19-64: expansion states 1; Wisconsin 1 at or under 100% FPL;
      other non-expansion states 1 only for parents at or under the state's
      Section 1931 limit or people with a disability at or under 100% FPL.
    - 65 and older: 1 at or under 100% FPL (aged pathway), else 0.
    The POVPIP <= 200 screen is applied separately (key definition).
    """
    age = df.AGEP.to_numpy()
    pov = df.POVPIP.fillna(9999).to_numpy()
    fer = df.FER.fillna(0).to_numpy() == C.FER_GAVE_BIRTH
    dis = df.DIS.fillna(0).to_numpy() == C.DIS_WITH
    parent = df.is_parent.to_numpy() == 1
    w = np.zeros(len(df))
    child = age <= C.ICHIA_CHILD_MAX_AGE
    adult = (age >= 19) & (age <= 64)
    old = age >= 65
    w[child] = 0.0 if ichia_child else 1.0
    if abbr in C.NON_EXPANSION:
        if abbr == "WI":
            a_ok = pov <= C.WI_ADULT_LIMIT_PCT_FPL
        else:
            a_ok = (parent & (pov <= parent_limit_pct)) | (dis & (pov <= C.AGED_DISABLED_LIMIT_PCT_FPL))
        w[adult] = a_ok[adult].astype(float)
    else:
        w[adult] = 1.0
    w[old] = (pov[old] <= C.AGED_DISABLED_LIMIT_PCT_FPL).astype(float)
    # Pregnancy: overrides the adult rule for women 19+ who gave birth this
    # year (under-19s follow the child rule, which also covers pregnancy).
    preg = fer & (age >= 19)
    w[preg] = 0.0 if ichia_preg else 1.0
    return w


def cohort_factors(yoep: pd.Series) -> np.ndarray:
    """Vectorized config.cohort_factor; 1 for native-born (YOEP missing)."""
    y = yoep.fillna(0).astype(int).to_numpy()
    f = np.ones(len(y))
    for year in C.SAMPLE_YEARS:
        f[y == year] = C.cohort_factor(year)
    return f
