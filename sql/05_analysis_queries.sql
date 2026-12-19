-- Business questions answered with SQL.
-- @query top_10_opportunity_areas
SELECT opportunity_rank, community_name, opportunity_score, opportunity_tier,
       bus_stops, rail_stations, survival_rate, churn_rate, active_food_bev
FROM location_opportunity
WHERE low_sample_flag = 0
ORDER BY opportunity_rank
LIMIT 10;

-- @query hidden_gems_high_survival_low_competition
-- Neighborhoods where new businesses survive above the city median but food & beverage competition is below the median.
WITH ranked AS (
    SELECT lo.*,
           PERCENT_RANK() OVER (ORDER BY survival_rate) AS survival_pct,
           PERCENT_RANK() OVER (ORDER BY competition_density) AS competition_pct
    FROM location_opportunity lo
    WHERE survival_rate IS NOT NULL
)
SELECT community_name, survival_rate, competition_density, transit_access_index, opportunity_score
FROM ranked
WHERE survival_pct >= 0.5 AND competition_pct < 0.5
ORDER BY opportunity_score DESC;

-- @query red_flags_transit_rich_but_high_churn
-- Busy transit areas where storefronts still close quickly: high rent risk?
WITH ranked AS (
    SELECT lo.*,
           PERCENT_RANK() OVER (ORDER BY transit_access_index) AS transit_pct,
           PERCENT_RANK() OVER (ORDER BY churn_rate) AS churn_pct
    FROM location_opportunity lo
)
SELECT community_name, transit_access_index, churn_rate, closures_window, opportunity_score
FROM ranked
WHERE transit_pct >= 0.75 AND churn_pct >= 0.75
ORDER BY churn_rate DESC;

-- @query tier_summary
SELECT opportunity_tier,
       COUNT(*)  AS neighborhoods,
       AVG(opportunity_score) AS avg_score,
       SUM(bus_stops + rail_stations) AS transit_stops,
       SUM(active_businesses) AS active_businesses
FROM location_opportunity
GROUP BY opportunity_tier
ORDER BY avg_score DESC;
