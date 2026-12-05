"""Guards for the dbt gate defects Gauge found: the dbt-1.7-readable key,
the five range tests, and the protobuf pin."""
import os
import re

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHEMA = os.path.join(REPO, "dbt_project", "models", "schema.yml")
TESTS_DIR = os.path.join(REPO, "dbt_project", "tests")
REQUIREMENTS = os.path.join(REPO, "requirements.txt")

RANGE_TESTS = [
    "assert_age_in_range.sql",
    "assert_recency_days_positive.sql",
    "assert_history_orders_positive.sql",
    "assert_history_value_nonnegative.sql",
    "assert_spend_nonnegative.sql",
]


def test_schema_yml_uses_the_dbt_1_7_tests_key():
    text = open(SCHEMA, encoding="utf-8").read()
    assert "data_tests:" not in text, (
        "schema.yml must use the `tests:` key - `data_tests` is dbt 1.8+ "
        "and dbt 1.7 silently ignores it, which is exactly the empty-gate "
        "defect this test exists to prevent")
    assert text.count("\n        tests:") >= 11


def test_schema_yml_has_the_named_gate_tests():
    text = open(SCHEMA, encoding="utf-8").read()
    for name in ("unique", "not_null", "accepted_values"):
        assert name in text
    # the three flag columns must pin 0/1
    for col in ("is_bavaria", "treatment_group", "has_converted"):
        assert col in text
    assert text.count("accepted_values") >= 3


def test_five_range_tests_exist_and_target_the_staging_model():
    files = sorted(os.listdir(TESTS_DIR))
    for name in RANGE_TESTS:
        assert name in files, name
        body = open(os.path.join(TESTS_DIR, name), encoding="utf-8").read()
        assert "stg_german_retail" in body


def test_protobuf_pinned_below_5():
    text = open(REQUIREMENTS, encoding="utf-8").read()
    match = re.search(r"protobuf==([0-9]+)\.", text)
    assert match, "requirements.txt must pin protobuf (>= 5 crashes dbt 1.7)"
    assert int(match.group(1)) < 5
