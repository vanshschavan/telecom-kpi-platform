# airflow/dags/netpulse_daily.py
# Every day: simulate that day's readings, load them, build and test the tables, detect anomalies.

from datetime import datetime, timedelta

from airflow.operators.bash import BashOperator

from airflow import DAG

PROJECT = '/opt/airflow/project'
PY = '/home/airflow/pipeline-venv/bin/python'
DBT = '/home/airflow/pipeline-venv/bin/dbt'
DBT_ARGS = ' --project-dir dbt_project --profiles-dir dbt_project'

default_args = {
    'owner': 'vansh',
    'retries': 2,
    'retry_delay': timedelta(minutes=2),
}

with DAG(
    dag_id='netpulse_daily',
    description='Simulate, load, model and score one day of cell KPIs',
    start_date=datetime(2026, 12, 1),
    schedule='@daily',
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=['netpulse'],
) as dag:

    generate = BashOperator(
        task_id='generate_kpis',
        bash_command=PY + ' -m simulator.generate --start {{ ds }} --days 1 --cells 200 --seed 42',
        cwd=PROJECT,
    )

    load = BashOperator(
        task_id='load_to_postgres',
        bash_command=PY + ' -m ingestion.load --raw-dir data/raw --date {{ ds }}',
        cwd=PROJECT,
    )

    dbt_run = BashOperator(
        task_id='dbt_run',
        bash_command=DBT + ' run' + DBT_ARGS,
        cwd=PROJECT,
    )

    dbt_test = BashOperator(
        task_id='dbt_test',
        bash_command=DBT + ' test' + DBT_ARGS,
        cwd=PROJECT,
    )

    detect = BashOperator(
        task_id='detect_anomalies',
        bash_command=PY + ' -m ml.run score --start {{ ds }} --end {{ macros.ds_add(ds, 1) }}',
        cwd=PROJECT,
    )

    generate >> load >> dbt_run >> dbt_test >> detect