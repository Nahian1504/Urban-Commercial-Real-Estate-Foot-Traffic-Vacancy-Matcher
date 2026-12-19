-- Core tables (loaded from pandas)
DROP TABLE IF EXISTS location_opportunity;
DROP TABLE IF EXISTS area_transit_metrics;
DROP TABLE IF EXISTS area_business_metrics;
DROP TABLE IF EXISTS businesses;
DROP TABLE IF EXISTS transit_stops;
DROP TABLE IF EXISTS community_areas;
DROP TABLE IF EXISTS model_params;

-- One row per neighborhood (Chicago community area)
CREATE TABLE community_areas (
    area_number INTEGER PRIMARY KEY,
    community_name  VARCHAR(80) NOT NULL,
    area_sqkm  DOUBLE PRECISION NOT NULL,
    centroid_lat DOUBLE PRECISION,
    centroid_lon DOUBLE PRECISION
);

-- One row per storefront business location (account + site)
CREATE TABLE businesses (
    business_key  VARCHAR(40) PRIMARY KEY,
    business_name VARCHAR(200),
    address_clean  VARCHAR(200),
    zip_code VARCHAR(5),
    area_number INTEGER REFERENCES community_areas (area_number),
    community_name  VARCHAR(80),
    segment   VARCHAR(20),    
    opened_date  DATE,
    closed_date  DATE,
    is_active  INTEGER,         -- 1 = still licensed
    opened_in_window  INTEGER,         -- opened in last N years
    closed_in_window   INTEGER,         -- closed in last N years
    cohort_eligible INTEGER,         
    survived_n_years  INTEGER,         -- cohort member still open after N years
    years_operating  DOUBLE PRECISION,
    latitude  DOUBLE PRECISION,
    longitude   DOUBLE PRECISION
);

-- One row per boardable transit stop (bus stop or rail station)
CREATE TABLE transit_stops (
    stop_id  VARCHAR(20) PRIMARY KEY,
    stop_name  VARCHAR(200),
    stop_type VARCHAR(20),              
    area_number  INTEGER REFERENCES community_areas (area_number),
    latitude  DOUBLE PRECISION,
    longitude  DOUBLE PRECISION
);

-- Model parameters 
CREATE TABLE model_params (
    name  VARCHAR(40) PRIMARY KEY,
    value  DOUBLE PRECISION NOT NULL
);

CREATE INDEX idx_businesses_area ON businesses (area_number);
CREATE INDEX idx_stops_area  ON transit_stops (area_number);
