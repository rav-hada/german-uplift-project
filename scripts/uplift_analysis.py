"""Airflow entrypoint (DAG 2_uplift_analysis): decision metrics in the task logs.

Reads the dbt-staged table from Postgres by default (inside the container), or
a raw CSV via --csv for local runs. Prints the segment calibration and the
10%-budget strategy comparison - the same core scripts/targeting_analysis.py
uses to build the committed report.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from uplift import config, evaluate
    from uplift.model import fit_propensity, fit_t_learner, holdout_split
    from uplift.validation import check_frame, normalize
except ImportError:  # container fallback: user site-packages, as in round 1
    sys.path.append("/home/airflow/.local/lib/python3.8/site-packages")
    from uplift import config, evaluate
    from uplift.model import fit_propensity, fit_t_learner, holdout_split
    from uplift.validation import check_frame, normalize

import pandas as pd

DEFAULT_DB_URL = "postgresql+psycopg2://airflow:airflow@postgres/airflow"


def load_staged(csv_path, db_url):
    if csv_path:
        return normalize(pd.read_csv(csv_path))
    from sqlalchemy import create_engine
    return pd.read_sql("select * from stg_german_retail", create_engine(db_url))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the uplift decision metrics")
    parser.add_argument("--csv", help="read a raw CSV instead of the database")
    parser.add_argument("--db-url", default=os.environ.get("UPLIFT_DB_URL", DEFAULT_DB_URL))
    args = parser.parse_args(argv)

    df = load_staged(args.csv, args.db_url)
    failures = check_frame(df)
    if failures:
        print("data quality gate FAILED - the model does not run on this data:")
        for failure in failures:
            print("  - %s" % failure)
        return 1

    train, test = holdout_split(df)
    print("loaded %d customers (train %d / holdout %d)" % (len(df), len(train), len(test)))
    t_learner = fit_t_learner(train)
    propensity = fit_propensity(train)
    scored = evaluate.add_scores(test, t_learner, propensity)
    scored = evaluate.add_ground_truth(scored, "main")

    print("\n--- calibration: predicted vs measured uplift, by true segment ---")
    for row in evaluate.calibration_table(scored):
        print("  %-12s n=%-5d predicted %+5.1f pp   measured %+5.1f pp (±%.1f)"
              % (row["segment"], row["n"], row["predicted_uplift_pp"],
                 row["actual_uplift_pp"], row["actual_uplift_se_pp"]))

    k = int(round(config.PRIMARY_BUDGET * len(scored)))
    print("\n--- who should get the coupon: %d coupons (10%% of the book, holdout) ---" % k)
    print("(blanket = the holdout-wide randomized rate: what random targeting realizes in expectation)")
    table = evaluate.strategy_table(scored, [config.PRIMARY_BUDGET])[config.PRIMARY_BUDGET]
    for strategy in ("blanket", "propensity", "uplift"):
        stats = table[strategy]
        alloc = stats["alloc"]
        print("  %-12s inc conversions /1,000 coupons: %6.0f (±%.0f) | net EUR /1,000: %+9s (±%s) | coupons to true persuadables: %.0f%%"
              % (strategy, stats["inc_per_1000"], stats["inc_per_1000_se"],
                 format(stats["net_eur_per_1000"], ",.0f"),
                 format(stats["net_eur_per_1000_se"], ",.0f"),
                 100 * alloc["persuadable"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
