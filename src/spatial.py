from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import shapely
from shapely import STRtree, points
from shapely.geometry import shape

EARTH_RADIUS_KM = 6371.0088

NUMBER_KEYS = ["area_numbe", "area_number", "area_num_1", "community_area", "area_num"]
NAME_KEYS = ["community", "community_name", "community_area_name", "name"]


def _pick(props: dict, keys: list[str]):
    lowered = {k.lower(): v for k, v in props.items()}
    for key in keys:
        if lowered.get(key) not in (None, ""):
            return lowered[key]
    raise KeyError(f"None of {keys} found in GeoJSON properties: {list(props)}")


def _area_sqkm(geom) -> float:
    lat0 = math.radians(geom.centroid.y)
    scale = np.array([EARTH_RADIUS_KM * math.cos(lat0), EARTH_RADIUS_KM])
    return shapely.transform(geom, lambda xy: np.radians(xy) * scale).area


def load_areas(geojson_path: Path) -> tuple[pd.DataFrame, list]:
    with open(geojson_path, encoding="utf-8") as fh:
        gj = json.load(fh)

    rows, geoms = [], []
    for feat in gj["features"]:
        props = feat.get("properties") or {}
        geom = shape(feat["geometry"])
        if not geom.is_valid:
            geom = geom.buffer(0)
        centroid = geom.representative_point() if not geom.contains(geom.centroid) else geom.centroid
        rows.append(
            {
                "area_number": int(float(_pick(props, NUMBER_KEYS))),
                "community_name": str(_pick(props, NAME_KEYS)).strip().title(),
                "area_sqkm": round(_area_sqkm(geom), 4),
                "centroid_lat": round(centroid.y, 6),
                "centroid_lon": round(centroid.x, 6),
            }
        )
        geoms.append(geom)

    areas = pd.DataFrame(rows)
    name_fixes = {"O'hare": "O'Hare", "Ohare": "O'Hare", "Mckinley Park": "McKinley Park"}
    areas["community_name"] = areas["community_name"].replace(name_fixes)
    return areas, geoms


def assign_points(lat: pd.Series, lon: pd.Series, areas: pd.DataFrame, geoms: list) -> pd.Series:
    result = pd.Series(np.nan, index=lat.index, dtype="float64")
    valid = lat.notna() & lon.notna()
    if not valid.any():
        return result
    pts = points(lon[valid].to_numpy(), lat[valid].to_numpy())
    tree = STRtree(geoms)
    pt_idx, geom_idx = tree.query(pts, predicate="intersects")
    # A point on a shared border may hit two polygons: Keep the first.
    first = pd.Series(geom_idx, index=pt_idx).groupby(level=0).first()
    numbers = areas["area_number"].to_numpy()[first.to_numpy()]
    result.loc[lat[valid].index[first.index.to_numpy()]] = numbers
    return result


def attach_areas(
    businesses: pd.DataFrame, stops: pd.DataFrame, boundaries_path: Path
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, list]:
    areas, geoms = load_areas(boundaries_path)
    valid_numbers = set(areas["area_number"])

    stops = stops.copy()
    stops["area_number"] = assign_points(stops["latitude"], stops["longitude"], areas, geoms)
    outside = stops["area_number"].isna().sum()
    stops = stops.dropna(subset=["area_number"])
    stops["area_number"] = stops["area_number"].astype(int)

    biz = businesses.copy()
    reported = biz["community_area"].where(biz["community_area"].isin(valid_numbers))
    from_geo = assign_points(biz["latitude"], biz["longitude"], areas, geoms)
    biz["area_number"] = reported.fillna(from_geo)
    unmatched = biz["area_number"].isna().sum()
    biz = biz.dropna(subset=["area_number"])
    biz["area_number"] = biz["area_number"].astype(int)

    biz = biz.drop(columns=["community_area_name"]).merge(
        areas[["area_number", "community_name"]], on="area_number", how="left"
    )

    print(
        f"[spatial] {len(areas)} zones | stops outside city dropped: {outside:,} | "
        f"businesses without a zone dropped: {unmatched:,}"
    )
    return biz, stops, areas, geoms