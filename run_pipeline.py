from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src import (
    build_database,
    clean_licenses,
    clean_transit,
    config,
    export_excel,
    export_tableau,
    spatial,
)


def run(
    licenses: Path,
    stops: Path,
    boundaries: Path,
    out_dir: Path,
    as_of: str | None = None,
    sample: bool = False,
) -> dict:
    for p in (licenses, stops, boundaries):
        if not Path(p).exists():
            sys.exit(
                f"Missing input file: {p}\n"
                "Run `python -m src.download_data` first, or use `--sample` for demo data."
            )

    print("=" * 72)
    print("Pandas cleaning")
    businesses = clean_licenses.run(licenses, as_of)
    as_of_date = businesses["as_of_date"].iat[0]
    transit = clean_transit.run(stops)
    businesses, transit, areas, geoms = spatial.attach_areas(businesses, transit, boundaries)

    processed = out_dir / "processed"
    processed.mkdir(parents=True, exist_ok=True)
    businesses.to_csv(processed / "businesses_clean.csv", index=False)
    transit.to_csv(processed / "transit_stops_clean.csv", index=False)
    areas.to_csv(processed / "community_areas.csv", index=False)

    print("SQL modelling")
    db_path = processed / "location_matcher.db"
    ranking = build_database.build(db_path, areas, businesses, transit)
    ranking.to_csv(processed / "location_opportunity_ranking.csv", index=False)
    for name, df in build_database.run_named_queries(
        db_path, config.SQL_DIR / "05_analysis_queries.sql"
    ).items():
        df.to_csv(processed / f"query_{name}.csv", index=False)

    print("Excel scoring model")
    xlsx = export_excel.build_workbook(
        ranking, out_dir / "excel" / "Location_Opportunity_Score.xlsx", as_of_date, sample
    )

    print("Tableau extracts")
    tableau_paths = export_tableau.export(
        ranking, transit, areas, geoms, out_dir / "tableau", as_of_date
    )

    print("=" * 72)
    top = ranking.loc[ranking["low_sample_flag"] == 0].head(5)
    print("Top 5 neighborhoods (reliable sample):")
    for _, r in top.iterrows():
        print(f"  #{int(r.opportunity_rank):>2}  {r.community_name:<28} score {r.opportunity_score:5.1f}  ({r.opportunity_tier})")
    print(f"Outputs in: {out_dir}")
    return {"ranking": ranking, "db": db_path, "xlsx": xlsx, "tableau": tableau_paths}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sample", action="store_true", help="use the synthetic sample data in data/sample/")
    parser.add_argument("--licenses", type=Path, help="override business license CSV path")
    parser.add_argument("--stops", type=Path, help="override GTFS stops.txt / google_transit.zip path")
    parser.add_argument("--boundaries", type=Path, help="override community area GeoJSON path")
    parser.add_argument("--out-dir", type=Path, help="output folder (default outputs/chicago or outputs/sample)")
    parser.add_argument("--as-of", help="analysis date YYYY-MM-DD (default: latest license date)")
    args = parser.parse_args()

    if args.sample:
        defaults = (config.SAMPLE_LICENSES, config.SAMPLE_GTFS_STOPS, config.SAMPLE_BOUNDARIES)
        out_default = config.OUTPUTS_DIR / "sample"
    else:
        defaults = (config.RAW_LICENSES, config.RAW_GTFS_STOPS, config.RAW_BOUNDARIES)
        out_default = config.OUTPUTS_DIR / "chicago"

    run(
        licenses=args.licenses or defaults[0],
        stops=args.stops or defaults[1],
        boundaries=args.boundaries or defaults[2],
        out_dir=args.out_dir or out_default,
        as_of=args.as_of,
        sample=args.sample,
    )


if __name__ == "__main__":
    main()
