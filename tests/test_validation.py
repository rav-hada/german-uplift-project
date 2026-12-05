"""The frame-level gate must mirror the dbt tests: reject what dbt rejects."""
import pandas as pd
import pytest

from uplift.generator import make_customers
from uplift.validation import STAGED_COLUMNS, check_frame, normalize


def _staged(n=500, seed=1):
    return normalize(make_customers(n=n, seed=seed))


def test_normalize_renames_and_orders_columns():
    raw = make_customers(n=10, seed=2)
    staged = normalize(raw)
    assert list(staged.columns) == STAGED_COLUMNS
    assert "user_name" in staged and "has_converted" in staged
    assert (staged["has_converted"] == raw["conversion"]).all()


def test_good_frame_passes():
    assert check_frame(_staged()) == []


def test_duplicate_user_id_fails():
    staged = _staged()
    staged.loc[staged.index[-1], "user_id"] = staged.loc[staged.index[0], "user_id"]
    failures = check_frame(staged)
    assert any("unique" in f for f in failures)


def test_null_fails():
    staged = _staged()
    staged.loc[staged.index[0], "city"] = None
    failures = check_frame(staged)
    assert any("not_null: city" in f for f in failures)


def test_out_of_domain_flag_fails():
    staged = _staged()
    staged.loc[staged.index[0], "treatment_group"] = 2
    failures = check_frame(staged)
    assert any("accepted_values: treatment_group" in f for f in failures)


def test_negative_spend_fails():
    staged = _staged()
    staged.loc[staged.index[0], "spend_eur"] = -5.0
    failures = check_frame(staged)
    assert any("range: spend_eur" in f for f in failures)


def test_impossible_age_fails():
    staged = _staged()
    staged.loc[staged.index[0], "age"] = 17
    failures = check_frame(staged)
    assert any("range: age" in f for f in failures)
