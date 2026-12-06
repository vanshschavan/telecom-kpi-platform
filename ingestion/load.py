# ingestion/load.py
# Loads the simulator's CSV files into Postgres. Safe to run twice.
# Run:  python -m ingestion.load

import argparse
from curses import raw
from pathlib import Path

import pandas as pd
from sqlalchemy import text

from db import get_engine


def load_file(engine, path, table):
    # Put one CSV file into raw.<table>, unless this file was loaded before.
    with engine.begin() as conn:    # one transaction: everything is saved, or nothing is
        already = conn.execute(
            text('select 1 from raw.ingestion_log where source_file = :f'), {'f': path.name}
        ).first()
        if already:
            print('skip', path.name, '(already loaded)')
            return
        df = pd.read_csv(path)
        if table == 'kpi_readings':
            df['source_file'] = path.name    # remember which file each row came from
        df.to_sql(table, conn, schema='raw', if_exists='append', index=False,
                  chunksize=5000, method='multi')
        conn.execute(
            text('insert into raw.ingestion_log (source_file, row_count) values (:f, :n)'),
            {'f': path.name, 'n': len(df)},
        )
        print('loaded', path.name, '-', len(df), 'rows')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--raw-dir', default='data/raw')
    parser.add_argument('--date', default='*', help='one day such as 2026-11-01 (default: all days)')
    args = parser.parse_args()

    raw = Path(args.raw_dir)
    engine = get_engine()
    load_file(engine, raw / 'cells.csv', 'cells')
    for f in sorted((raw / 'faults').glob('faults_' + args.date + '_*.csv')):
        load_file(engine, f, 'fault_labels')
    for f in sorted((raw / 'kpi').glob('kpi_' + args.date + '.csv')):
        load_file(engine, f, 'kpi_readings')


if __name__ == '__main__':
    main()

#Query1
SELECT count(*) AS total_rows,
       count(DISTINCT cell_id) AS cells,
       min(reading_ts) AS first_reading,
       max(reading_ts) AS last_reading
FROM raw.kpi_readings;

#Query2
SELECT count(*) - count(DISTINCT (reading_ts, cell_id)) AS duplicate_rows
FROM raw.kpi_readings;

#Query3
SELECT count(*) FILTER (WHERE prb_util_pct IS NULL) AS missing_prb,
       count(*) FILTER (WHERE latency_ms IS NULL) AS missing_latency
FROM raw.kpi_readings;

#Query4
SELECT fault_type, count(*) AS faults
FROM raw.fault_labels
GROUP BY fault_type
ORDER BY faults DESC;