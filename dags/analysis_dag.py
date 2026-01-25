from airflow import DAG
from airflow.operators.bash import BashOperator
from datetime import datetime

default_args = {
    'owner': 'airflow',
    'start_date': datetime(2024, 1, 1),
    'retries': 0, 
}

with DAG(
    '2_uplift_analysis',
    default_args=default_args,
    schedule_interval=None, 
    catchup=False
) as dag:

    # COMMAND EXPLANATION:
    # 1. pip install --user scikit-learn: Installs library for the current user (airflow)
    # 2. &&: If that works, then...
    # 3. python ...: Run the script
    
    install_and_run = "pip install --user scikit-learn && python /opt/airflow/scripts/uplift_analysis.py"

    run_model = BashOperator(
        task_id='run_t_learner',
        bash_command=install_and_run
    )