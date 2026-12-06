# ml/evaluate.py - the scoreboard. Compares both alarms with the planted-fault answer key.
# Run:  python -m ml.evaluate --start 2026-11-15 --end 2026-12-01

import argparse
from pathlib import Path

import pandas as pd
from sqlalchemy import text

from db import get_engine


def score_alerts(alerts, faults, start, end):
    # Judge a set of alerts against the planted faults that began between start and end.
    f = faults[(faults['start_ts'] >= start) & (faults['start_ts'] < end)].copy()
    alerts = alerts.reset_index(drop=True)
    alerts['alert_id'] = alerts.index
    m = alerts.merge(f, on='cell_id')
    # An alert matches a fault if their time windows overlap (fault window plus 30 minutes).
    m = m[(m['alert_start'] <= m['end_ts'] + pd.Timedelta(minutes=30))
          & (m['alert_end'] >= m['start_ts'])]
    # An alert is only confirmed on its 2nd flagged reading, 15 minutes after it starts.
    confirmed = m.groupby('fault_id')['alert_start'].min() + pd.Timedelta(minutes=15)
    f['found'] = f['fault_id'].isin(confirmed.index)
    f['delay_min'] = (f['fault_id'].map(confirmed) - f['start_ts']).dt.total_seconds() / 60
    real = m['alert_id'].nunique()
    days = max((end - start).days, 1)
    summary = {
        'faults planted': len(f),
        'alerts raised': len(alerts),
        'faults caught (recall %)': round(100 * f['found'].mean(), 1),
        'real alerts (precision %)': round(100 * real / len(alerts), 1) if len(alerts) else 0,
        'false alarms per day': round((len(alerts) - real) / days, 1),
        'median delay (min)': round(f['delay_min'].clip(lower=0).median(), 1),
    }
    return summary, f


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--start', required=True)
    parser.add_argument('--end', required=True)
    args = parser.parse_args()
    start, end = pd.Timestamp(args.start), pd.Timestamp(args.end)

    engine = get_engine()
    faults = pd.read_sql(text('select * from staging.stg_fault_labels'), engine)
    alerts = pd.read_sql(
        text('select * from ml.alerts where alert_start >= :s and alert_start < :e'),
        engine, params={'s': args.start, 'e': args.end})

    overall, by_subtlety = {}, {}
    for name in ['baseline', 'isolation_forest']:
        summary, f = score_alerts(alerts[alerts['detector'] == name], faults, start, end)
        overall[name] = summary
        f['subtlety'] = pd.cut(f['severity'], [0, 0.5, 0.75, 1.01], right=False,
                               labels=['subtle', 'medium', 'obvious'])
        by_subtlety[name] = (100 * f.groupby('subtlety', observed=False)['found'].mean()).round(1)

    report = 'EVALUATION {} to {}\n\n{}\n\nFAULTS CAUGHT (%) BY HOW SUBTLE THE FAULT WAS\n{}'.format(
        args.start, args.end, pd.DataFrame(overall).to_string(), pd.DataFrame(by_subtlety).to_string())
    print(report)
    Path('docs').mkdir(exist_ok=True)
    Path('docs/results_{}_to_{}.txt'.format(args.start, args.end)).write_text(report, encoding='utf-8')


if __name__ == '__main__':
    main()