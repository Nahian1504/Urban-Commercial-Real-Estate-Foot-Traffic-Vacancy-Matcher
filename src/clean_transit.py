"""GTFS `location_type`: 0 (or blank) = stop / platform, 1 = station, 2 = entrance, 3 = generic node, 4 = boarding area.
For CTA:
  * bus stops -> location_type 0 with no parent_station
  * 'L' rail stations  -> location_type 1 (parent stations)
  * rail platforms -> location_type 0 WITH a parent_station (dropped so a station with 2 platforms is not counted 3 times)
"""

from __future__ import annotations

import zipfile
from pathlib import Path

import pandas as pd


def read_stops(path: Path) -> pd.DataFrame:
    path = Path(path)
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as zf:
            with zf.open("stops.txt") as fh:
                return pd.read_csv(fh, dtype=str)
    if path.is_dir():
        path = path / "stops.txt"
    return pd.read_csv(path, dtype=str)


def classify_stops(stops: pd.DataFrame) -> pd.DataFrame:
    df = stops.copy()
    df.columns = [c.strip().lower() for c in df.columns]
    for col in ["location_type", "parent_station"]:
        if col not in df.columns:
            df[col] = ""
    df["location_type"] = df["location_type"].fillna("0").str.strip().replace("", "0")
    has_parent = df["parent_station"].fillna("").str.strip() != ""

    df["stop_type"] = None
    df.loc[df["location_type"] == "1", "stop_type"] = "Rail Station"
    df.loc[(df["location_type"] == "0") & ~has_parent, "stop_type"] = "Bus Stop"
    df = df[df["stop_type"].notna()].copy()

    df["stop_lat"] = pd.to_numeric(df["stop_lat"], errors="coerce")
    df["stop_lon"] = pd.to_numeric(df["stop_lon"], errors="coerce")
    df = df.dropna(subset=["stop_lat", "stop_lon"])
    df["stop_name"] = df["stop_name"].fillna("").str.strip()

    out = df.rename(columns={"stop_lat": "latitude", "stop_lon": "longitude"})[
        ["stop_id", "stop_name", "stop_type", "latitude", "longitude"]
    ]
    return out.drop_duplicates(subset=["stop_id"]).reset_index(drop=True)


def run(stops_path: Path) -> pd.DataFrame:
    stops = classify_stops(read_stops(stops_path))
    counts = stops["stop_type"].value_counts().to_dict()
    print(f"[transit] {len(stops):,} stops kept {counts}")
    return stops
