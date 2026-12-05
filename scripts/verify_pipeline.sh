#!/usr/bin/env bash
# End-to-end pipeline check - runs INSIDE the Docker environment.
# Requires Docker Desktop running (NOT available on the round-2 build
# machine: no container runtime there; see reports/ for the local
# dbt-1.7 proof that was run instead).
#
#   scripts/verify_pipeline.sh            happy path: generate -> load -> dbt run -> dbt test -> analysis
#   scripts/verify_pipeline.sh --corrupt  inject bad rows first; the dbt gate MUST reject them
set -euo pipefail
cd "$(dirname "$0")/.."

AIR=german_project_airflow
DB=german_project_db
DBT="dbt run --project-dir /opt/airflow/dbt_project --profiles-dir /opt/airflow/dbt_project"
DBT_TEST="dbt test --project-dir /opt/airflow/dbt_project --profiles-dir /opt/airflow/dbt_project"

die() { echo "FAIL: $*" >&2; exit 1; }

if [ "${1:-}" = "--corrupt" ]; then
  # A duplicated user_id and an out-of-domain flag: the gate must catch BOTH
  # by name, not merely exit non-zero on any failure.
  docker exec "$DB" psql -U airflow -d airflow -c \
    "insert into raw_retail_data (user_id, name, city, is_bavaria, age, recency_days, history_orders, history_value_eur, treatment_group, conversion, spend_eur) select user_id, name, city, 2, 30, 100, 5, 500, 0, 0, 0 from raw_retail_data limit 1;" \
    || die "could not inject the corrupt row (is the stack up?)"
  OUT="$(docker exec "$AIR" $DBT_TEST 2>&1)" && die "corrupt data passed the dbt gate"
  echo "$OUT" | grep -q "unique_stg_german_retail_user_id" \
    || die "gate failed, but not on the named unique test: $OUT"
  echo "$OUT" | grep -q "accepted_values_stg_german_retail_is_bavaria" \
    || die "gate failed, but not on the named accepted_values test: $OUT"
  echo "PASS: the dbt gate rejected the corrupt data by the named tests"
  exit 0
fi

docker exec "$AIR" python /opt/airflow/scripts/generate_german_data.py
# The staging view depends on the raw table (the ingestion DAG drops with
# CASCADE first); a plain to_sql replace would fail against the live view.
docker exec "$DB" psql -U airflow -d airflow -c \
  "drop view if exists stg_german_retail cascade; drop table if exists raw_retail_data cascade;"
docker exec "$AIR" python -c "import sys; sys.path.insert(0, '/opt/airflow/scripts'); import pandas as pd; from sqlalchemy import create_engine; df = pd.read_csv('/opt/airflow/data/german_retail_data.csv'); df.to_sql('raw_retail_data', create_engine('postgresql+psycopg2://airflow:airflow@postgres/airflow'), if_exists='replace', index=False)"
docker exec "$AIR" $DBT
docker exec "$AIR" $DBT_TEST
docker exec "$AIR" python /opt/airflow/scripts/uplift_analysis.py
echo "PASS: full pipeline ran; the dbt gate held; the analysis entrypoint printed the decision metrics"
