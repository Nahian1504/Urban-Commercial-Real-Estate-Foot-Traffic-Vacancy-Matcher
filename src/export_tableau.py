from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from shapely.geometry import mapping

SCORE_ROUNDING = {
    "area_sqkm": 3, "survival_rate": 4, "churn_rate": 4, "net_growth_rate": 4,
    "transit_access_index": 3, "competition_density": 3, "transit_norm": 4,
    "survival_norm": 4, "low_churn_norm": 4, "low_competition_norm": 4,
    "opportunity_score": 2, "avg_years_before_close": 2,
}

GEOJSON_FIELDS = [
    "area_number", "community_name", "area_sqkm", "opportunity_score", "opportunity_rank",
    "opportunity_tier", "low_sample", "transit_access_index", "survival_rate", "churn_rate",
    "net_growth_rate", "competition_density", "bus_stops", "rail_stations",
    "active_businesses", "active_food_bev", "openings_window", "closures_window",
    "cohort_size", "transit_norm", "survival_norm", "low_churn_norm", "low_competition_norm",
    "centroid_lat", "centroid_lon", "as_of_date",
]


def export(
    ranking: pd.DataFrame,
    stops: pd.DataFrame,
    areas: pd.DataFrame,
    geoms: list,
    out_dir: Path,
    as_of: str,
) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    scores = ranking.round(SCORE_ROUNDING).copy()
    scores["as_of_date"] = as_of
    scores["low_sample"] = scores["low_sample_flag"].map({1: "Low sample", 0: "Reliable"})

    paths = {
        "scores": out_dir / "community_area_scores.csv",
        "stops": out_dir / "transit_stops.csv",
        "geojson": out_dir / "community_areas_scored.geojson",
        "long": out_dir / "map_layers_long.csv",
    }
    scores.to_csv(paths["scores"], index=False)

    stops_out = stops.merge(
        scores[["area_number", "community_name", "opportunity_score", "opportunity_tier"]],
        on="area_number", how="left",
    )
    stops_out.to_csv(paths["stops"], index=False)

    by_number = scores.set_index("area_number")
    features = []
    for number, geom in zip(areas["area_number"], geoms, strict=True):
        row = by_number.loc[number]
        props = {"area_number": int(number)}
        for key in GEOJSON_FIELDS[1:]:
            value = row[key]
            props[key] = None if pd.isna(value) else (value.item() if hasattr(value, "item") else value)
        features.append({"type": "Feature", "properties": props, "geometry": mapping(geom)})
    with open(paths["geojson"], "w", encoding="utf-8") as fh:
        json.dump({"type": "FeatureCollection", "features": features}, fh)

    area_layer = pd.DataFrame(
        {
            "layer": "Neighborhood",
            "point_id": "A" + scores["area_number"].astype(str),
            "name": scores["community_name"],
            "area_number": scores["area_number"],
            "latitude": scores["centroid_lat"],
            "longitude": scores["centroid_lon"],
            "point_type": scores["opportunity_tier"],
            "opportunity_score": scores["opportunity_score"],
        }
    )
    stop_layer = pd.DataFrame(
        {
            "layer": "Transit",
            "point_id": "S" + stops_out["stop_id"].astype(str),
            "name": stops_out["stop_name"],
            "area_number": stops_out["area_number"],
            "latitude": stops_out["latitude"],
            "longitude": stops_out["longitude"],
            "point_type": stops_out["stop_type"],
            "opportunity_score": stops_out["opportunity_score"],
        }
    )
    pd.concat([area_layer, stop_layer], ignore_index=True).to_csv(paths["long"], index=False)

    print(f"[tableau] wrote {len(paths)} files to {out_dir}")
    return paths
