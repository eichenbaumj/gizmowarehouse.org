"""Stage 01: PUMS person records for households with any noncitizen.

Inputs: ACS 2020-2024 5-year person zips. 41 states + DC are reused read-only
from the Medicaid pipeline's raw/pums; the rest are downloaded into raw/pums.
Output: output/pums/<ST>.parquet (one per state), PUMS_PERSON_COLS plus
  sample_year  (from SERIALNO), is_parent (own child under 19 in household).

Why whole households: the eligibility rule for non-expansion states needs to
know whether an adult lives with their own child under 19.
"""
from __future__ import annotations

import io
import sys
import zipfile

import numpy as np
import pandas as pd

import config as C
from lib.download import download, zip_ok

OUT = C.OUT / "pums"


def zip_for(abbr: str):
    name = f"csv_p{abbr.lower()}.zip"
    for d in (C.MEDICAID_PUMS, C.RAW_PUMS):
        p = d / name
        if p.exists() and zip_ok(p):
            return p
    return download(f"{C.PUMS_BASE_URL}/{name}", C.RAW_PUMS / name, expect_zip=True)


def read_state(fips: str, abbr: str) -> pd.DataFrame:
    zp = zip_for(abbr)
    with zipfile.ZipFile(zp) as z:
        csvs = [n for n in z.namelist() if n.endswith(".csv")]
        assert len(csvs) == 1, (zp, csvs)
        # Pass 1: households with any noncitizen.
        with z.open(csvs[0]) as f:
            ids = pd.read_csv(f, usecols=["SERIALNO", "CIT"], dtype={"SERIALNO": str, "CIT": "int8"})
        keep = set(ids.loc[ids.CIT == C.CIT_NONCITIZEN, "SERIALNO"])
        n_total = len(ids)
        del ids
        # Pass 2: all persons in those households, needed columns only.
        parts = []
        with z.open(csvs[0]) as f:
            for chunk in pd.read_csv(f, usecols=C.PUMS_PERSON_COLS, dtype={"SERIALNO": str, "PUMA": str},
                                     chunksize=400_000, low_memory=False):
                parts.append(chunk[chunk.SERIALNO.isin(keep)])
    df = pd.concat(parts, ignore_index=True)
    assert (df.STATE.astype(int) == int(fips)).all(), f"{abbr}: STATE mismatch"
    df["PUMA"] = df.PUMA.str.zfill(5)
    df["sample_year"] = df.SERIALNO.str[:4].astype("int16")
    assert set(df.sample_year.unique()) <= set(C.SAMPLE_YEARS), (abbr, df.sample_year.unique())
    yo = df.YOEP.dropna()
    bad = (df.YOEP.notna() & (df.YOEP > df.sample_year)).sum()
    assert bad == 0, f"{abbr}: {bad} records with YOEP after their sample year"

    # Parent flag: reference person / spouse / partner in a household with a
    # biological, adopted or stepchild under 19; or an adult son/daughter
    # (or in-law) in a household with a grandchild under 19.
    kid = df.RELSHIPP.isin(C.REL_CHILD) & (df.AGEP < 19)
    gkid = (df.RELSHIPP == C.REL_GRANDCHILD) & (df.AGEP < 19)
    hh_kid = df.SERIALNO.isin(set(df.loc[kid, "SERIALNO"]))
    hh_gkid = df.SERIALNO.isin(set(df.loc[gkid, "SERIALNO"]))
    adult = df.AGEP >= 19
    df["is_parent"] = (adult & ((df.RELSHIPP.isin(C.REL_PARENT_ROLES) & hh_kid)
                                | (df.RELSHIPP.isin(C.REL_CHILD_OR_INLAW) & hh_gkid))).astype("int8")

    for c in df.columns:
        if c in ("SERIALNO", "PUMA"):
            continue
        if c.startswith("PWGTP"):
            df[c] = df[c].astype("int32")
        elif df[c].isna().any():
            df[c] = df[c].astype("float32")
        else:
            df[c] = df[c].astype("int32")
    df.attrs["n_persons_state"] = n_total
    return df


def main(only: list[str] | None = None) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    download(C.PUMS_DICT_URL, C.RAW_DOCS / "PUMS_Data_Dictionary_2020-2024.csv")
    rows = []
    for fips, abbr in C.STATES.items():
        if only and abbr not in only:
            continue
        dest = OUT / f"{abbr}.parquet"
        if dest.exists():
            d = pd.read_parquet(dest, columns=["CIT", "PWGTP"])
            rows.append({"state": abbr, "persons_kept": len(d), "noncitizens": int((d.CIT == 5).sum()),
                         "weighted_noncitizens": int(d.PWGTP[d.CIT == 5].sum())})
            continue
        df = read_state(fips, abbr)
        df.to_parquet(dest, index=False)
        nc = df.CIT == C.CIT_NONCITIZEN
        rows.append({"state": abbr, "persons_kept": len(df), "noncitizens": int(nc.sum()),
                     "weighted_noncitizens": int(df.PWGTP[nc].sum())})
        print(f"  {abbr}: kept {len(df):,} persons ({nc.sum():,} noncitizens, "
              f"{df.PWGTP[nc].sum():,.0f} weighted)", flush=True)
    s = pd.DataFrame(rows)
    s.to_csv(C.OUT / "s01_pums_summary.csv", index=False)
    print(f"stage 01: {len(s)} states, {s.noncitizens.sum():,} noncitizen records, "
          f"{s.weighted_noncitizens.sum():,.0f} weighted noncitizens")


if __name__ == "__main__":
    main(sys.argv[1:] or None)
