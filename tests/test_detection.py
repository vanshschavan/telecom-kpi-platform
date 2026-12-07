# tests/test_detection.py
import numpy as np
import pandas as pd

from ml.detect import badness, baseline_flags, learn_normal, to_alerts
from ml.evaluate import score_alerts


def make_cell_frame(days, seed):
    ts = pd.date_range('2026-11-02', periods=days * 96, freq='15min')
    rng = np.random.default_rng(seed)
    n = len(ts)
    return pd.DataFrame({
        'reading_ts': ts,
        'cell_id': 'C1',
        'dl_throughput_mbps': 40 + rng.normal(0, 1, n),
        'prb_util_pct': 50 + rng.normal(0, 2, n),
        'drop_rate_pct': 0.2 + np.abs(rng.normal(0, 0.05, n)),
        'latency_ms': 25 + rng.normal(0, 1, n),
        'active_users': 100 + rng.normal(0, 3, n),
    })


def test_baseline_flags_obvious_problems():
    df = pd.DataFrame({
        'prb_util_pct': [50, 97, 50, 50],
        'drop_rate_pct': [0.2, 0.2, 3.0, 0.2],
        'latency_ms': [30, 30, 30, 120],
        'dl_throughput_mbps': [40, 40, 40, 40],
    })
    assert baseline_flags(df).tolist() == [False, True, True, True]


def test_a_latency_spike_scores_high_and_normal_readings_do_not():
    typical, wobble = learn_normal(make_cell_frame(days=10, seed=0))
    test = make_cell_frame(days=2, seed=1)
    test.loc[10, 'latency_ms'] += 100
    bad = badness(test, typical, wobble)
    assert bad.loc[10, 'latency_ms'] > 10
    assert bad['latency_ms'].drop(10).max() < 6


def test_two_flagged_readings_make_one_alert_and_a_single_blip_is_ignored():
    ts = pd.date_range('2026-11-22', periods=8, freq='15min')
    df = pd.DataFrame({'cell_id': 'C1', 'reading_ts': ts})
    flag = pd.Series([False, True, True, False, False, False, True, False])
    alerts = to_alerts(df, flag)
    assert len(alerts) == 1
    assert alerts.iloc[0]['n_flagged'] == 2


def test_scoring_counts_detection_delay_and_false_alarms():
    faults = pd.DataFrame({
        'fault_id': ['F1', 'F2'],
        'cell_id': ['C1', 'C2'],
        'fault_type': ['congestion', 'interference'],
        'start_ts': pd.to_datetime(['2026-11-22 10:00', '2026-11-22 12:00']),
        'end_ts': pd.to_datetime(['2026-11-22 11:00', '2026-11-22 13:00']),
        'severity': [0.9, 0.4],
    })
    alerts = pd.DataFrame({
        'cell_id': ['C1', 'C3'],
        'alert_start': pd.to_datetime(['2026-11-22 10:15', '2026-11-22 20:00']),
        'alert_end': pd.to_datetime(['2026-11-22 10:45', '2026-11-22 20:30']),
        'n_flagged': [3, 3],
    })
    summary, _ = score_alerts(alerts, faults, pd.Timestamp('2026-11-22'), pd.Timestamp('2026-11-23'))
    assert summary['faults caught (recall %)'] == 50.0      # F1 found, F2 missed
    assert summary['real alerts (precision %)'] == 50.0     # one of two alerts was real
    assert summary['median delay (min)'] == 30.0            # confirmed 10:30, fault began 10:00
    assert summary['false alarms per day'] == 1.0