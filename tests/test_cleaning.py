import pandas as pd
import pytest

from src import clean_licenses as cl
from src import clean_transit as ct


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("1234  North Milwaukee Avenue Suite 2", "1234 N MILWAUKEE AVE"),
        ("55 W. Division St., #3", "55 W DIVISION ST"),
        ("2001 south halsted street", "2001 S HALSTED ST"),
        ("", None),
        (None, None),
    ],
)
def test_clean_address(raw, expected):
    assert cl.clean_address(raw) == expected


@pytest.mark.parametrize(
    "raw, expected",
    [("60614-1234", "60614"), ("60614.0", "60614"), ("6061", "06061"), ("n/a", None), (None, None)],
)
def test_clean_zip(raw, expected):
    assert cl.clean_zip(raw) == expected


def test_column_names_are_normalised_and_aliased():
    assert cl.normalize_column_name("LICENSE TERM START DATE") == "license_start_date"
    assert cl.normalize_column_name("LICENSE TERM EXPIRATION DATE") == "expiration_date"
    assert cl.normalize_column_name(" Community Area Name ") == "community_area_name"


def test_segment_classification():
    assert cl.classify_segment("Retail Food Establishment") == "Food & Beverage"
    assert cl.classify_segment("Limited Business License") == "Retail"
    assert cl.classify_segment("Home Occupation") is None
    assert cl.classify_segment("Mobile Food Dispenser") is None


def _records(rows):
    df = pd.DataFrame(
        rows,
        columns=["business_key", "application_type", "license_start_date", "expiration_date",
                 "license_status", "license_status_change_date", "segment"],
    )
    for col in ["license_start_date", "expiration_date", "license_status_change_date"]:
        df[col] = pd.to_datetime(df[col])
    df["doing_business_as_name"] = "X"
    df["address_clean"] = "1 MAIN ST"
    df["zip_code"] = "60601"
    df["community_area"] = 1.0
    df["community_area_name"] = "Loop"
    df["latitude"], df["longitude"] = 41.88, -87.63
    return df


def test_business_lifecycle_rules():
    as_of = pd.Timestamp("2025-12-01")
    rows = [
        # A: opened 2020 (inside the 2019-12..2022-12 cohort), renewed through 2026 -> active, survived 3 yrs
        ("A", "ISSUE", "2020-03-01", "2021-03-01", "AAI", None, "Retail"),
        ("A", "RENEW", "2021-03-01", "2023-03-01", "AAI", None, "Retail"),
        ("A", "RENEW", "2023-03-01", "2025-03-01", "AAI", None, "Retail"),
        ("A", "RENEW", "2025-03-01", "2027-03-01", "AAI", None, "Retail"),
        # B: opened 2020, cancelled in 2021 -> closed, did NOT survive 3 yrs
        ("B", "ISSUE", "2020-06-01", "2022-06-01", "AAC", "2021-06-15", "Food & Beverage"),
        # C: opened 2022-01, never renewed (expired 2024-01) -> closed by lapse, in churn window
        ("C", "ISSUE", "2022-01-01", "2024-01-01", "AAI", None, "Food & Beverage"),
        # D: renewal only (pre-existing business) -> no opening date, active
        ("D", "RENEW", "2024-05-01", "2026-05-01", "AAI", None, "Retail"),
    ]
    biz = cl.build_businesses(_records(rows), as_of).set_index("business_key")

    assert biz.loc["A", "is_active"] == 1 and biz.loc["A", "survived_n_years"] == 1
    assert biz.loc["B", "is_active"] == 0
    assert biz.loc["B", "closed_date"] == pd.Timestamp("2021-06-15")
    assert biz.loc["B", "cohort_eligible"] == 1 and biz.loc["B", "survived_n_years"] == 0
    assert biz.loc["C", "is_active"] == 0 and biz.loc["C", "closed_in_window"] == 1
    # C opened before the cohort cut-off (2022-12-01) but closed within 3 yrs
    assert biz.loc["C", "cohort_eligible"] == 1 and biz.loc["C", "survived_n_years"] == 0
    assert biz.loc["D", "is_active"] == 1 and pd.isna(biz.loc["D", "opened_date"])
    assert biz.loc["D", "opened_in_window"] == 0


def test_gtfs_classification_drops_platforms_and_entrances():
    stops = pd.DataFrame(
        {
            "stop_id": ["1", "30001", "30002", "40001", "50001"],
            "stop_name": ["Bus", "Platform N", "Platform S", "Station", "Entrance"],
            "stop_lat": ["41.9", "41.9", "41.9", "41.9", "41.9"],
            "stop_lon": ["-87.6", "-87.6", "-87.6", "-87.6", "-87.6"],
            "location_type": ["0", "0", "0", "1", "2"],
            "parent_station": ["", "40001", "40001", "", "40001"],
        }
    )
    out = ct.classify_stops(stops)
    assert out["stop_type"].value_counts().to_dict() == {"Bus Stop": 1, "Rail Station": 1}
