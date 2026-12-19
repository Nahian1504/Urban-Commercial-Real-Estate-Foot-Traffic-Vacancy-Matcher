from __future__ import annotations

import argparse
import re
import sqlite3
from pathlib import Path

import pandas as pd

from src import config

MODEL_SCRIPTS = [
    "02_business_survival.sql",
    "03_transit_density.sql",
    "04_opportunity_ranking.sql",
]

BUSINESS_COLUMNS = [
    "business_key", "business_name", "address_clean", "zip_code", "area_number",
    "community_name", "segment", "opened_date", "closed_date", "is_active",
    "opened_in_window", "closed_in_window", "cohort_eligible", "survived_n_years",
    "years_operating", "latitude", "longitude",
]
STOP_COLUMNS = ["stop_id", "stop_name", "stop_type", "area_number", "latitude", "longitude"]
AREA_COLUMNS = ["area_number", "community_name", "area_sqkm", "centroid_lat", "centroid_lon"]


def _insert(conn: sqlite3.Connection, table: str, df: pd.DataFrame, columns: list[str]) -> None:
    data = df[columns].copy()
    for col in data.columns:
        if pd.api.types.is_datetime64_any_dtype(data[col]):
            data[col] = data[col].dt.strftime("%Y-%m-%d")
    data = data.astype(object).where(data.notna(), None)
    placeholders = ", ".join("?" for _ in columns)
    conn.executemany(
        f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})",
        data.itertuples(index=False, name=None),
    )


def build(
    db_path: Path,
    areas: pd.DataFrame,
    businesses: pd.DataFrame,
    stops: pd.DataFrame,
    sql_dir: Path = config.SQL_DIR,
) -> pd.DataFrame:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    with sqlite3.connect(db_path) as conn:
        conn.executescript((sql_dir / "01_schema.sql").read_text())
        _insert(conn, "community_areas", areas, AREA_COLUMNS)
        _insert(conn, "businesses", businesses, BUSINESS_COLUMNS)
        _insert(conn, "transit_stops", stops, STOP_COLUMNS)
        conn.executemany(
            "INSERT INTO model_params (name, value) VALUES (?, ?)",
            list(config.model_params().items()),
        )
        for script in MODEL_SCRIPTS:
            conn.executescript((sql_dir / script).read_text())
        conn.commit()
        ranking = pd.read_sql_query(
            "SELECT * FROM location_opportunity ORDER BY opportunity_rank, community_name", conn
        )

    print(f"[sql] built {db_path.name}: {len(ranking)} neighborhoods ranked")
    return ranking


def split_named_queries(sql_text: str) -> dict[str, str]:
    parts = re.split(r"^--\s*@query\s+(\S+)\s*$", sql_text, flags=re.MULTILINE)
    return {name: body.strip().rstrip(";") for name, body in zip(parts[1::2], parts[2::2], strict=True)}


def run_named_queries(db_path: Path, sql_file: Path) -> dict[str, pd.DataFrame]:
    queries = split_named_queries(Path(sql_file).read_text())
    with sqlite3.connect(db_path) as conn:
        return {name: pd.read_sql_query(q, conn) for name, q in queries.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run analysis SQL against the built database")
    parser.add_argument("--db", type=Path, default=config.OUTPUTS_DIR / "chicago" / "processed" / "location_matcher.db")
    parser.add_argument("--query", type=Path, default=config.SQL_DIR / "05_analysis_queries.sql")
    args = parser.parse_args()
    pd.set_option("display.width", 160)
    for name, df in run_named_queries(args.db, args.query).items():
        print(f"\n=== {name} ===")
        print(df.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
