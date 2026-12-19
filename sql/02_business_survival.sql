-- Business openings, closures, churn and N-year survival per neighborhood.
DROP TABLE IF EXISTS area_business_metrics;

CREATE TABLE area_business_metrics AS
WITH per_area AS (
    SELECT
        b.area_number,
        COUNT(*)  AS businesses_tracked,
        SUM(b.is_active) AS active_businesses,
        SUM(CASE WHEN b.is_active = 1 AND b.segment = 'Food & Beverage'
                 THEN 1 ELSE 0 END)   AS active_food_bev,
        SUM(CASE WHEN b.is_active = 1 AND b.segment = 'Retail'
                 THEN 1 ELSE 0 END)  AS active_retail,
        SUM(b.opened_in_window)   AS openings_window,
        SUM(b.closed_in_window)    AS closures_window,
        SUM(b.cohort_eligible)   AS cohort_size,
        SUM(b.survived_n_years)    AS cohort_survivors,
        AVG(CASE WHEN b.is_active = 0 THEN b.years_operating END)  AS avg_years_before_close
    FROM businesses b
    GROUP BY b.area_number
)
SELECT
    ca.area_number,
    ca.community_name,
    COALESCE(p.businesses_tracked, 0)  AS businesses_tracked,
    COALESCE(p.active_businesses, 0)   AS active_businesses,
    COALESCE(p.active_food_bev, 0) AS active_food_bev,
    COALESCE(p.active_retail, 0) AS active_retail,
    COALESCE(p.openings_window, 0)  AS openings_window,
    COALESCE(p.closures_window, 0)  AS closures_window,
    COALESCE(p.cohort_size, 0)  AS cohort_size,
    COALESCE(p.cohort_survivors, 0)  AS cohort_survivors,
    p.avg_years_before_close,
    -- N-year survival rate of the opening cohort 
    p.cohort_survivors * 1.0 / NULLIF(p.cohort_size, 0)  AS survival_rate,
    -- Churn: Share of businesses present during the window that closed
    p.closures_window * 1.0 / NULLIF(p.active_businesses + p.closures_window, 0) AS churn_rate,
    -- Net growth: (openings - closures) relative to the current base
    (p.openings_window - p.closures_window) * 1.0 / NULLIF(p.active_businesses, 0) AS net_growth_rate
FROM community_areas ca
LEFT JOIN per_area p ON p.area_number = ca.area_number;
