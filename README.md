# Chicago Retail Location Opportunity Matcher

Choosing a storefront location is a long-term, high-cost decision for retail and food & beverage brands. This project ranks Chicago's 77 community areas for new storefronts. It combines three signals:

- **Business survival and churn**, from 321,442 City of Chicago business-license records
- **Public transit access**, from 10,801 CTA bus stops and 'L' stations
- **Competition**, measured as active food & beverage businesses per km²

These are merged into a weighted **Location Opportunity Score (0–100)**. The research question is:

*Which Chicago neighborhoods offer the best combination of transit-driven foot traffic, durable business survival and manageable competition for a new storefront?*

The analysis uses Python (pandas, shapely) for cleaning and spatial joins, SQL for modelling and ranking, Excel for a weighted scenario model, and Tableau Public for the interactive dashboard.

## Dashboard

**[View the interactive dashboard on Tableau Public](https://public.tableau.com/app/profile/nahian.tasnim2112/viz/ChicagoRetailLocationOpportunityMatcher/ChicagoRetailLocationOpportunity)**

[![Dashboard](docs/images/dashboard.png)](https://public.tableau.com/app/profile/nahian.tasnim2112/viz/ChicagoRetailLocationOpportunityMatcher/ChicagoRetailLocationOpportunity)

The dashboard shows a dual-layer map (Neighborhood scores with every bus stop and 'L' station on top), the top 15 neighborhoods, a transit vs churn quadrant analysis, and weight parameters for what-if analysis.

## Data (Public)

| Dataset | Publisher | Use |
|---|---|---|
| [Business Licenses](https://data.cityofchicago.org/d/r5kz-chrr) (2012 to present) | City of Chicago Data Portal | Openings, renewals, cancellations and lapses per storefront |
| [Boundaries – Community Areas](https://data.cityofchicago.org/d/igwz-8jzy) | City of Chicago Data Portal | Unit of analysis, area (km²) |
| [CTA GTFS feed](https://www.transitchicago.com/developers/gtfs/) (`stops.txt`) | Chicago Transit Authority | Bus stop and 'L' station coordinates |

| Processed volume | Count |
|---|---:|
| License records | 321,442 |
| Retail and food & beverage storefront locations | 92,939 (29,253 active) |
| Transit stops | 10,801 (10,658 bus stops, 143 'L' stations) |
| Community areas scored | 77 (74 with a reliable sample) |



## Methodology

### Pipeline

![Pipeline](docs/images/pipeline.png)

| Stage | Tool | Description |
|---|---|---|
| Cleaning | Python (pandas) | Standardise addresses, ZIP codes and neighborhood names. Keep retail and food & beverage license types. Collapse license renewals into one record per storefront (`account_number + site_number`). |
| Spatial join | Python (shapely) | Assign transit stops, and businesses without a community area, to neighborhoods by point-in-polygon. Compute area in km². |
| Modelling | SQL (SQLite) | Compute survival, churn, transit density and competition per neighborhood. Normalise, score and rank them with CTEs and window functions. |
| Scenario model | Excel | Formula-driven scoring workbook with adjustable weights, reconciled to the SQL output. |
| Visualisation | Tableau Public | Dual-layer map (score polygons and transit stops), ranking, quadrant analysis and what-if weight parameters. |

### Business lifecycle definitions

- **Opening:** A license application of type `ISSUE` or `C_LOC` (change of location).
- **Closure:** A license cancelled (`AAC`) or revoked (`REV`), or expired for more than 90 days without renewal.
- **Active:** Neither closed nor lapsed on the analysis date.

### Metrics

| Metric | Definition | Direction |
|---|---|---|
| Transit Access Index | (bus stops + 4 × rail stations) / km² | Higher is better |
| 3-year Survival Rate | Share of storefronts opened 3–6 years before the analysis date that were still licensed 3 years after opening | Higher is better |
| Churn Rate | Closures in the last 3 years / (active + closures) | Lower is better |
| Competition Density | Active food & beverage storefronts / km² | Lower is better |

### Location Opportunity Score

Each metric is min–max normalised to [0, 1] across neighborhoods. Churn and competition are inverted (1 − x), so higher always means better.

$$
\text{Score} = 100 \times \big(0.40\,T + 0.25\,S + 0.20\,(1-C) + 0.15\,(1-D)\big)
$$

where *T* = transit, *S* = survival, *C* = churn and *D* = competition density.

**Tiers:** Prime ≥ 70 · Strong ≥ 50 · Moderate ≥ 30 · Low < 30. Areas with fewer than 15 active storefronts are flagged as low sample.

## Results

### Top 10 neighborhoods

| Rank | Neighborhood | Score | Tier | Bus + 'L' stops | 3-yr survival | Churn | Active F&B |
|---:|---|---:|---|---|---:|---:|---:|
| 1 | Logan Square | 70.7 | Prime | 224 + 3 | 69% | 22% | 423 |
| 2 | Uptown | 70.6 | Prime | 176 + 3 | 62% | 24% | 231 |
| 3 | Washington Park | 70.5 | Prime | 102 + 1 | 63% | 23% | 35 |
| 4 | Edgewater | 69.4 | Strong | 117 + 4 | 59% | 21% | 229 |
| 5 | McKinley Park | 68.8 | Strong | 82 + 1 | 59% | 20% | 59 |
| 6 | Brighton Park | 68.4 | Strong | 143 + 1 | 68% | 22% | 136 |
| 7 | Portage Park | 68.4 | Strong | 244 + 0 | 70% | 26% | 200 |
| 8 | Lake View | 68.3 | Strong | 215 + 7 | 69% | 26% | 626 |
| 9 | Fuller Park | 68.0 | Strong | 44 + 2 | 67% | 29% | 25 |
| 10 | North Center | 67.4 | Strong | 113 + 2 | 65% | 22% | 194 |

Tier distribution: 3 Prime, 57 Strong, 17 Moderate.

### Key findings

1. **Logan Square is the most balanced location.** It pairs strong transit coverage with 69% three-year survival and below-average churn.
2. **The leading neighborhoods are closely matched.** Only 3.3 points separate rank 1 from rank 10, so the final shortlist depends on brand priorities. The dashboard's weight parameters let users test this directly.
3. **Transit access alone does not predict success.** The Loop has the highest transit index (48.4), but 33% churn (1,161 closures in three years) places it outside the top 10. East Garfield Park, North Lawndale, Woodlawn, Grand Boulevard and Douglas follow the same pattern: Transit index above 25 and churn above 30%.
4. **Competition separates otherwise similar areas.** Lake View has the most 'L' stations in the top 10 and 69% survival, but 626 active food & beverage businesses lower its rank to eighth.
5. **Under-served opportunities:** Washington Park (63% survival, 35 competitors), Oakland (75% survival, 1.3 competitors per km²) and Avalon Park (71% survival) combine above-median survival with below-median competition.

## Limitations

- Transit stop counts are a proxy for foot traffic. Ridership is not modelled.
- License data records *that* a business closed, not *why*.
- Community areas are coarse spatial units, so conditions vary within each one.
- Rent, vacancy and demographic data are not included.
- Min–max normalisation is sensitive to outliers such as the Loop.

## How to reproduce

```bash
git clone https://github.com/Nahian1504/Urban-Commercial-Real-Estate-Foot-Traffic-Vacancy-Matcher.git
cd Urban-Commercial-Real-Estate-Foot-Traffic-Vacancy-Matcher
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m src.download_data        # Download the public datasets
python run_pipeline.py             # Clean, model, score and export
pytest                             # Run the test suite
```

Outputs are written to `outputs/chicago/`: the SQLite database, ranking CSVs, the Excel scoring model and the Tableau extracts.

## Repository structure

```
├── src/                 # Python: download, cleaning, spatial join, exports
├── sql/                 # Schema, survival/churn, transit density, ranking, analysis queries
├── tests/               # Unit and end-to-end tests
├── data/sample/         # Small synthetic dataset for tests and CI
├── docs/images/         # Dashboard screenshot and pipeline diagram
├── .github/workflows/   # Continuous integration
├── run_pipeline.py
└── requirements.txt
```

---

**Author:** Nahian Tasnim · [Tableau Public](https://public.tableau.com/app/profile/nahian.tasnim2112) · Licensed under the [MIT License](LICENSE)