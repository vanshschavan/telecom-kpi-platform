SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema IN ('raw', 'ml')
ORDER BY table_schema, table_name;

--after step 5.9--
INSERT INTO raw.kpi_readings (reading_ts, cell_id, prb_util_pct, source_file)
VALUES ('2026-11-01 00:00', 'MUM0000', 150, 'manual_test');


--after running above step but there are some steps to be executed in the terminal first--
DELETE FROM raw.kpi_readings WHERE source_file = 'manual_test';

--after above step--
SELECT count(*) FROM marts.fct_cell_kpi_15min;

--after above step--
SELECT * FROM marts.mart_site_health_daily ORDER BY pct_intervals_congested DESC LIMIT 10;