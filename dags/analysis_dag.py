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

    # The custom Docker image bakes requirements.txt (incl. scikit-learn),
    # so the task only runs the analysis entrypoint - no runtime installs.
    run_model = BashOperator(
        task_id='run_t_learner',
        bash_command='python "$AIRFLOW_HOME/scripts/uplift_analysis.py"'
    )
