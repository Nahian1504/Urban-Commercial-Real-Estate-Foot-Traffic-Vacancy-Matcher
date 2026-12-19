-- Transit stops per neighborhood and a weighted transit-access index.
--   transit_access_index = (bus stops + rail_weight * rail stations) / km2
DROP TABLE IF EXISTS area_transit_metrics;

CREATE TABLE area_transit_metrics AS
WITH stop_counts AS (
    SELECT
        area_number,
        SUM(CASE WHEN stop_type = 'Bus Stop' THEN 1 ELSE 0 END) AS bus_stops,
        SUM(CASE WHEN stop_type = 'Rail Station' THEN 1 ELSE 0 END) AS rail_stations
    FROM transit_stops
    GROUP BY area_number
),
params AS (
    SELECT value AS rail_weight FROM model_params WHERE name = 'rail_station_weight'
)
SELECT
    ca.area_number,
    ca.area_sqkm,
    COALESCE(sc.bus_stops, 0) AS bus_stops,
    COALESCE(sc.rail_stations, 0) AS rail_stations,
    COALESCE(sc.bus_stops, 0) * 1.0 / ca.area_sqkm AS bus_stops_per_sqkm,
    (COALESCE(sc.bus_stops, 0) + p.rail_weight * COALESCE(sc.rail_stations, 0))
        / ca.area_sqkm  AS transit_access_index
FROM community_areas ca
CROSS JOIN params p
LEFT JOIN stop_counts sc ON sc.area_number = ca.area_number;
