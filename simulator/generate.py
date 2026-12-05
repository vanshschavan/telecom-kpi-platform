# simulator/generate.py
# Creates fake-but-realistic KPI readings for mobile cell sites, with planted faults.
#
# Run:  python -m simulator.generate --start 2026-11-01 --days 30 --cells 200 --seed 42

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

INTERVAL_MIN = 15
STEPS_PER_DAY = 24 * 60 // INTERVAL_MIN   # 96 readings per cell per day
FAULT_TYPES = ['congestion', 'hardware_degradation', 'backhaul_degradation', 'interference']
KPI_COLUMNS = ['dl_throughput_mbps', 'prb_util_pct', 'drop_rate_pct', 'latency_ms', 'active_users']


def build_cells(n_cells):
    # Fixed seed: the same cells exist every time you run the simulator.
    rng = np.random.default_rng(1234)
    area_type = rng.choice(['urban', 'suburban', 'rural'], size=n_cells, p=[0.5, 0.3, 0.2])
    base_users = pd.Series(area_type).map({'urban': 120, 'suburban': 60, 'rural': 20}).to_numpy()
    return pd.DataFrame({
        'cell_id': [f'MUM{i:04d}' for i in range(n_cells)],
        'site_id': [f'SITE{i // 3:04d}' for i in range(n_cells)],   # 3 cells (sectors) per site
        'area_type': area_type,
        'technology': rng.choice(['4G', '5G'], size=n_cells, p=[0.6, 0.4]),
        'latitude': (18.90 + rng.uniform(0, 0.30, n_cells)).round(5),
        'longitude': (72.80 + rng.uniform(0, 0.30, n_cells)).round(5),
        'base_users': (base_users * rng.uniform(0.7, 1.3, n_cells)).round(1),
    })


def daily_profile(hours):
    # 0 = quiet, about 1 = busiest. Small bump at lunch, big bump at 9 pm.
    return (0.2
            + 0.5 * np.exp(-((hours - 12) ** 2) / 20)
            + 0.9 * np.exp(-((hours - 21) ** 2) / 8))


def simulate(cells, ts, rng, fault_prob):
    n_cells, n_steps = len(cells), len(ts)
    shape = (n_cells, n_steps)

    # Per-cell constants, shaped (n_cells, 1) so they stretch across time.
    is_5g = (cells['technology'] == '5G').to_numpy()[:, None]
    capacity_users = np.where(is_5g, 260.0, 200.0)
    peak_mbps = np.where(is_5g, 300.0, 80.0)
    base_latency = np.where(is_5g, 12.0, 22.0)
    base_users = cells['base_users'].to_numpy()[:, None]

    # The 'dials' that faults turn. Normal = no change.
    users_mult = np.ones(shape)
    users_add = np.zeros(shape)
    tput_mult = np.ones(shape)
    lat_add = np.zeros(shape)
    drop_add = np.zeros(shape)
    faults = []

    n_days = n_steps // STEPS_PER_DAY
    for c in range(n_cells):
        for d in range(n_days):
            if rng.random() > fault_prob:
                continue
            start = d * STEPS_PER_DAY + int(rng.integers(0, STEPS_PER_DAY - 24))
            end = start + int(rng.integers(4, 25))          # lasts 1 to 6 hours
            kind = str(rng.choice(FAULT_TYPES))
            severity = round(float(rng.uniform(0.3, 1.0)), 2)   # 0.3 = subtle, 1.0 = obvious
            sl = slice(start, end)
            if kind == 'congestion':                         # a crowd arrives
                users_add[c, sl] = 0.85 * severity * capacity_users[c, 0]
            elif kind == 'hardware_degradation':
                tput_mult[c, sl] = 1 - 0.65 * severity
                drop_add[c, sl] = 6.0 * severity
                users_mult[c, sl] = 1 - 0.2 * severity
            elif kind == 'backhaul_degradation':
                lat_add[c, sl] = 90.0 * severity
                tput_mult[c, sl] = 1 - 0.5 * severity
            else:                                            # interference
                drop_add[c, sl] = 4.0 * severity
                tput_mult[c, sl] = 1 - 0.4 * severity
            cell_id = cells.loc[c, 'cell_id']
            faults.append({
                'fault_id': f'F{ts[start]:%Y%m%d%H%M}-{cell_id}',
                'cell_id': cell_id,
                'fault_type': kind,
                'start_ts': ts[start],
                'end_ts': ts[end - 1],
                'severity': severity,
            })

    # Normal behaviour first, then the fault dials are applied on top.
    hours = (ts.hour + ts.minute / 60).to_numpy()
    weekend = np.where(ts.dayofweek >= 5, 0.85, 1.0)
    users = base_users * daily_profile(hours) * weekend * rng.normal(1.0, 0.08, shape)
    users = np.clip(users * users_mult + users_add, 0, None)
    util = np.clip(100 * users / capacity_users, 0, 100)

    tput = peak_mbps / (1 + 6 * (util / 100) ** 2) * tput_mult * rng.lognormal(0, 0.05, shape)
    latency = base_latency + 45 * (util / 100) ** 4 + lat_add + rng.normal(0, 2, shape)
    drop = (0.2 + 2.5 * np.clip((util - 85) / 15, 0, None)
            + drop_add + np.abs(rng.normal(0, 0.05, shape)))

    df = pd.DataFrame({
        'reading_ts': np.tile(ts.to_numpy(), n_cells),
        'cell_id': np.repeat(cells['cell_id'].to_numpy(), n_steps),
        'dl_throughput_mbps': tput.ravel().round(2),
        'prb_util_pct': util.ravel().round(2),
        'drop_rate_pct': drop.ravel().round(3),
        'latency_ms': np.clip(latency, 1, None).ravel().round(2),
        'active_users': users.ravel().round(0),
    })

    # Make the data messy like real life: about 1% missing values, a few duplicate rows.
    for col in KPI_COLUMNS:
        df.loc[rng.random(len(df)) < 0.01, col] = np.nan
    dupes = df.sample(frac=0.001, random_state=int(rng.integers(0, 1_000_000)))
    df = pd.concat([df, dupes], ignore_index=True)

    fault_df = pd.DataFrame(
        faults, columns=['fault_id', 'cell_id', 'fault_type', 'start_ts', 'end_ts', 'severity'])
    return df, fault_df


def main():
    parser = argparse.ArgumentParser(description='Generate synthetic cell KPI data')
    parser.add_argument('--start', required=True, help='first day, e.g. 2026-11-01')
    parser.add_argument('--days', type=int, default=1)
    parser.add_argument('--cells', type=int, default=200)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--fault-prob', type=float, default=0.02,
                        help='chance that a cell has a fault on a given day')
    parser.add_argument('--out', default='data/raw')
    args = parser.parse_args()

    start = pd.Timestamp(args.start)
    rng = np.random.default_rng(args.seed + start.toordinal())
    cells = build_cells(args.cells)
    ts = pd.date_range(start, periods=args.days * STEPS_PER_DAY, freq=f'{INTERVAL_MIN}min')
    df, faults = simulate(cells, ts, rng, args.fault_prob)

    out = Path(args.out)
    (out / 'kpi').mkdir(parents=True, exist_ok=True)
    (out / 'faults').mkdir(parents=True, exist_ok=True)
    cells.to_csv(out / 'cells.csv', index=False)
    faults.to_csv(out / 'faults' / f'faults_{start:%Y-%m-%d}_{args.days}d.csv', index=False)
    for day, part in df.groupby(df['reading_ts'].dt.date):
        part.to_csv(out / 'kpi' / f'kpi_{day}.csv', index=False)

    print(f'cells: {len(cells)} | readings: {len(df):,} | faults planted: {len(faults)}')
    print(f'files written under {out}/')


if __name__ == '__main__':
    main()