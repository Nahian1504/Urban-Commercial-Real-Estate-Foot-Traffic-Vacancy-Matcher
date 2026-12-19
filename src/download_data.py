from __future__ import annotations

import argparse
import io
import os
import time
import zipfile
from pathlib import Path

import pandas as pd
import requests

from src import config

LICENSES_API = "https://data.cityofchicago.org/resource/r5kz-chrr.csv"
LICENSES_FULL_EXPORT = "https://data.cityofchicago.org/api/views/r5kz-chrr/rows.csv?accessType=DOWNLOAD"
GTFS_URL = "https://www.transitchicago.com/downloads/sch_data/google_transit.zip"
BOUNDARY_URLS = [
    "https://data.cityofchicago.org/api/geospatial/igwz-8jzy?method=export&format=GeoJSON",
    "https://data.cityofchicago.org/api/v3/views/igwz-8jzy/query.geojson?accessType=DOWNLOAD",
    "https://data.cityofchicago.org/api/geospatial/cauq-8yn6?method=export&format=GeoJSON",
]

LICENSE_FIELDS = [
    "id", "license_id", "account_number", "site_number", "legal_name",
    "doing_business_as_name", "address", "city", "state", "zip_code",
    "community_area", "community_area_name", "neighborhood", "license_code",
    "license_description", "business_activity", "application_type",
    "license_start_date", "expiration_date", "date_issued", "license_status",
    "license_status_change_date", "latitude", "longitude",
]
PAGE_SIZE = 50_000
HEADERS = {"User-Agent": "retail-location-opportunity-matcher (portfolio project)"}


def _session() -> requests.Session:
    s = requests.Session()
    s.headers.update(HEADERS)
    token = os.getenv("SOCRATA_APP_TOKEN")
    if token:
        s.headers["X-App-Token"] = token
    return s


def download_licenses(dest: Path, since: str) -> Path:
    keywords = config.FOOD_BEV_KEYWORDS + config.RETAIL_KEYWORDS
    like = " OR ".join(f"upper(license_description) like '%{k}%'" for k in keywords)
    where = f"license_start_date >= '{since}T00:00:00' AND ({like})"
    session = _session()
    frames, offset = [], 0
    while True:
        params = {
            "$select": ", ".join(LICENSE_FIELDS),
            "$where": where,
            "$order": "id",
            "$limit": PAGE_SIZE,
            "$offset": offset,
        }
        for attempt in range(4):
            try:
                resp = session.get(LICENSES_API, params=params, timeout=180)
                resp.raise_for_status()
                break
            except requests.RequestException as exc:
                if attempt == 3:
                    raise SystemExit(
                        f"License API failed ({exc}).\nManual fallback: download\n  {LICENSES_FULL_EXPORT}\n"
                        f"and save it as {dest}"
                    ) from exc
                time.sleep(5 * (attempt + 1))
        page = pd.read_csv(io.StringIO(resp.text), dtype=str)
        frames.append(page)
        print(f"  licenses: fetched {offset + len(page):,} rows", flush=True)
        if len(page) < PAGE_SIZE:
            break
        offset += PAGE_SIZE
    df = pd.concat(frames, ignore_index=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(dest, index=False)
    print(f"[download] {len(df):,} license rows -> {dest}")
    return dest


def download_gtfs_stops(dest: Path) -> Path:
    resp = _session().get(GTFS_URL, timeout=300)
    resp.raise_for_status()
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
        dest.write_bytes(zf.read("stops.txt"))
    print(f"[download] CTA GTFS stops.txt -> {dest}")
    return dest


def download_boundaries(dest: Path) -> Path:
    session = _session()
    for url in BOUNDARY_URLS:
        try:
            resp = session.get(url, timeout=120)
            resp.raise_for_status()
            if '"FeatureCollection"' in resp.text[:500] or '"features"' in resp.text:
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(resp.text, encoding="utf-8")
                print(f"[download] community area boundaries -> {dest}")
                return dest
        except requests.RequestException as exc:
            print(f"  boundary URL failed: {url} ({exc})")
    raise SystemExit(
        "Could not download community-area boundaries automatically.\n"
        "Open https://data.cityofchicago.org/d/igwz-8jzy -> Export -> GeoJSON\n"
        f"and save the file as {dest}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Download free Chicago datasets")
    parser.add_argument("--since", default="2012-01-01", help="earliest license term start date")
    parser.add_argument("--skip-licenses", action="store_true")
    args = parser.parse_args()

    if not args.skip_licenses:
        download_licenses(config.RAW_LICENSES, args.since)
    download_gtfs_stops(config.RAW_GTFS_STOPS)
    download_boundaries(config.RAW_BOUNDARIES)
    print("All raw data ready. Next: python run_pipeline.py")


if __name__ == "__main__":
    main()
