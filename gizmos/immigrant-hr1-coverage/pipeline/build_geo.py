"""Map geometry for the SVG map.

SVG version: states projected to an Albers USA layout with Alaska and
Hawaii insets, simplified with shared borders kept intact (shapely.coverage_simplify), written as SVG path strings
in a 975 x 610 viewBox. Each state also keeps a lon/lat label point.

Reads  gizmos/medicaid-work-requirements/pipeline/raw/cb_2024_states.geojson (Census cartographic boundaries, 1:500k)
Writes public/data/immigrant-hr1-coverage/geo-states.json
"""
from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import shapely
from shapely import affinity

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SRC = REPO / "gizmos" / "medicaid-work-requirements" / "pipeline" / "raw" / "cb_2024_states.geojson"
OUT = REPO / "public" / "data" / "immigrant-hr1-coverage" / "geo-states.json"
COUNTIES_SRC = REPO / "gizmos" / "medicaid-work-requirements" / "pipeline" / "raw" / "cb_2024_counties.geojson"

VIEW_W, VIEW_H = 975, 610
KEEP = {f"{i:02d}" for i in range(1, 57)} - {"03", "07", "14", "43", "52"}  # 50 states + DC, no territories


def to_path(geom, round_to: float = 0.1) -> str:
    def ring(coords) -> str:
        pts = [(round(x / round_to) * round_to, round(y / round_to) * round_to) for x, y in coords]
        out, last = [], None
        for p in pts:
            if p != last:
                out.append(p)
                last = p
        return "M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in out) + "Z"

    polys = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
    parts = []
    for p in polys:
        if p.is_empty:
            continue
        parts.append(ring(p.exterior.coords))
        parts.extend(ring(i.coords) for i in p.interiors)
    return "".join(parts)


def main() -> None:
    g = gpd.read_file(SRC)
    g = g[g["STATEFP"].isin(KEEP)].copy()
    assert len(g) == 51, len(g)

    # Lon/lat label points (representative point, so it falls inside the state).
    ll = {r.STUSPS: r.geometry.representative_point() for r in g.itertuples()}

    lower = g[~g["STUSPS"].isin(["AK", "HI"])].to_crs("EPSG:5070")
    ak = g[g["STUSPS"] == "AK"].to_crs("EPSG:3338")
    hi = g[g["STUSPS"] == "HI"].to_crs("ESRI:102007")

    # Clip Alaska's far Aleutians that cross the antimeridian so the inset stays compact.
    ak["geometry"] = ak.geometry.apply(lambda geom: geom.intersection(shapely.box(-2_300_000, 300_000, 1_600_000, 2_500_000)))

    # Fit the lower 48 into the frame, then place insets bottom-left, as a familiar Albers USA layout does.
    minx, miny, maxx, maxy = lower.total_bounds
    s = min((VIEW_W - 20) / (maxx - minx), (VIEW_H - 20) / (maxy - miny))

    def fit(geom, scale, dx, dy, ox, oy):
        geom = affinity.translate(geom, -ox, -oy)
        geom = affinity.scale(geom, scale, -scale, origin=(0, 0))  # flip y for SVG
        return affinity.translate(geom, dx, dy)

    lower["geometry"] = lower.geometry.apply(lambda geo: fit(geo, s, 10, VIEW_H - 10, minx, miny))
    frame = {"s": s, "minx": minx, "miny": miny}
    aminx, aminy, amaxx, amaxy = ak.total_bounds
    s_ak = s * 0.35
    ak["geometry"] = ak.geometry.apply(lambda geo: fit(geo, s_ak, 20, VIEW_H - 15, aminx, aminy))
    frame.update(s_ak=s_ak, aminx=aminx, aminy=aminy)
    hminx, hminy, hmaxx, hmaxy = hi.total_bounds
    s_hi = s * 1.0
    hi["geometry"] = hi.geometry.apply(lambda geo: fit(geo, s_hi, 250, VIEW_H - 15, hminx, hminy))
    frame.update(s_hi=s_hi, hminx=hminx, hminy=hminy)

    # Each piece is now in screen units; drop the source CRSs so they can be stacked.
    allg = gpd.GeoDataFrame(pd_concat([f.set_crs(None, allow_override=True) for f in (lower, ak, hi)]))
    # Topology-preserving simplification: neighbors keep one shared edge, so borders don't gap or overlap.
    simplified = shapely.coverage_simplify(shapely.make_valid(allg.geometry.values), tolerance=0.6)
    allg["geometry"] = simplified

    states = []
    for r in allg.itertuples():
        rp = r.geometry.representative_point()
        # Visual center for circles: the centroid unless it falls outside the shape (Florida, Michigan, Louisiana).
        c = r.geometry.centroid
        pt = c if r.geometry.contains(c) else rp
        states.append({
            "abbr": r.STUSPS,
            "fips": r.STATEFP,
            "d": to_path(r.geometry),
            "cx": round(pt.x, 1),
            "cy": round(pt.y, 1),
            "lon": round(ll[r.STUSPS].x, 3),
            "lat": round(ll[r.STUSPS].y, 3),
        })
    states.sort(key=lambda x: x["fips"])
    OUT.write_text(json.dumps({"version": 1, "viewBox": [0, 0, VIEW_W, VIEW_H], "states": states}, separators=(",", ":")) + "\n")
    print(f"wrote {OUT.relative_to(REPO)}: {len(states)} states, {OUT.stat().st_size / 1024:.0f} KB")


def pd_concat(frames):
    import pandas as pd

    return pd.concat(frames, ignore_index=True)


if __name__ == "__main__":
    main()
