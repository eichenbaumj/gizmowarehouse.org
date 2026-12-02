#!/usr/bin/env python3
"""SVG map geometry: NYC neighborhoods (2020 NTAs) and Citi Bike stations.

Projected in EPSG:2263 (NY State Plane, feet), fitted into a VIEW_W x VIEW_H
viewBox, y flipped for SVG, simplified with shared borders intact
(shapely.coverage_simplify), same approach as the immigrant-coverage map.

Neighborhood income: each NTA's median household income is the
population-weighted median of its tracts' ACS 2020-2024 medians (tracts get
the NTA of their interior point). That is an approximation of a true
neighborhood median, documented as such. Non-residential NTAs (parks,
airports, cemeteries; ntatype != 0) get no income.

Writes out/geo.json (consumed by 07_export).
"""
from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from shapely import affinity

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw" / "geo"
OUT = HERE / "out"
VIEW_W, VIEW_H = 640, 640
PAD = 8


def to_path(geom, nd: int = 1) -> str:
    def ring(coords) -> str:
        pts, last = [], None
        for x, y in coords:
            p = (round(x, nd), round(y, nd))
            if p != last:
                pts.append(p)
                last = p
        return "M" + "L".join(f"{x:g},{y:g}" for x, y in pts) + "Z"

    polys = [geom] if geom.geom_type == "Polygon" else [g for g in getattr(geom, "geoms", []) if g.geom_type == "Polygon"]
    out = []
    for p in polys:
        if p.is_empty or p.area < 0.5:
            continue
        out.append(ring(p.exterior.coords))
        out.extend(ring(i.coords) for i in p.interiors if shapely.Polygon(i).area >= 0.5)
    return "".join(out)


def weighted_median(values: np.ndarray, weights: np.ndarray) -> float:
    m = ~np.isnan(values) & (weights > 0)
    if not m.any():
        return float("nan")
    v, w = values[m], weights[m]
    o = np.argsort(v)
    cw = np.cumsum(w[o])
    return float(v[o][np.searchsorted(cw, cw[-1] / 2)])


def main() -> None:
    ntas = gpd.read_file(RAW / "nta_boundaries_2020.geojson").to_crs(2263)
    tracts = pd.read_parquet(OUT / "tracts.parquet")
    stations = pd.read_parquet(OUT / "stations.parquet")

    inc = {}
    for nta, g in tracts.groupby("nta2020"):
        inc[nta] = {
            "income": weighted_median(g["median_hh_income"].to_numpy(float), g["population"].fillna(0).to_numpy(float)),
            "population": float(g["population"].fillna(0).sum()),
            "served_population": float(g.loc[g["served"], "population"].fillna(0).sum()),
        }
    ntas["income"] = ntas["nta2020"].map(lambda k: inc.get(k, {}).get("income", np.nan))
    ntas["population"] = ntas["nta2020"].map(lambda k: inc.get(k, {}).get("population", 0.0))
    ntas["served_population"] = ntas["nta2020"].map(lambda k: inc.get(k, {}).get("served_population", 0.0))
    ntas.loc[ntas["ntatype"].astype(str) != "0", "income"] = np.nan

    minx, miny, maxx, maxy = ntas.total_bounds
    s = min((VIEW_W - 2 * PAD) / (maxx - minx), (VIEW_H - 2 * PAD) / (maxy - miny))
    dx = (VIEW_W - (maxx - minx) * s) / 2
    dy = (VIEW_H - (maxy - miny) * s) / 2

    def fit(geom):
        geom = affinity.translate(geom, -minx, -miny)
        geom = affinity.scale(geom, s, -s, origin=(0, 0))
        return affinity.translate(geom, dx, VIEW_H - dy)

    ntas["geometry"] = ntas.geometry.apply(fit)
    ntas["geometry"] = shapely.coverage_simplify(shapely.make_valid(ntas.geometry.values), tolerance=0.35)
    boros = ntas.dissolve(by="boroname")

    st = gpd.GeoDataFrame(stations, geometry=gpd.points_from_xy(stations.lng, stations.lat), crs=4326).to_crs(2263)
    st["geometry"] = st.geometry.apply(fit)

    geo = {
        "viewBox": [0, 0, VIEW_W, VIEW_H],
        "boroughs": [{"name": b, "d": to_path(r.geometry, 1)} for b, r in boros.iterrows()],
        "ntas": [
            {
                "id": r.nta2020,
                "name": r.ntaname,
                "borough": r.boroname,
                "residential": str(r.ntatype) == "0",
                "income": None if np.isnan(r.income) else round(r.income),
                "population": round(r.population),
                "servedPopulation": round(r.served_population),
                "d": to_path(r.geometry, 1),
            }
            for r in ntas.itertuples()
        ],
        "stationXY": {r.station_id: [round(r.geometry.x, 1), round(r.geometry.y, 1)] for r in st.itertuples()},
    }
    (OUT / "geo.json").write_text(json.dumps(geo, separators=(",", ":")) + "\n")
    print(f"wrote out/geo.json: {len(geo['ntas'])} NTAs, {len(geo['stationXY'])} stations, {(OUT / 'geo.json').stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
