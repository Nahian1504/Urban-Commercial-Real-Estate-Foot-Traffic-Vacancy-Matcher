from __future__ import annotations

from pathlib import Path

# Paths
ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
SAMPLE_DIR = DATA_DIR / "sample"
SQL_DIR = ROOT / "sql"
OUTPUTS_DIR = ROOT / "outputs"

# Real-data file locations 
RAW_LICENSES = RAW_DIR / "business_licenses.csv"
RAW_GTFS_STOPS = RAW_DIR / "gtfs" / "stops.txt"
RAW_BOUNDARIES = RAW_DIR / "community_areas.geojson"

# Synthetic sample files 
SAMPLE_LICENSES = SAMPLE_DIR / "business_licenses_sample.csv"
SAMPLE_GTFS_STOPS = SAMPLE_DIR / "gtfs" / "stops.txt"
SAMPLE_BOUNDARIES = SAMPLE_DIR / "community_areas_sample.geojson"

# Business-license rules
FOOD_BEV_KEYWORDS = [
    "RETAIL FOOD ESTABLISHMENT",
    "CONSUMPTION ON PREMISES",
    "TAVERN",
    "BAKERY",
]
RETAIL_KEYWORDS = [
    "LIMITED BUSINESS LICENSE",
    "PACKAGED GOODS",
    "TOBACCO",
    "PHARMACEUTICAL",
]
EXCLUDE_KEYWORDS = ["MOTOR VEHICLE", "HOME OCCUPATION", "PEDDLER", "MOBILE FOOD"]

# Application types that represent a brand-new storefront at a location.
# ISSUE = first application, C_LOC = business moved to a new site.
OPENING_APPLICATION_TYPES = {"ISSUE", "C_LOC"}

# License status codes that mean the business stopped operating.
# AAC = cancelled during term, REV = revoked.
CLOSED_STATUS_CODES = {"AAC", "REV"}

# A license that expired more than this many days before the analysis date
GRACE_DAYS = 90

# Survival horizon: Share of new businesses still open N years after opening.
SURVIVAL_YEARS = 3

# Width of the opening cohort used for the survival rate (in years).
COHORT_SPAN_YEARS = 3

# Look-back window used for churn (closures) and openings.
CHURN_WINDOW_YEARS = 3

# Areas with fewer active businesses than this are flagged as "low sample".
MIN_ACTIVE_BUSINESSES = 15

# Transit + scoring model parameters 
RAIL_STATION_WEIGHT = 4.0

# Default weights of the Location Opportunity Score. 
SCORE_WEIGHTS = {
    "transit": 0.40, # higher transit access  -> better
    "survival": 0.25,  # higher 3-yr survival   -> better
    "churn": 0.20, # lower churn  -> better (inverted)
    "competition": 0.15, # lower F&B density -> better (inverted)
}

# Score tiers 
TIER_THRESHOLDS = [(70, "Prime"), (50, "Strong"), (30, "Moderate"), (0, "Low")]


def model_params() -> dict[str, float]:
    return {
        "rail_station_weight": RAIL_STATION_WEIGHT,
        "w_transit": SCORE_WEIGHTS["transit"],
        "w_survival": SCORE_WEIGHTS["survival"],
        "w_churn": SCORE_WEIGHTS["churn"],
        "w_competition": SCORE_WEIGHTS["competition"],
        "min_active_businesses": MIN_ACTIVE_BUSINESSES,
        "tier_prime": TIER_THRESHOLDS[0][0],
        "tier_strong": TIER_THRESHOLDS[1][0],
        "tier_moderate": TIER_THRESHOLDS[2][0],
    }
