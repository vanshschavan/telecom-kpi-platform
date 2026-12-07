# scripts/export_for_dashboard.py
# Saves small CSV copies of the tables the dashboard shows.
# Run:  python -m scripts.export_for_dashboard --start 2026-11-15 --end 2026-12-01

import argparse
from pathlib import Path

import pandas as pd
from sqlalchemy import text

from db import get_engine

QUERIES = {
    'readings': '''select reading_ts, cell_id, dl_throughput_mbps, prb_util_pct,
                          drop_rate_pct, latency_ms, active_users
                   from marts.fct_cell_kpi_15min
                   where reading_ts >= :s and reading_ts < :e''',
    'site_daily': 'select * from marts.mart_site_health_daily where reading_date >= :s and reading_date < :e',
    'alerts': "select * from ml.alerts where detector = 'isolation_forest' and alert_start >= :s and alert_start < :e",
    'faults': 'select * from staging.stg_fault_labels where start_ts >= :s and start_ts < :e',
}

parser = argparse.ArgumentParser()
parser.add_argument('--start', required=True)
parser.add_argument('--end', required=True)
args = parser.parse_args()

out = Path('dashboard/snapshot')
out.mkdir(parents=True, exist_ok=True)
engine = get_engine()
for name, sql in QUERIES.items():
    df = pd.read_sql(text(sql), engine, params={'s': args.start, 'e': args.end})
    df.to_csv(out / (name + '.csv.gz'), index=False)
    print(name, len(df), 'rows')