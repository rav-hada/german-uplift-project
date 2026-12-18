from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.bash import BashOperator
from datetime import datetime
import pandas as pd
from sqlalchemy import create_engine, text
import os

def load_data():
    host = os.getenv('POSTGRES_HOST', 'postgres')
    db_connection_str = f'postgresql+psycopg2://airflow:airflow@{host}/airflow'
    db_connection = create_engine(db_connection_str)
    
    csv_path = os.path.join(os.environ['AIRFLOW_HOME'], 'data', 'german_retail_data.csv')
    
    if not os.path.exists(csv_path):
        raise FileNotFoundError(csv_path)

    print(f"Reading file: {csv_path}")
    df = pd.read_csv(csv_path)
    
    # The staging view depends on this table, so drop both before reloading.
    with db_connection.connect() as conn:
        conn.execution_options(autocommit=True).execute(text("DROP TABLE IF EXISTS raw_retail_data CASCADE;"))

    print(f"Loading {len(df)} rows into Postgres...")
    df.to_sql('raw_retail_data', db_connection, if_exists='replace', index=False)
    print("Data loaded.")

default_args = {
    'owner': 'airflow',
    'start_date': datetime(2024, 1, 1),
    'retries': 0,
}

with DAG(
    '1_ingest_german_data',
    default_args=default_args,
    schedule_interval=None,
    catchup=False
) as dag:

    # TASK 1: Ingest Data (Python)
    ingest_task = PythonOperator(
        task_id='load_csv_to_db',
        python_callable=load_data
    )

    # TASK 2: Run dbt (Bash)
    transform_task = BashOperator(
        task_id='run_dbt_transform',
        bash_command='dbt run --project-dir "$AIRFLOW_HOME/dbt_project" --profiles-dir "$AIRFLOW_HOME/dbt_project"'
    )

    # TASK 3: Data-quality gate (Bash)
    # A failing test fails the task, so the uplift DAG never runs on bad data.
    test_task = BashOperator(
        task_id='run_dbt_tests',
        bash_command='dbt test --project-dir "$AIRFLOW_HOME/dbt_project" --profiles-dir "$AIRFLOW_HOME/dbt_project"'
    )

    # Set dependency
    ingest_task >> transform_task >> test_task
