#!/usr/bin/env bash
# End-to-end pipeline check - runs INSIDE the Docker environment.
# Requires Docker Desktop running (this was NOT re-runnable on the round-2
# build machine: no Docker there; the dbt gate itself is unchanged from the
# pushed round-1 state where it ran green in this container).
#
#   scripts/verify_pipeline.sh            happy path: generate -> load -> dbt run -> dbt test -> analysis
#   scripts/verify_pipeline.sh --corrupt  inject bad rows first; the dbt gate MUST reject them (that is the pass)
set -euo pipefail
cd "$(dirname "$0")/.."

AIR=german_project_airflow
DB=german_project_db
DBT="dbt run --project-dir /opt/airflow/dbt_project --profiles-dir /opt/airflow/dbt_project"
DBT_TEST="dbt test --project-dir /opt/airflow/dbt_project --profiles-dir /opt/airflow/dbt_project"

die() { echo "FAIL: $*" >&2; exit 1; }

if [ "${1:-}" = "--corrupt" ]; then
  # A duplicated user_id and an out-of-domain flag: the dbt gate must catch both.
  docker exec "$DB" psql -U airflow -d airflow -c \
    "insert into raw_retail_data (user_id, name, city, is_bavaria, age, recency_days, history_orders, history_value_eur, treatment_group, conversion, spend_eur) select user_id, name, city, 2, 30, 100, 5, 500, 0, 0, 0 from raw_retail_data limit 1;" \
    || die "could not inject the corrupt row (is the stack up?)"
  if docker exec "$AIR" $DBT_TEST; then
    die "corrupt data passed the dbt gate"
  fi
  echo "PASS: the dbt gate rejected the corrupt data"
  exit 0
fi

docker exec "$AIR" python /opt/airflow/scripts/generate_german_data.py
docker exec "$AIR" python -c "import sys; sys.path.insert(0, '/opt/airflow/scripts'); import pandas as pd; from sqlalchemy import create_engine; df = pd.read_csv('/opt/airflow/data/german_retail_data.csv'); df.to_sql('raw_retail_data', create_engine('postgresql+psycopg2://airflow:airflow@postgres/airflow'), if_exists='replace', index=False)"
docker exec "$AIR" $DBT
docker exec "$AIR" $DBT_TEST
docker exec "$AIR" python /opt/airflow/scripts/uplift_analysis.py
echo "PASS: full pipeline ran; the dbt gate held; the analysis entrypoint printed the decision metrics"
