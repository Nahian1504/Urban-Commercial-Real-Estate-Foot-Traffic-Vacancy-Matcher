import json
import shutil
import sqlite3
import subprocess

import pandas as pd
import pytest

from run_pipeline import run
from src import config
from src.build_database import run_named_queries


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    out = tmp_path_factory.mktemp("outputs")
    res = run(config.SAMPLE_LICENSES, config.SAMPLE_GTFS_STOPS, config.SAMPLE_BOUNDARIES, out, sample=True)
    res["out"] = out
    return res


def test_every_area_is_ranked(result):
    ranking = result["ranking"]
    assert len(ranking) == 16
    assert ranking["area_number"].is_unique
    assert ranking["opportunity_score"].between(0, 100).all()
    assert ranking["opportunity_rank"].min() == 1


def test_rates_are_valid_fractions(result):
    r = result["ranking"]
    assert r["churn_rate"].between(0, 1).all()
    assert r["survival_rate"].dropna().between(0, 1).all()
    for col in ["transit_norm", "survival_norm", "low_churn_norm", "low_competition_norm"]:
        assert r[col].between(0, 1).all(), col


def test_sql_score_matches_python_recompute(result):
    r = result["ranking"]
    w = config.SCORE_WEIGHTS
    expected = 100 * (
        w["transit"] * r["transit_norm"] + w["survival"] * r["survival_norm"]
        + w["churn"] * r["low_churn_norm"] + w["competition"] * r["low_competition_norm"]
    ) / sum(w.values())
    assert (expected - r["opportunity_score"]).abs().max() < 1e-9

    t = r["transit_access_index"]
    assert abs(((t - t.min()) / (t.max() - t.min())) - r["transit_norm"]).max() < 1e-9


def test_low_sample_area_is_flagged(result):
    r = result["ranking"].set_index("community_name")
    assert r.loc["Sample Area 13", "low_sample_flag"] == 1


def test_stops_outside_city_are_dropped(result):
    with sqlite3.connect(result["db"]) as conn:
        names = pd.read_sql_query("SELECT stop_name FROM transit_stops", conn)["stop_name"]
    assert not names.str.contains("Suburban").any()


def test_analysis_queries_run(result):
    outputs = run_named_queries(result["db"], config.SQL_DIR / "05_analysis_queries.sql")
    assert set(outputs) == {
        "top_10_opportunity_areas",
        "hidden_gems_high_survival_low_competition",
        "red_flags_transit_rich_but_high_churn",
        "tier_summary",
    }
    assert len(outputs["top_10_opportunity_areas"]) == 10


def test_tableau_exports(result):
    paths = result["tableau"]
    for p in paths.values():
        assert p.exists() and p.stat().st_size > 0
    gj = json.loads(paths["geojson"].read_text())
    assert len(gj["features"]) == 16
    assert "opportunity_score" in gj["features"][0]["properties"]
    long = pd.read_csv(paths["long"])
    assert set(long["layer"]) == {"Neighborhood", "Transit"}


@pytest.mark.skipif(shutil.which("soffice") is None, reason="LibreOffice not installed")
def test_excel_formulas_match_sql(result, tmp_path):
    from openpyxl import load_workbook

    xlsx = tmp_path / "model.xlsx"
    shutil.copy(result["xlsx"], xlsx)
    subprocess.run(
        ["soffice", "--headless", "--convert-to", "xlsx", "--outdir", str(tmp_path / "calc"), str(xlsx)],
        check=True, capture_output=True, timeout=180,
    )
    ws = load_workbook(tmp_path / "calc" / "model.xlsx", data_only=True)["Score"]
    diffs = [ws[f"P{r}"].value for r in range(2, 18)]
    assert all(d is not None and abs(d) < 1e-6 for d in diffs)
