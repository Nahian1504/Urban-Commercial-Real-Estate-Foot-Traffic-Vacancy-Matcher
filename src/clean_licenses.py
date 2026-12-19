from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

from src import config

COLUMN_ALIASES = {
    "license_term_start_date": "license_start_date",
    "license_term_expiration_date": "expiration_date",
}

REQUIRED_COLUMNS = [
    "account_number",
    "site_number",
    "doing_business_as_name",
    "address",
    "zip_code",
    "community_area",
    "community_area_name",
    "license_description",
    "application_type",
    "license_start_date",
    "expiration_date",
    "license_status",
    "license_status_change_date",
    "latitude",
    "longitude",
]

STREET_SUFFIXES = {
    "STREET": "ST",
    "AVENUE": "AVE",
    "AV": "AVE",
    "BOULEVARD": "BLVD",
    "ROAD": "RD",
    "DRIVE": "DR",
    "PLACE": "PL",
    "PARKWAY": "PKWY",
    "COURT": "CT",
    "HIGHWAY": "HWY",
    "LANE": "LN",
    "TERRACE": "TER",
}
DIRECTIONS = {"NORTH": "N", "SOUTH": "S", "EAST": "E", "WEST": "W"}
UNIT_PATTERN = re.compile(r"\s*(#|\bSTE\b|\bSUITE\b|\bUNIT\b|\bAPT\b|\bFL\b|\bFLOOR\b|\bRM\b).*$")


def normalize_column_name(name: str) -> str:
    snake = re.sub(r"[^0-9a-zA-Z]+", "_", str(name).strip().lower()).strip("_")
    return COLUMN_ALIASES.get(snake, snake)


def clean_address(address: object) -> str | None:
    if address is None or (isinstance(address, float) and np.isnan(address)):
        return None
    text = re.sub(r"[.,]", " ", str(address).upper())
    text = re.sub(r"\s+", " ", text).strip()
    text = UNIT_PATTERN.sub("", text).strip()
    words = [DIRECTIONS.get(w, STREET_SUFFIXES.get(w, w)) for w in text.split(" ")]
    cleaned = " ".join(words).strip()
    return cleaned or None


def clean_zip(zip_code: object) -> str | None:
    if zip_code is None or (isinstance(zip_code, float) and np.isnan(zip_code)):
        return None
    digits = re.sub(r"\D", "", str(zip_code).split("-")[0].split(".")[0])
    if not digits:
        return None
    return digits[:5].zfill(5)


def clean_area_name(name: object) -> str | None:
    if name is None or (isinstance(name, float) and np.isnan(name)):
        return None
    text = re.sub(r"\s+", " ", str(name)).strip()
    return text.title() if text else None


def classify_segment(description: object) -> str | None:
    desc = str(description).upper()
    if any(k in desc for k in config.EXCLUDE_KEYWORDS):
        return None
    if any(k in desc for k in config.FOOD_BEV_KEYWORDS):
        return "Food & Beverage"
    if any(k in desc for k in config.RETAIL_KEYWORDS):
        return "Retail"
    return None


# Load + clean raw records
def load_raw_licenses(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype=str, low_memory=False)
    df.columns = [normalize_column_name(c) for c in df.columns]
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"License file {path} is missing columns: {missing}")
    return df[REQUIRED_COLUMNS].copy()


def clean_license_records(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.copy()

    for col in ["license_start_date", "expiration_date", "license_status_change_date"]:
        df[col] = pd.to_datetime(df[col], errors="coerce", format="mixed")

    df["segment"] = df["license_description"].map(classify_segment)
    df = df[df["segment"].notna()]
    df["address_clean"] = df["address"].map(clean_address)
    df["zip_code"] = df["zip_code"].map(clean_zip)
    df["community_area_name"] = df["community_area_name"].map(clean_area_name)
    df["community_area"] = pd.to_numeric(df["community_area"], errors="coerce")
    df.loc[~df["community_area"].between(1, 200), "community_area"] = np.nan
    df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
    df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
    df["application_type"] = df["application_type"].str.strip().str.upper()
    df["license_status"] = df["license_status"].str.strip().str.upper()
    df["doing_business_as_name"] = df["doing_business_as_name"].str.strip().str.upper()

    # A record without a start date or a business identity is unusable.
    df = df.dropna(subset=["license_start_date", "account_number", "site_number"])
    df["business_key"] = df["account_number"].str.strip() + "-" + df["site_number"].str.strip()
    return df.drop_duplicates()


def infer_as_of_date(records: pd.DataFrame) -> pd.Timestamp:
    latest = records["license_start_date"].max()
    today = pd.Timestamp.today().normalize()
    return min(latest, today).normalize()


def _mode(series: pd.Series):
    s = series.dropna()
    return s.mode().iloc[0] if not s.empty else np.nan


def build_businesses(records: pd.DataFrame, as_of: pd.Timestamp | None = None) -> pd.DataFrame:
    if as_of is None:
        as_of = infer_as_of_date(records)
    as_of = pd.Timestamp(as_of)

    records = records.sort_values(["business_key", "expiration_date", "license_start_date"])
    grouped = records.groupby("business_key", sort=False)

    openings = (
        records[records["application_type"].isin(config.OPENING_APPLICATION_TYPES)]
        .groupby("business_key")["license_start_date"]
        .min()
        .rename("opened_date")
    )
    latest = grouped.tail(1).set_index("business_key")

    biz = pd.DataFrame(
        {
            "business_name": grouped["doing_business_as_name"].agg(_mode),
            "address_clean": grouped["address_clean"].agg(_mode),
            "zip_code": grouped["zip_code"].agg(_mode),
            "community_area": grouped["community_area"].agg(_mode),
            "community_area_name": grouped["community_area_name"].agg(_mode),
            "segment": grouped["segment"].agg(
                lambda s: "Food & Beverage" if (s == "Food & Beverage").any() else "Retail"
            ),
            "first_license_date": grouped["license_start_date"].min(),
            "last_expiration_date": grouped["expiration_date"].max(),
            "latitude": grouped["latitude"].median(),
            "longitude": grouped["longitude"].median(),
        }
    )
    biz = biz.join(openings)
    biz["latest_status"] = latest["license_status"]
    biz["latest_status_change"] = latest["license_status_change_date"]

    cancelled = biz["latest_status"].isin(config.CLOSED_STATUS_CODES)
    lapsed = biz["last_expiration_date"] < as_of - pd.Timedelta(days=config.GRACE_DAYS)
    biz["is_active"] = (~cancelled & ~lapsed).astype(int)
    biz["closed_date"] = pd.NaT
    biz.loc[cancelled, "closed_date"] = biz.loc[cancelled, "latest_status_change"].fillna(
        biz.loc[cancelled, "last_expiration_date"]
    )
    only_lapsed = lapsed & ~cancelled
    biz.loc[only_lapsed, "closed_date"] = biz.loc[only_lapsed, "last_expiration_date"]
    biz["closed_date"] = pd.to_datetime(biz["closed_date"]).clip(upper=as_of)
    biz.loc[biz["is_active"] == 1, "closed_date"] = pd.NaT

    window_start = as_of - pd.DateOffset(years=config.CHURN_WINDOW_YEARS)
    biz["opened_in_window"] = (biz["opened_date"] >= window_start).astype(int)
    biz["closed_in_window"] = (biz["closed_date"] >= window_start).astype(int)

    # Survival cohort 
    cohort_end = as_of - pd.DateOffset(years=config.SURVIVAL_YEARS)
    cohort_start = cohort_end - pd.DateOffset(years=config.COHORT_SPAN_YEARS)
    in_cohort = biz["opened_date"].between(cohort_start, cohort_end)
    survive_until = biz["opened_date"] + pd.DateOffset(years=config.SURVIVAL_YEARS)
    survived = biz["closed_date"].isna() | (biz["closed_date"] >= survive_until)
    biz["cohort_eligible"] = in_cohort.astype(int)
    biz["survived_n_years"] = (in_cohort & survived).astype(int)

    end = biz["closed_date"].fillna(as_of)
    start = biz["opened_date"].fillna(biz["first_license_date"])
    biz["years_operating"] = ((end - start).dt.days / 365.25).round(2)
    biz["opened_year"] = biz["opened_date"].dt.year.astype("Int64")
    biz["closed_year"] = biz["closed_date"].dt.year.astype("Int64")
    biz["as_of_date"] = as_of.date().isoformat()

    biz = biz.drop(columns=["latest_status_change"]).reset_index()
    return biz


def run(license_path: Path, as_of: str | None = None) -> pd.DataFrame:
    raw = load_raw_licenses(license_path)
    records = clean_license_records(raw)
    businesses = build_businesses(records, pd.Timestamp(as_of) if as_of else None)
    print(
        f"[licenses] {len(raw):,} raw rows -> {len(records):,} retail/F&B rows -> "
        f"{len(businesses):,} business locations "
        f"({businesses['is_active'].sum():,} active, as of {businesses['as_of_date'].iat[0]})"
    )
    return businesses
