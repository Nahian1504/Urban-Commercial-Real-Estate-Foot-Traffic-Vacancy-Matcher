-- Join business survival with transit density and rank neighborhoods.
-- Each metric is min-max normalised to 0-1 across all neighborhoods:
--     norm(x) = (x - MIN(x)) / (MAX(x) - MIN(x))
-- "Bad" metrics are inverted (1 - norm).
-- Location Opportunity Score = 100 * (w_transit*transit + w_survival*survival
--     + w_churn*(1-churn) + w_competition*(1-competition)) / (sum of weights)
DROP TABLE IF EXISTS location_opportunity;

CREATE TABLE location_opportunity AS
WITH joined AS (
    SELECT
        ca.area_number,
        ca.community_name,
        ca.area_sqkm,
        ca.centroid_lat,
        ca.centroid_lon,
        bm.businesses_tracked,
        bm.active_businesses,
        bm.active_food_bev,
        bm.active_retail,
        bm.openings_window,
        bm.closures_window,
        bm.cohort_size,
        bm.cohort_survivors,
        bm.avg_years_before_close,
        bm.survival_rate,
        COALESCE(bm.churn_rate, 0)  AS churn_rate,
        bm.net_growth_rate,
        tm.bus_stops,
        tm.rail_stations,
        tm.transit_access_index,
        bm.active_food_bev * 1.0 / ca.area_sqkm AS competition_density
    FROM community_areas ca
    JOIN area_business_metrics bm ON bm.area_number = ca.area_number
    JOIN area_transit_metrics  tm ON tm.area_number = ca.area_number
),
bounds AS (
    SELECT
        j.*,
        MIN(transit_access_index) OVER () AS t_min, MAX(transit_access_index) OVER () AS t_max,
        MIN(survival_rate)  OVER () AS s_min, MAX(survival_rate)   OVER () AS s_max,
        MIN(churn_rate)  OVER () AS c_min, MAX(churn_rate)  OVER () AS c_max,
        MIN(competition_density)  OVER () AS d_min, MAX(competition_density)  OVER () AS d_max
    FROM joined j
),
normalised AS (
    SELECT
        b.*,
        COALESCE((transit_access_index - t_min) / NULLIF(t_max - t_min, 0), 0.5) AS transit_norm,
        -- Areas with no survival cohort - 0.5
        COALESCE((survival_rate - s_min) / NULLIF(s_max - s_min, 0), 0.5)   AS survival_norm,
        1 - COALESCE((churn_rate - c_min) / NULLIF(c_max - c_min, 0), 0.5)   AS low_churn_norm,
        1 - COALESCE((competition_density - d_min) / NULLIF(d_max - d_min, 0), 0.5)  AS low_competition_norm
    FROM bounds b
),
w AS (
    SELECT
        MAX(CASE WHEN name = 'w_transit'  THEN value END) AS w_transit,
        MAX(CASE WHEN name = 'w_survival'  THEN value END) AS w_survival,
        MAX(CASE WHEN name = 'w_churn'  THEN value END) AS w_churn,
        MAX(CASE WHEN name = 'w_competition' THEN value END) AS w_competition,
        MAX(CASE WHEN name = 'min_active_businesses' THEN value END) AS min_active,
        MAX(CASE WHEN name = 'tier_prime'  THEN value END) AS tier_prime,
        MAX(CASE WHEN name = 'tier_strong'  THEN value END) AS tier_strong,
        MAX(CASE WHEN name = 'tier_moderate'  THEN value END) AS tier_moderate
    FROM model_params
),
scored AS (
    SELECT
        n.*,
        100.0 * (w.w_transit  * n.transit_norm
               + w.w_survival  * n.survival_norm
               + w.w_churn  * n.low_churn_norm
               + w.w_competition * n.low_competition_norm)
             / (w.w_transit + w.w_survival + w.w_churn + w.w_competition) AS opportunity_score,
        CASE WHEN n.active_businesses < w.min_active THEN 1 ELSE 0 END AS low_sample_flag,
        w.tier_prime, w.tier_strong, w.tier_moderate
    FROM normalised n
    CROSS JOIN w
)
SELECT
    area_number, community_name, area_sqkm, centroid_lat, centroid_lon,
    businesses_tracked, active_businesses, active_food_bev, active_retail,
    openings_window, closures_window, cohort_size, cohort_survivors,
    avg_years_before_close, survival_rate, churn_rate, net_growth_rate,
    bus_stops, rail_stations, transit_access_index, competition_density,
    transit_norm, survival_norm, low_churn_norm, low_competition_norm,
    opportunity_score,
    RANK() OVER (ORDER BY opportunity_score DESC) AS opportunity_rank,
    CASE
        WHEN opportunity_score >= tier_prime  THEN 'Prime'
        WHEN opportunity_score >= tier_strong  THEN 'Strong'
        WHEN opportunity_score >= tier_moderate THEN 'Moderate'
        ELSE 'Low'
    END AS opportunity_tier,
    low_sample_flag
FROM scored;
