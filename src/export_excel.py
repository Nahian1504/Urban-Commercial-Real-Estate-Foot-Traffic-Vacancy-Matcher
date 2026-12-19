from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.comments import Comment
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from src import config

FONT = "Arial"
HEADER_FILL = PatternFill("solid", start_color="1F3864")
INPUT_FILL = PatternFill("solid", start_color="FFFF00")
TITLE = Font(name=FONT, size=14, bold=True, color="1F3864")
HEADER = Font(name=FONT, bold=True, color="FFFFFF")
BODY = Font(name=FONT)
BOLD = Font(name=FONT, bold=True)
INPUT = Font(name=FONT, color="0000FF")          
LINK = Font(name=FONT, color="008000")          
THIN = Border(bottom=Side(style="thin", color="BFBFBF"))

# Weights sheet cell map 
W = {
    "transit": "Weights!$B$5",
    "survival": "Weights!$B$6",
    "churn": "Weights!$B$7",
    "competition": "Weights!$B$8",
    "sum": "Weights!$B$9",
    "rail": "Weights!$B$12",
    "prime": "Weights!$B$15",
    "strong": "Weights!$B$16",
    "moderate": "Weights!$B$17",
    "min_active": "Weights!$B$20",
}


def _header(ws, row: int, labels: list[str]) -> None:
    for i, label in enumerate(labels, start=1):
        c = ws.cell(row=row, column=i, value=label)
        c.font, c.fill = HEADER, HEADER_FILL
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[row].height = 32


def _widths(ws, widths: list[int]) -> None:
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def _how_to_use(wb: Workbook, as_of: str, sample: bool) -> None:
    ws = wb.active
    ws.title = "How_To_Use"
    ws["A1"] = "Location Opportunity Score - Chicago storefront model"
    ws["A1"].font = TITLE
    lines = [
        f"Data as of: {as_of}" + ("   (SYNTHETIC SAMPLE DATA - rerun the pipeline on real data)" if sample else ""),
        "",
        "How to use",
        "1. Go to the Weights sheet and change the yellow cells (blue text = editable inputs).",
        "2. Score and Top_15 recalculate automatically.",
        "3. Area_Data holds the raw counts produced by the SQL step (do not edit).",
        "",
        "Score definition",
        "Each metric is min-max normalised to 0-1 across all neighborhoods.",
        "Churn and competition are inverted (1 - norm) so higher is always better.",
        "Score = 100 x weighted average of the four normalised metrics.",
        "",
        "Metrics",
        "Transit Access Index = (bus stops + rail weight x rail stations) / km2",
        "Competition Density = active food & beverage businesses / km2",
        f"Churn Rate = closures in last {config.CHURN_WINDOW_YEARS} yrs / (active + closures)",
        f"Survival Rate = share of businesses opened in the cohort still open after {config.SURVIVAL_YEARS} yrs",
        "",
        "Color code: blue text = input, black = formula, green = link to another sheet.",
        "Sources: City of Chicago Data Portal (Business Licenses r5kz-chrr; Community Areas igwz-8jzy),",
        "CTA GTFS feed (transitchicago.com/developers/gtfs).",
    ]
    for i, text in enumerate(lines, start=3):
        c = ws.cell(row=i, column=1, value=text)
        c.font = BOLD if text in {"How to use", "Score definition", "Metrics"} else BODY
    ws.column_dimensions["A"].width = 110


def _weights(wb: Workbook) -> None:
    ws = wb.create_sheet("Weights")
    ws["A1"] = "Model inputs (edit the yellow cells)"
    ws["A1"].font = TITLE
    _header(ws, 4, ["Score weight", "Value", "Direction / note"])
    rows = [
        (5, "Transit access", config.SCORE_WEIGHTS["transit"], "Higher transit index is better"),
        (6, "Business survival", config.SCORE_WEIGHTS["survival"], "Higher survival rate is better"),
        (7, "Low churn", config.SCORE_WEIGHTS["churn"], "Lower churn is better (inverted)"),
        (8, "Low competition", config.SCORE_WEIGHTS["competition"], "Lower F&B density is better (inverted)"),
    ]
    for r, label, value, note in rows:
        ws.cell(row=r, column=1, value=label).font = BODY
        c = ws.cell(row=r, column=2, value=value)
        c.font, c.fill, c.number_format = INPUT, INPUT_FILL, "0%"
        ws.cell(row=r, column=3, value=note).font = BODY
    ws["A9"], ws["B9"] = "Sum of weights", "=SUM(B5:B8)"
    ws["A9"].font = ws["B9"].font = BOLD
    ws["B9"].number_format = "0%"
    ws["C9"] = '=IF(ROUND(B9,4)=1,"OK","Weights are re-scaled, sum need not be 100%")'
    ws["C9"].font = BODY

    _header(ws, 11, ["Transit parameter", "Value", "Note"])
    ws["A12"] = "Rail station weight (bus-stop equivalents)"
    ws["B12"] = config.RAIL_STATION_WEIGHT
    ws["C12"] = "One 'L' station counts as this many bus stops"

    _header(ws, 14, ["Tier", "Minimum score", "Note"])
    for r, (threshold, name) in zip(range(15, 18), config.TIER_THRESHOLDS[:3], strict=True):
        ws.cell(row=r, column=1, value=name)
        ws.cell(row=r, column=2, value=threshold)
        ws.cell(row=r, column=3, value="Below Moderate = Low" if name == "Moderate" else "")

    _header(ws, 19, ["Data quality", "Value", "Note"])
    ws["A20"] = "Minimum active businesses for a reliable score"
    ws["B20"] = config.MIN_ACTIVE_BUSINESSES
    ws["C20"] = "Areas below this are flagged Low sample"

    inputs = {"B12", "B15", "B16", "B17", "B20"}
    for row in ws.iter_rows(min_row=12, max_row=20, max_col=3):
        for c in row:
            if c.row in (14, 19):
                continue
            if c.coordinate in inputs:
                c.font, c.fill = INPUT, INPUT_FILL
            else:
                c.font = BODY
    ws["B5"].comment = Comment("Source: project default in src/config.py (analyst judgement).", "pipeline")
    _widths(ws, [44, 14, 52])


def _area_data(wb: Workbook, ranking: pd.DataFrame) -> int:
    ws = wb.create_sheet("Area_Data")
    cols = [
        ("area_number", "Area #", "0"),
        ("community_name", "Neighborhood", "@"),
        ("area_sqkm", "Area (km2)", "0.00"),
        ("active_businesses", "Active businesses", "#,##0"),
        ("active_food_bev", "Active food & bev", "#,##0"),
        ("closures_window", f"Closures (last {config.CHURN_WINDOW_YEARS} yrs)", "#,##0"),
        ("cohort_size", "Survival cohort size", "#,##0"),
        ("cohort_survivors", f"Cohort open after {config.SURVIVAL_YEARS} yrs", "#,##0"),
        ("bus_stops", "Bus stops", "#,##0"),
        ("rail_stations", "Rail stations", "#,##0"),
        ("openings_window", f"Openings (last {config.CHURN_WINDOW_YEARS} yrs)", "#,##0"),
        ("opportunity_score", "SQL score (check)", "0.00"),
    ]
    _header(ws, 1, [c[1] for c in cols])
    data = ranking.sort_values("area_number").reset_index(drop=True)
    for i, rec in data.iterrows():
        r = i + 2
        for j, (key, _, fmt) in enumerate(cols, start=1):
            value = rec[key]
            c = ws.cell(row=r, column=j, value=None if pd.isna(value) else value)
            c.font, c.number_format, c.border = INPUT, fmt, THIN
    ws.freeze_panes = "C2"
    ws["L1"].comment = Comment("Score calculated by sql/04_opportunity_ranking.sql", "pipeline")
    _widths(ws, [8, 26, 11, 12, 12, 13, 13, 14, 10, 10, 13, 12])
    return len(data)


def _score(wb: Workbook, n: int) -> None:
    ws = wb.create_sheet("Score")
    labels = [
        "Area #", "Neighborhood", "Transit Access Index", "Competition Density (F&B/km2)",
        "Churn Rate", "Survival Rate", "Transit (norm)", "Survival (norm)", "Low Churn (norm)",
        "Low Competition (norm)", "Opportunity Score", "Rank", "Tier", "Low sample?",
        "Sort key (helper)", "SQL vs Excel diff",
    ]
    _header(ws, 1, labels)
    first, last = 2, n + 1

    def rng(col: str) -> str:
        return f"${col}${first}:${col}${last}"

    for r in range(first, last + 1):
        d = f"Area_Data!{{}}{r}"
        f = {
            "A": f"={d.format('A')}",
            "B": f"={d.format('B')}",
            "C": f"=({d.format('I')}+{W['rail']}*{d.format('J')})/{d.format('C')}",
            "D": f"={d.format('E')}/{d.format('C')}",
            "E": f"=IF({d.format('D')}+{d.format('F')}=0,0,{d.format('F')}/({d.format('D')}+{d.format('F')}))",
            "F": f'=IF({d.format("G")}=0,"",{d.format("H")}/{d.format("G")})',
            "G": f"=IF(MAX({rng('C')})=MIN({rng('C')}),0.5,(C{r}-MIN({rng('C')}))/(MAX({rng('C')})-MIN({rng('C')})))",
            "H": f'=IF(F{r}="",0.5,IF(MAX({rng("F")})=MIN({rng("F")}),0.5,(F{r}-MIN({rng("F")}))/(MAX({rng("F")})-MIN({rng("F")}))))',
            "I": f"=1-IF(MAX({rng('E')})=MIN({rng('E')}),0.5,(E{r}-MIN({rng('E')}))/(MAX({rng('E')})-MIN({rng('E')})))",
            "J": f"=1-IF(MAX({rng('D')})=MIN({rng('D')}),0.5,(D{r}-MIN({rng('D')}))/(MAX({rng('D')})-MIN({rng('D')})))",
            "K": (
                f"=100*({W['transit']}*G{r}+{W['survival']}*H{r}+{W['churn']}*I{r}"
                f"+{W['competition']}*J{r})/{W['sum']}"
            ),
            "L": f"=RANK(K{r},{rng('K')},0)",
            "M": f'=IF(K{r}>={W["prime"]},"Prime",IF(K{r}>={W["strong"]},"Strong",IF(K{r}>={W["moderate"]},"Moderate","Low")))',
            "N": f'=IF({d.format("D")}<{W["min_active"]},"Yes","No")',
            "O": f"=K{r}+ROW()/1000000000",
            "P": f"=K{r}-{d.format('L')}",
        }
        fmts = {
            "C": "0.00", "D": "0.00", "E": "0.0%", "F": "0.0%", "G": "0.000", "H": "0.000",
            "I": "0.000", "J": "0.000", "K": "0.0", "L": "0", "O": "0.000000000", "P": "0.00;-0.00;-",
        }
        for col, formula in f.items():
            c = ws[f"{col}{r}"]
            c.value = formula
            c.font = LINK if col in {"A", "B"} else BODY
            c.number_format = fmts.get(col, "General")
            c.border = THIN
    ws.conditional_formatting.add(
        f"K{first}:K{last}",
        ColorScaleRule(start_type="min", start_color="F8696B", mid_type="percentile",
                       mid_value=50, mid_color="FFEB84", end_type="max", end_color="63BE7B"),
    )
    ws.freeze_panes = "C2"
    ws.column_dimensions["O"].hidden = False
    _widths(ws, [8, 26, 12, 14, 10, 10, 10, 10, 10, 12, 12, 7, 10, 10, 14, 11])


def _top15(wb: Workbook, n: int) -> None:
    ws = wb.create_sheet("Top_15")
    ws["A1"] = "Top 15 neighborhoods by Location Opportunity Score"
    ws["A1"].font = TITLE
    _header(ws, 3, ["Rank", "Neighborhood", "Score", "Tier", "Transit Index",
                    "Survival Rate", "Churn Rate", "Low sample?"])
    keys = f"Score!$O$2:$O${n + 1}"
    top = min(15, n)
    for k in range(1, top + 1):
        r = k + 3
        match = f"MATCH(LARGE({keys},{k}),{keys},0)"
        ws[f"A{r}"] = k
        ws[f"B{r}"] = f"=INDEX(Score!$B$2:$B${n + 1},{match})"
        ws[f"C{r}"] = f"=INDEX(Score!$K$2:$K${n + 1},{match})"
        ws[f"D{r}"] = f"=INDEX(Score!$M$2:$M${n + 1},{match})"
        ws[f"E{r}"] = f"=INDEX(Score!$C$2:$C${n + 1},{match})"
        ws[f"F{r}"] = f"=INDEX(Score!$F$2:$F${n + 1},{match})"
        ws[f"G{r}"] = f"=INDEX(Score!$E$2:$E${n + 1},{match})"
        ws[f"H{r}"] = f"=INDEX(Score!$N$2:$N${n + 1},{match})"
        for col, fmt in zip("ABCDEFGH", ["0", "@", "0.0", "@", "0.00", "0.0%", "0.0%", "@"], strict=True):
            ws[f"{col}{r}"].number_format = fmt
            ws[f"{col}{r}"].font = BODY if col == "A" else LINK
            ws[f"{col}{r}"].border = THIN

    chart = BarChart()
    chart.type = "bar"
    chart.style = 10
    chart.title = "Location Opportunity Score - Top 15"
    chart.y_axis.title = "Score (0-100)"
    chart.x_axis.scaling.orientation = "maxMin"
    data = Reference(ws, min_col=3, min_row=3, max_row=top + 3)
    cats = Reference(ws, min_col=2, min_row=4, max_row=top + 3)
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    chart.legend = None
    chart.height, chart.width = 10, 18
    chart.roundedCorners = False
    chart.x_axis.delete = False
    chart.y_axis.delete = False
    chart.title.overlay = False
    chart.y_axis.title.overlay = False
    ws.add_chart(chart, "J3")
    _widths(ws, [7, 26, 9, 11, 12, 12, 11, 11])


def build_workbook(ranking: pd.DataFrame, out_path: Path, as_of: str, sample: bool = False) -> Path:
    wb = Workbook()
    _how_to_use(wb, as_of, sample)
    _weights(wb)
    n = _area_data(wb, ranking)
    _score(wb, n)
    _top15(wb, n)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_path)
    print(f"[excel] wrote {out_path}")
    return out_path
