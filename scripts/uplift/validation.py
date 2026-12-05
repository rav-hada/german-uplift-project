"""Frame-level data-quality checks mirroring the dbt gate (models/schema.yml
+ the five singular range tests in dbt_project/tests/).

The production gate is dbt's: it runs in the pipeline against Postgres and
stops bad data before the model. This module gives the SAME semantics -
not-null, unique, accepted values and the five range checks - to the
standalone path and the tests, so the checks also hold without a database.
The Python transform below mirrors the dbt staging view
(stg_german_retail.sql): renames and casts only, no business logic.

History note: round 1 shipped schema.yml with the `data_tests` key, which
dbt 1.7 does not read - the gate silently ran zero tests until round 2
renamed it to `tests` (dbt 1.7's key) and proved the named tests fire.
"""
from typing import List

import pandas as pd

STAGED_COLUMNS = ["user_id", "user_name", "city", "age", "is_bavaria",
                 "treatment_group", "has_converted", "recency_days",
                 "history_orders", "history_value_eur", "spend_eur"]

_TEXT = ["user_id", "user_name", "city"]
_INT = ["age", "is_bavaria", "treatment_group", "has_converted",
        "recency_days", "history_orders"]
_FLOAT = ["history_value_eur", "spend_eur"]
_FLAG = ["is_bavaria", "treatment_group", "has_converted"]


def normalize(raw):
    """Raw CSV columns -> staged columns (mirror of stg_german_retail.sql)."""
    df = raw.copy()
    df = df.rename(columns={"name": "user_name", "conversion": "has_converted"})
    for col in _TEXT:
        df[col] = df[col].astype(str)
    for col in _INT:
        df[col] = df[col].astype("int64")
    for col in _FLOAT:
        df[col] = df[col].astype(float)
    return df[STAGED_COLUMNS]


def check_frame(df):
    """Return a list of failures ([] = data passes the gate)."""
    failures = []
    for col in STAGED_COLUMNS:
        n = int(df[col].isna().sum())
        if n:
            failures.append("not_null: %s has %d null(s)" % (col, n))
    dup = int(df["user_id"].duplicated().sum())
    if dup:
        failures.append("unique: user_id has %d duplicate value(s)" % dup)
    for col in _FLAG:
        bad = int((~df[col].isin([0, 1])).sum())
        if bad:
            failures.append("accepted_values: %s has %d value(s) outside {0,1}" % (col, bad))
    ranges = {"age": (18, 100), "recency_days": (1, None),
              "history_orders": (1, None), "history_value_eur": (0, None),
              "spend_eur": (0, None)}
    for col, (lo, hi) in ranges.items():
        mask = df[col] < lo if hi is None else (df[col] < lo) | (df[col] > hi)
        bad = int(mask.sum())
        if bad:
            failures.append("range: %s has %d value(s) outside [%s, %s]"
                            % (col, bad, lo, "inf" if hi is None else hi))
    return failures
