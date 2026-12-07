# ml/run.py - train the detector, or score days with it.
# Train:  python -m ml.run train --start 2026-11-01 --end 2026-11-15
# Score:  python -m ml.run score --start 2026-11-01 --end 2026-12-01

import argparse
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sqlalchemy import text

from db import get_engine
from ml.detect import (
    KPIS,
    badness,
    baseline_flags,
    fit_forest,
    learn_normal,
    strangeness,
    to_alerts,
)

MODEL_FILE = Path('models/detector.joblib')


def read_kpis(engine, start, end):
    query = text('''select reading_ts, cell_id, dl_throughput_mbps, prb_util_pct,
                           drop_rate_pct, latency_ms, active_users
                    from marts.fct_cell_kpi_15min
                    where reading_ts >= :s and reading_ts < :e
                    order by cell_id, reading_ts''')
    df = pd.read_sql(query, engine, params={'s': start, 'e': end})
    df[KPIS] = df.groupby('cell_id')[KPIS].ffill(limit=2)    # patch tiny gaps with the last value
    return df


def train(args):
    df = read_kpis(get_engine(), args.start, args.end)
    typical, wobble = learn_normal(df)
    bad = badness(df, typical, wobble)
    forest = fit_forest(bad)
    threshold = float(np.quantile(strangeness(forest, bad), 0.99))   # flag the strangest 1%
    MODEL_FILE.parent.mkdir(exist_ok=True)
    joblib.dump({'typical': typical, 'wobble': wobble, 'forest': forest,
                 'threshold': threshold}, MODEL_FILE)
    print('model saved to', MODEL_FILE, '| threshold', round(threshold, 3))


def score(args):
    engine = get_engine()
    model = joblib.load(MODEL_FILE)
    df = read_kpis(engine, args.start, args.end)
    bad = badness(df, model['typical'], model['wobble'])

    base = to_alerts(df, baseline_flags(df))
    base['detector'] = 'baseline'
    smart = to_alerts(df, strangeness(model['forest'], bad) >= model['threshold'], bad)
    smart['detector'] = 'isolation_forest'
    alerts = pd.concat([base, smart], ignore_index=True)

    with engine.begin() as conn:      # delete-then-insert in one go, so reruns are safe
        conn.execute(text('''create table if not exists ml.alerts (
            detector text, cell_id text, alert_start timestamp, alert_end timestamp,
            n_flagged integer, top_kpis text)'''))
        conn.execute(text('delete from ml.alerts where alert_start >= :s and alert_start < :e'),
                     {'s': args.start, 'e': args.end})
        alerts.to_sql('alerts', conn, schema='ml', if_exists='append', index=False)
    print(alerts.groupby('detector').size().to_string())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['train', 'score'])
    parser.add_argument('--start', required=True)
    parser.add_argument('--end', required=True)
    args = parser.parse_args()
    train(args) if args.command == 'train' else score(args)