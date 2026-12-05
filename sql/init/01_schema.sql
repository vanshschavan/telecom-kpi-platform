-- Schemas are like folders inside the database.
CREATE SCHEMA IF NOT EXISTS raw;   -- data exactly as it arrived, never edited
CREATE SCHEMA IF NOT EXISTS ml;    -- results written by the anomaly detector

-- One row per cell (phone tower).
CREATE TABLE IF NOT EXISTS raw.cells (
    cell_id      text,
    site_id      text,
    area_type    text,
    technology   text,
    latitude     double precision,
    longitude    double precision,
    base_users   double precision
);

-- The big table: one row per cell per 15 minutes.
CREATE TABLE IF NOT EXISTS raw.kpi_readings (
    reading_ts          timestamp,
    cell_id             text,
    dl_throughput_mbps  double precision,
    prb_util_pct        double precision,
    drop_rate_pct       double precision,
    latency_ms          double precision,
    active_users        double precision,
    source_file         text,
    loaded_at           timestamptz DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_raw_kpi_ts ON raw.kpi_readings (reading_ts);

-- The answer key: which faults were planted, where and when.
CREATE TABLE IF NOT EXISTS raw.fault_labels (
    fault_id    text PRIMARY KEY,
    cell_id     text,
    fault_type  text,
    start_ts    timestamp,
    end_ts      timestamp,
    severity    double precision
);

-- A receipt for every file loaded, so loading twice does nothing bad.
CREATE TABLE IF NOT EXISTS raw.ingestion_log (
    source_file  text PRIMARY KEY,
    row_count    integer,
    loaded_at    timestamptz DEFAULT now()
);