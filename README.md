# NetPulse: Telecom Network KPI Pipeline and Anomaly Detector

![CI](https://github.com/vanshschavan/telecom-kpi-platform/actions/workflows/ci.yml/badge.svg)

**Live dashboard:** https://netpulse-noc.streamlit.app

A data pipeline that watches phone-tower performance, finds cells that are degrading, and tells a network operations (NOC) engineer where to look first. Built end to end with Python, PostgreSQL, dbt, scikit-learn and Streamlit. I worked in a Jio NOC, and this is the kind of tool I wished we had.

## The problem

Cell sites degrade through congestion, hardware faults, backhaul problems and interference. Fixed alarm thresholds treat a busy city tower and a quiet village tower the same, so subtle faults slip through.

## What it does

1. **Simulates** 200 cells reporting 5 KPIs every 15 minutes for 30 days (about 576,000 readings). Four fault types (congestion, hardware, backhaul, interference) are planted at known times, each with a severity from 0.3 (subtle) to 1.0 (obvious). The data also contains missing values and duplicate rows, like real data.
2. **Loads** the files into PostgreSQL (running in Docker). The loader is safe to run twice, because a receipt table records every file already loaded.
3. **Cleans and models** the data with dbt: duplicates removed, staging views, mart tables, and 7 automated data tests.
4. **Detects** anomalies with two methods and compares them against the planted faults:
   - a fixed-threshold rule, like many NOC tools use;
   - a per-cell model: each cell's own normal behaviour for every hour of the day, plus an Isolation Forest.
5. **Shows** the results in a Streamlit dashboard with an overview, an alert list with a suggested first action, a cell drill-down, and the scoreboard.
6. **Checks itself** with 9 pytest tests and a GitHub Actions workflow that builds a small version of the whole pipeline on every push.

## Architecture

```mermaid
flowchart LR
    A[Simulator] --> B[CSV files]
    B --> C[Loader]
    C --> D[(PostgreSQL: raw)]
    D --> E[dbt: staging and marts]
    E --> F[Detector]
    F --> G[(ml.alerts)]
    E --> H[Dashboard export]
    G --> H
    H --> I[Streamlit app]
```

## Results

Trained on 1 to 14 Nov. Tested on 15 to 30 Nov, which the model never saw while learning.


                           baseline  isolation_forest
faults planted                 73.0              73.0
alerts raised                  48.0             265.0
faults caught (recall %)       64.4             100.0
real alerts (precision %)     100.0              28.3
false alarms per day            0.0              11.9
median delay (min)             15.0              15.0


Faults caught by how subtle the fault was (subtle / medium / obvious):

          baseline  isolation_forest
subtlety                            
subtle        31.6             100.0
medium        64.0             100.0
obvious       86.2             100.0

![Results](docs/images/results.png)

## Dashboard

![Overview](docs/images/dashboard-overview.png)
![Cell drill-down](docs/images/dashboard-drilldown.png)

The public dashboard reads small saved copies of the tables (the test period), so it keeps working without a live database.

## Design decisions

- **Why PostgreSQL and not Kafka or Spark?** The data is about 19,000 readings a day. Postgres handles far more on one machine, so I used the smallest tool that does the job. I would reconsider at hundreds of millions of readings a day.
- **Why simulated data?** Operators do not publish radio KPIs. Simulating also gives me an answer key, so I can measure the detector honestly.
- **Why split by time?** In real life you only predict the future from the past, so training and testing follow the calendar.
- **Why an alert needs 2 flagged readings in a row?** One odd reading is usually noise.
- **Why keep raw data untouched?** Cleaning happens in dbt, where it is visible and tested, instead of silently on the way in.

## Limitations

- The data is synthetic. The results show the method works on this simulator, not on a real network.
- The daily traffic shape is hand-designed, not taken from a real operator.
- The alarm level is a fixed 1% of training readings, not tuned on a separate validation period.
- The pipeline is run by hand with commands; there is no scheduler yet.

## Run it yourself

Requires Python, Docker Desktop and Git (developed on Windows; CI uses Python 3.11).

```bash
git clone https://github.com/vanshschavan/telecom-kpi-platform.git
cd telecom-kpi-platform
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Edit `.env` and set your own database password, then:

```bash
docker compose up -d postgres
python -m simulator.generate --start 2026-11-01 --days 30
python -m ingestion.load
python run_dbt.py run
python run_dbt.py test
python -m ml.run train --start 2026-11-01 --end 2026-11-15
python -m ml.run score --start 2026-11-01 --end 2026-12-01
python -m ml.evaluate --start 2026-11-15 --end 2026-12-01
python -m scripts.export_for_dashboard --start 2026-11-15 --end 2026-12-01
streamlit run dashboard/app.py
```

Run the tests with `pytest -q`.

## Tech stack

Python, pandas, scikit-learn, SQL, PostgreSQL, dbt, Docker, pytest, GitHub