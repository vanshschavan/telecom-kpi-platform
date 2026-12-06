# ml/detect.py - the detector. Only maths in here; nothing talks to the database.
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

KPIS = ['dl_throughput_mbps', 'prb_util_pct', 'drop_rate_pct', 'latency_ms', 'active_users']


def baseline_flags(df):
    # Alarm 1: the fixed rule. True when ANY limit is crossed.
    return ((df['prb_util_pct'] >= 95) | (df['drop_rate_pct'] > 2)
            | (df['latency_ms'] > 80) | (df['dl_throughput_mbps'] < 5))


def learn_normal(train):
    # For each cell and hour of the day: the typical value of each KPI (the median)
    # and how much it normally wobbles around it.
    t = train.assign(hour=train['reading_ts'].dt.hour)
    typical = t.groupby(['cell_id', 'hour'])[KPIS].median()
    keys = pd.MultiIndex.from_arrays([t['cell_id'], t['hour']])
    gap = (t[KPIS] - typical.reindex(keys).to_numpy()).abs()
    wobble = gap.groupby([t['cell_id'], t['hour']]).median() * 1.4826
    wobble = np.maximum(wobble, 0.02 * typical.abs() + 0.001)    # never divide by about zero
    return typical, wobble


def badness(df, typical, wobble):
    # How many 'normal wobbles' is each reading from its own cell's normal?
    # Only the direction that hurts customers counts.
    keys = pd.MultiIndex.from_arrays([df['cell_id'], df['reading_ts'].dt.hour])
    z = (df[KPIS].to_numpy() - typical.reindex(keys).to_numpy()) / wobble.reindex(keys).to_numpy()
    z = pd.DataFrame(np.clip(z, -15, 15), columns=KPIS, index=df.index).fillna(0)
    z['dl_throughput_mbps'] = -z['dl_throughput_mbps']        # slow speed is bad
    z['active_users'] = z['active_users'].abs()               # a crowd, or suddenly nobody
    return z.clip(lower=0)


def fit_forest(bad):
    return IsolationForest(n_estimators=100, random_state=42).fit(bad)


def strangeness(forest, bad):
    return -forest.score_samples(bad)          # higher = stranger


def to_alerts(df, flag, bad=None):
    # Join neighbouring flagged readings of one cell into one alert.
    # Keep only alerts with 2 or more flagged readings.
    cols = ['cell_id', 'alert_start', 'alert_end', 'n_flagged', 'top_kpis']
    f = df.loc[flag, ['cell_id', 'reading_ts']].sort_values(['cell_id', 'reading_ts'])
    if f.empty:
        return pd.DataFrame(columns=cols)
    gap = f.groupby('cell_id')['reading_ts'].diff()
    f['alert_id'] = (gap.isna() | (gap > pd.Timedelta(minutes=30))).cumsum()
    alerts = f.groupby('alert_id').agg(
        cell_id=('cell_id', 'first'), alert_start=('reading_ts', 'min'),
        alert_end=('reading_ts', 'max'), n_flagged=('reading_ts', 'size'))
    if bad is not None:        # which two KPIs looked worst during each alert?
        worst = bad.loc[f.index].groupby(f['alert_id']).mean()
        alerts['top_kpis'] = worst.apply(lambda r: ', '.join(r.nlargest(2).index), axis=1)
    return alerts[alerts['n_flagged'] >= 2].reset_index(drop=True)