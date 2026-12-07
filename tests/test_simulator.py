# tests/test_simulator.py
import numpy as np
import pandas as pd

from simulator.generate import STEPS_PER_DAY, build_cells, simulate


def run(n_cells=5, days=2, seed=1, fault_prob=0.0):
    cells = build_cells(n_cells)
    ts = pd.date_range('2026-11-01', periods=days * STEPS_PER_DAY, freq='15min')
    return simulate(cells, ts, np.random.default_rng(seed), fault_prob)


def test_one_reading_per_cell_per_interval_after_removing_duplicates():
    df, _ = run()
    assert len(df.drop_duplicates(['reading_ts', 'cell_id'])) == 5 * 2 * STEPS_PER_DAY


def test_values_are_physically_possible():
    df, _ = run()
    assert df['prb_util_pct'].dropna().between(0, 100).all()
    assert (df['latency_ms'].dropna() > 0).all()
    assert (df['drop_rate_pct'].dropna() >= 0).all()


def test_same_seed_gives_same_data():
    a, _ = run(seed=7)
    b, _ = run(seed=7)
    pd.testing.assert_frame_equal(a, b)


def test_faults_are_planted_with_valid_fields():
    _, faults = run(fault_prob=1.0)
    assert len(faults) == 5 * 2            # one fault per cell per day
    assert faults['severity'].between(0.3, 1.0).all()
    assert (faults['end_ts'] >= faults['start_ts']).all()
    assert faults['fault_id'].is_unique


def test_no_faults_when_probability_is_zero():
    _, faults = run(fault_prob=0.0)
    assert faults.empty