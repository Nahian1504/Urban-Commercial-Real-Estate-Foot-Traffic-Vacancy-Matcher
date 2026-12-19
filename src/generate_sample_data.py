from __future__ import annotations

import json
from datetime import date, timedelta

import numpy as np
import pandas as pd

from src import config

SEED = 42
GRID = 4
LAT_MIN, LAT_MAX = 41.78, 41.98
LON_MIN, LON_MAX = -87.76, -87.60
AS_OF = date(2025, 11, 30)
STREETS = ["Milwaukee Avenue", "N. Clark Street", "W Division St", "South Halsted Street",
           "Lincoln Ave", "W. Belmont Avenue", "N Broadway", "E 47th Street"]
FOOD_DESC = ["Retail Food Establishment", "Consumption on Premises - Incidental Activity", "Tavern"]
RETAIL_DESC = ["Limited Business License", "Packaged Goods", "Tobacco"]
OTHER_DESC = ["Home Occupation", "Peddler, non-food"]  # should be filtered out


def _cells():
    lat_step = (LAT_MAX - LAT_MIN) / GRID
    lon_step = (LON_MAX - LON_MIN) / GRID
    for i in range(GRID):
        for j in range(GRID):
            number = i * GRID + j + 1
            south, west = LAT_MIN + i * lat_step, LON_MIN + j * lon_step
            yield number, (south, west, south + lat_step, west + lon_step)


def _fmt(d: date | None) -> str:
    return d.strftime("%m/%d/%Y") if d else ""


def build_boundaries() -> dict:
    features = []
    for number, (s, w, n, e) in _cells():
        features.append(
            {
                "type": "Feature",
                "properties": {"area_numbe": str(number), "community": f"SAMPLE AREA {number:02d}"},
                "geometry": {"type": "Polygon", "coordinates": [[[w, s], [e, s], [e, n], [w, n], [w, s]]]},
            }
        )
    return {"type": "FeatureCollection", "features": features}


def build_stops(rng: np.random.Generator) -> pd.DataFrame:
    rows, stop_id = [], 1
    for number, (s, w, n, e) in _cells():
        # Transit intensity: Denser toward the east ("lakefront") and north
        col, row = (number - 1) % GRID, (number - 1) // GRID
        n_bus = int(8 + 14 * col + 6 * row + rng.integers(0, 10))
        for _ in range(n_bus):
            rows.append(
                {"stop_id": str(stop_id), "stop_code": str(stop_id),
                 "stop_name": f"{rng.choice(STREETS).split()[0]} & Stop {stop_id}",
                 "stop_lat": round(rng.uniform(s, n), 6), "stop_lon": round(rng.uniform(w, e), 6),
                 "location_type": "0", "parent_station": "", "wheelchair_boarding": "1"}
            )
            stop_id += 1
    station_id, platform_id = 40000, 30000
    for number, (s, w, n, e) in _cells():
        col = (number - 1) % GRID
        if col < 2:
            continue
        lat, lon = (s + n) / 2, (w + e) / 2
        rows.append({"stop_id": str(station_id), "stop_code": "", "stop_name": f"Sample Station {number:02d}",
                     "stop_lat": round(lat, 6), "stop_lon": round(lon, 6), "location_type": "1",
                     "parent_station": "", "wheelchair_boarding": "1"})
        for k in range(2):
            rows.append({"stop_id": str(platform_id), "stop_code": "", "stop_name": f"Sample Station {number:02d} Platform {k + 1}",
                         "stop_lat": round(lat, 6), "stop_lon": round(lon, 6), "location_type": "0",
                         "parent_station": str(station_id), "wheelchair_boarding": "1"})
            platform_id += 1
        station_id += 1
    for _ in range(5):
        rows.append({"stop_id": str(stop_id), "stop_code": "", "stop_name": "Suburban stop",
                     "stop_lat": 41.70, "stop_lon": -87.90, "location_type": "0",
                     "parent_station": "", "wheelchair_boarding": "0"})
        stop_id += 1
    return pd.DataFrame(rows)


def build_licenses(rng: np.random.Generator) -> pd.DataFrame:
    rows, license_id = [], 100000
    for number, (s, w, n, e) in _cells():
        col, row = (number - 1) % GRID, (number - 1) // GRID
        annual_close_prob = 0.06 + 0.035 * ((number * 7) % 5)    
        n_biz = int(40 + 25 * col + 15 * ((number * 3) % 4) + rng.integers(0, 20))
        if number == 13:
            n_biz = 10 
        food_share = 0.3 + 0.1 * row
        zip_code = 60600 + number
        for b in range(n_biz):
            account = str(500000 + number * 1000 + b)
            pre_existing = rng.random() < 0.3
            open_day = date(2012, 1, 1) + timedelta(days=int(rng.integers(0, 365 * 13.5)))
            if pre_existing:
                open_day = date(2012, 1, 1) + timedelta(days=int(rng.integers(0, 700)))
            is_food = rng.random() < food_share
            desc = rng.choice(FOOD_DESC if is_food else RETAIL_DESC)
            if rng.random() < 0.05:
                desc = rng.choice(OTHER_DESC)
            years_alive = rng.exponential(1 / annual_close_prob)
            close_day = open_day + timedelta(days=int(years_alive * 365.25))
            cancel_mid_term = rng.random() < 0.4
            street = rng.choice(STREETS)
            raw_address = f"{rng.integers(100, 5000)}  {street}" + (" Suite 2" if rng.random() < 0.1 else "")
            lat, lon = round(rng.uniform(s, n), 6), round(rng.uniform(w, e), 6)
            zip_text = rng.choice([str(zip_code), f"{zip_code}-1234", f"{zip_code}.0"])
            has_area = rng.random() > 0.1

            term_start, first = open_day, True
            while term_start <= AS_OF:
                term_end = term_start + timedelta(days=730)
                closes_in_term = close_day < term_end
                status, status_change = "AAI", None
                if closes_in_term and cancel_mid_term and close_day <= AS_OF:
                    status, status_change = "AAC", close_day
                app_type = "RENEW" if (not first or pre_existing) else "ISSUE"
                rows.append(
                    {
                        "ID": f"{license_id}-{term_start:%Y%m%d}",
                        "LICENSE ID": str(license_id),
                        "ACCOUNT NUMBER": account,
                        "SITE NUMBER": "1",
                        "LEGAL NAME": f"SAMPLE BUSINESS {account} LLC",
                        "DOING BUSINESS AS NAME": f"Sample Shop {account}",
                        "ADDRESS": raw_address,
                        "CITY": "CHICAGO",
                        "STATE": "IL",
                        "ZIP CODE": zip_text,
                        "COMMUNITY AREA": str(number) if has_area else "",
                        "COMMUNITY AREA NAME": f"  SAMPLE   AREA {number:02d} " if has_area else "",
                        "LICENSE DESCRIPTION": desc,
                        "APPLICATION TYPE": app_type,
                        "LICENSE TERM START DATE": _fmt(term_start),
                        "LICENSE TERM EXPIRATION DATE": _fmt(term_end),
                        "DATE ISSUED": _fmt(term_start),
                        "LICENSE STATUS": status,
                        "LICENSE STATUS CHANGE DATE": _fmt(status_change),
                        "LATITUDE": str(lat),
                        "LONGITUDE": str(lon),
                    }
                )
                license_id += 1
                first = False
                if closes_in_term:
                    break
                term_start = term_end
    df = pd.DataFrame(rows)
    return pd.concat([df, df.sample(25, random_state=SEED)], ignore_index=True)


def main() -> None:
    rng = np.random.default_rng(SEED)
    config.SAMPLE_GTFS_STOPS.parent.mkdir(parents=True, exist_ok=True)
    with open(config.SAMPLE_BOUNDARIES, "w", encoding="utf-8") as fh:
        json.dump(build_boundaries(), fh)
    build_stops(rng).to_csv(config.SAMPLE_GTFS_STOPS, index=False)
    licenses = build_licenses(rng)
    licenses.to_csv(config.SAMPLE_LICENSES, index=False)
    print(f"Sample data written to {config.SAMPLE_DIR} ({len(licenses):,} license rows)")


if __name__ == "__main__":
    main()
