#!/usr/bin/env python3
"""Station table and tract table: where every Citi Bike station sits.

Stations come from the trip files themselves (median lat/lng of rides that
start there, most common name), NYC stations only (Jersey City/Hoboken are a
separate file series and are not in these zips).

Each station gets: borough, 2020 census tract (GEOID), the tract's ACS
2020-2024 median household income (B19013) and population (B01003), 2020 NTA,
distance to the nearest NYCHA building, distance to the nearest subway
station. Tracts get population, income, and whether any station sits within a
quarter mile of the tract's interior point (the "served" flag for the map).

Geometry inputs are fetched once into raw/geo/ from their public sources
(GEO_SOURCES: Census TIGER/Line, NYC Open Data, NY Open Data). Spatial joins use
`intersects` (LESSONS: `within` drops points on shared edges). Distances are
in feet in EPSG:2263 (NY State Plane Long Island).
"""
from __future__ import annotations

import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import duckdb
import geopandas as gpd
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
RAW = HERE / "raw"
GEO = RAW / "geo"
ACS_DIR = RAW / "acs"
OUT = HERE / "out"
DATA_ROOT = Path(os.environ.get("CITIBIKE_DATA", Path.home() / "Downloads" / "citibike"))
PARQ = DATA_ROOT / "parquet"

NYC_COUNTIES = {"005": "Bronx", "047": "Brooklyn", "061": "Manhattan", "081": "Queens", "085": "Staten Island"}
QUARTER_MILE_FT = 1320.0
ACS_YEAR = 2024  # 2020-2024 5-year, released Dec 2025

# Public sources, fetched once into raw/geo/ (gitignored). The first run used local copies of these same
# datasets; the borough file came from NYC Open Data tqmj-j8zm, since retired in favor of gthc-hcne.
GEO_SOURCES = {
    "tl_2020_36_tract.zip": "https://www2.census.gov/geo/tiger/TIGER2020/TRACT/tl_2020_36_tract.zip",
    "nta_boundaries_2020.geojson": "https://data.cityofnewyork.us/resource/9nt8-h7nd.geojson?$limit=1000",
    "nyc_boroughs.geojson": "https://data.cityofnewyork.us/resource/gthc-hcne.geojson?$limit=10",
    "nycha_addresses.csv": "https://data.cityofnewyork.us/resource/3ub5-4ph8.csv?$limit=10000",
    "mta_subway_stations.json": "https://data.ny.gov/resource/39hk-dx4f.json?$limit=1000",
}


def census_api_key() -> str:
    """CENSUS_API_KEY from env, else the repo's .env.local (anonymous ACS
    requests stopped working in July 2026)."""
    key = os.environ.get("CENSUS_API_KEY", "")
    env_file = REPO / ".env.local"
    if not key and env_file.exists():
        for line in env_file.read_text().splitlines():
            if line.startswith("CENSUS_API_KEY="):
                key = line.split("=", 1)[1].strip().strip('"')
    if not key:
        raise RuntimeError("CENSUS_API_KEY missing (env or .env.local)")
    return key


def copy_geo() -> None:
    GEO.mkdir(parents=True, exist_ok=True)
    for name, url in GEO_SOURCES.items():
        dest = GEO / name
        if not dest.exists():
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            dest.write_bytes(urllib.request.urlopen(req, timeout=300).read())


def fetch_acs() -> pd.DataFrame:
    ACS_DIR.mkdir(parents=True, exist_ok=True)
    cache = ACS_DIR / f"acs5_{ACS_YEAR}_nyc_tracts.csv"
    if cache.exists():
        return pd.read_csv(cache, dtype={"GEOID": str})
    # Confirm the variable labels before trusting the codes.
    meta = json.loads(urllib.request.urlopen(f"https://api.census.gov/data/{ACS_YEAR}/acs/acs5/variables.json", timeout=120).read())
    v = meta["variables"]
    assert "Median household income" in v["B19013_001E"]["concept"].title() or "MEDIAN HOUSEHOLD INCOME" in v["B19013_001E"]["concept"].upper(), v["B19013_001E"]
    assert v["B01003_001E"]["label"].startswith("Estimate!!Total"), v["B01003_001E"]
    rows = []
    for county in NYC_COUNTIES:
        q = urllib.parse.urlencode(
            {"get": "NAME,B19013_001E,B19013_001M,B01003_001E", "for": "tract:*", "in": f"state:36 county:{county}", "key": census_api_key()}
        )
        data = json.loads(urllib.request.urlopen(f"https://api.census.gov/data/{ACS_YEAR}/acs/acs5?{q}", timeout=120).read())
        hdr = data[0]
        rows += [dict(zip(hdr, r)) for r in data[1:]]
    df = pd.DataFrame(rows)
    df["GEOID"] = df["state"] + df["county"] + df["tract"]
    for c in ("B19013_001E", "B19013_001M", "B01003_001E"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    # ACS sentinels (-666666666 etc.) mean "not computed": no households, or too few.
    df.loc[df["B19013_001E"] < 0, "B19013_001E"] = np.nan
    df = df.rename(columns={"B19013_001E": "median_hh_income", "B19013_001M": "median_hh_income_moe", "B01003_001E": "population"})
    df = df[["GEOID", "NAME", "median_hh_income", "median_hh_income_moe", "population"]]
    df.to_csv(cache, index=False)
    return df


def station_points() -> gpd.GeoDataFrame:
    con = duckdb.connect()
    files = sorted(str(p) for p in PARQ.glob("*.parquet"))
    if not files:
        raise SystemExit("no parquet yet; run 02 first")
    df = con.execute(
        f"""
        WITH s AS (
          SELECT start_station_id AS station_id, start_station_name AS name, start_lat AS lat, start_lng AS lng
          FROM read_parquet({files!r})
          WHERE start_station_id IS NOT NULL AND start_lat IS NOT NULL
        )
        SELECT station_id,
               mode(name) AS name,
               median(lat) AS lat,
               median(lng) AS lng,
               count(*) AS starts
        FROM s GROUP BY station_id
        """
    ).fetchdf()
    return gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.lng, df.lat), crs=4326)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    copy_geo()
    acs = fetch_acs()

    tracts = gpd.read_file(f"zip://{GEO / 'tl_2020_36_tract.zip'}")
    tracts = tracts[tracts["COUNTYFP"].isin(NYC_COUNTIES)].copy()
    tracts = tracts[["GEOID", "COUNTYFP", "ALAND", "INTPTLAT", "INTPTLON", "geometry"]].merge(acs, on="GEOID", how="left").to_crs(4326)
    tracts["borough"] = tracts["COUNTYFP"].map(NYC_COUNTIES)
    ntas = gpd.read_file(GEO / "nta_boundaries_2020.geojson")[["nta2020", "ntaname", "boroname", "ntatype", "geometry"]]
    boros = gpd.read_file(GEO / "nyc_boroughs.geojson")
    boro_col = next(c for c in boros.columns if c.lower() in ("boro_name", "boroname"))
    boros = boros[[boro_col, "geometry"]].rename(columns={boro_col: "boro_name"})

    nycha = pd.read_csv(GEO / "nycha_addresses.csv")
    nycha.columns = [c.upper() for c in nycha.columns]  # the Open Data API returns lowercase names, the export uppercase
    nycha = nycha.dropna(subset=["LATITUDE", "LONGITUDE"])
    nycha = gpd.GeoDataFrame(nycha[["DEVELOPMENT"]], geometry=gpd.points_from_xy(nycha.LONGITUDE, nycha.LATITUDE), crs=4326)
    subway = pd.DataFrame(json.loads((GEO / "mta_subway_stations.json").read_text()))
    subway = gpd.GeoDataFrame(
        subway[["stop_name", "complex_id"]],
        geometry=gpd.points_from_xy(subway.gtfs_longitude.astype(float), subway.gtfs_latitude.astype(float)),
        crs=4326,
    )

    st = station_points()
    st = gpd.sjoin(st, boros, how="left", predicate="intersects").drop(columns="index_right")
    st = gpd.sjoin(st, tracts[["GEOID", "median_hh_income", "median_hh_income_moe", "population", "geometry"]], how="left", predicate="intersects").drop(columns="index_right")
    st = gpd.sjoin(st, ntas, how="left", predicate="intersects").drop(columns="index_right")
    st = st[~st.index.duplicated(keep="first")]

    # Test/demo docks (e.g. "LA Metro Demo 1") and anything off the NYC map are
    # dropped here and counted, so savings from their rides are reported, not lost.
    outside = st[st["boro_name"].isna()]
    if len(outside):
        print(f"dropping {len(outside)} station ids outside the NYC borough polygons ({int(outside.starts.sum()):,} starts):")
        print(outside[["station_id", "name", "lat", "lng", "starts"]].to_string(index=False))
    st = st[st["boro_name"].notna()].copy()

    ft = 2263
    st_ft = st.to_crs(ft)
    st["nycha_ft"] = gpd.sjoin_nearest(st_ft[["geometry"]], nycha.to_crs(ft), distance_col="d")["d"].groupby(level=0).min()
    st["subway_ft"] = gpd.sjoin_nearest(st_ft[["geometry"]], subway.to_crs(ft), distance_col="d")["d"].groupby(level=0).min()
    st["near_nycha"] = st["nycha_ft"] <= QUARTER_MILE_FT

    # Tracts: served if a station sits within a quarter mile of the interior point.
    tp = gpd.GeoDataFrame(
        tracts[["GEOID"]].copy(),
        geometry=gpd.points_from_xy(tracts.INTPTLON.astype(float), tracts.INTPTLAT.astype(float)),
        crs=4269,
    ).to_crs(ft)
    near = gpd.sjoin_nearest(tp, st_ft[["geometry"]], distance_col="d").groupby("GEOID")["d"].min()
    tracts["nearest_station_ft"] = tracts["GEOID"].map(near)
    tracts["served"] = tracts["nearest_station_ft"] <= QUARTER_MILE_FT
    tn = gpd.GeoDataFrame(tracts[["GEOID"]].copy(), geometry=tp.to_crs(4326).geometry.values, crs=4326)
    tracts["nta2020"] = tracts["GEOID"].map(gpd.sjoin(tn, ntas[["nta2020", "geometry"]], predicate="intersects").drop_duplicates("GEOID").set_index("GEOID")["nta2020"])

    st.drop(columns="geometry").to_parquet(OUT / "stations.parquet", index=False)
    tracts.drop(columns="geometry").to_parquet(OUT / "tracts.parquet", index=False)
    print(f"{len(st):,} stations; {st['GEOID'].notna().mean():.1%} matched to a tract; "
          f"{st['median_hh_income'].notna().mean():.1%} with tract income; {st['near_nycha'].mean():.1%} within a quarter mile of NYCHA")
    print(f"{len(tracts):,} tracts; served population share {tracts.loc[tracts.served, 'population'].sum() / tracts['population'].sum():.1%}")


if __name__ == "__main__":
    main()
