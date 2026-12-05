"""Evaluation math: hand-computed answers on tiny frames."""
import numpy as np
import pandas as pd
import pytest

from uplift import evaluate


def _frame(rows):
    return pd.DataFrame(rows, columns=["p_buy", "uplift", "treatment_group",
                                       "has_converted", "spend_eur", "segment"])


def test_strategy_stats_hand_math():
    rows = [
        # treated: 2 of 3 convert, spend 80 each (post-discount)
        {"p_buy": 0.9, "uplift": 0.1, "treatment_group": 1, "has_converted": 1, "spend_eur": 80.0, "segment": "persuadable"},
        {"p_buy": 0.8, "uplift": 0.2, "treatment_group": 1, "has_converted": 1, "spend_eur": 80.0, "segment": "persuadable"},
        {"p_buy": 0.7, "uplift": 0.3, "treatment_group": 1, "has_converted": 0, "spend_eur": 0.0, "segment": "persuadable"},
        # control: 1 of 4 converts, spend 100
        {"p_buy": 0.6, "uplift": 0.4, "treatment_group": 0, "has_converted": 1, "spend_eur": 100.0, "segment": "persuadable"},
        {"p_buy": 0.5, "uplift": 0.5, "treatment_group": 0, "has_converted": 0, "spend_eur": 0.0, "segment": "persuadable"},
        {"p_buy": 0.4, "uplift": 0.6, "treatment_group": 0, "has_converted": 0, "spend_eur": 0.0, "segment": "persuadable"},
        {"p_buy": 0.3, "uplift": 0.7, "treatment_group": 0, "has_converted": 0, "spend_eur": 0.0, "segment": "persuadable"},
    ]
    stats = evaluate.strategy_stats(_frame(rows))
    assert stats["coupons"] == 7
    assert stats["n_treated"] == 3 and stats["n_control"] == 4
    assert stats["inc_per_1000"] == pytest.approx(1000 * (2 / 3 - 1 / 4))
    assert stats["inc_per_1000_se"] == pytest.approx(
        1000 * np.sqrt((2 / 3) * (1 / 3) / 3 + (1 / 4) * (3 / 4) / 4))
    assert stats["net_eur_per_1000"] == pytest.approx(1000 * (160 / 3 - 25.0))


def test_select_top_k_breaks_ties_by_row_order():
    df = _frame([
        {"p_buy": 0.9, "uplift": 0.0, "treatment_group": 1, "has_converted": 0, "spend_eur": 0.0, "segment": "other"},
        {"p_buy": 0.5, "uplift": 0.0, "treatment_group": 1, "has_converted": 0, "spend_eur": 0.0, "segment": "other"},
        {"p_buy": 0.5, "uplift": 0.0, "treatment_group": 0, "has_converted": 0, "spend_eur": 0.0, "segment": "other"},
        {"p_buy": 0.1, "uplift": 0.0, "treatment_group": 0, "has_converted": 0, "spend_eur": 0.0, "segment": "other"},
    ])
    top2 = evaluate.select_top_k(df, "p_buy", 2)
    assert list(top2.index) == [0, 1]


def test_select_random_is_deterministic_and_exact_size():
    df = _frame([
        {"p_buy": 0.1 * i, "uplift": 0.0, "treatment_group": i % 2,
         "has_converted": 0, "spend_eur": 0.0, "segment": "other"}
        for i in range(20)
    ])
    a = evaluate.select_random(df, 7, seed=3)
    b = evaluate.select_random(df, 7, seed=3)
    assert list(a.index) == list(b.index)
    assert len(a) == 7


def test_qini_curve_hand_math():
    df = _frame([
        {"p_buy": 0.0, "uplift": 0.9, "treatment_group": 1, "has_converted": 1, "spend_eur": 0.0, "segment": "other"},
        {"p_buy": 0.1, "uplift": 0.8, "treatment_group": 0, "has_converted": 0, "spend_eur": 0.0, "segment": "other"},
        {"p_buy": 0.2, "uplift": 0.7, "treatment_group": 1, "has_converted": 0, "spend_eur": 0.0, "segment": "other"},
        {"p_buy": 0.3, "uplift": 0.6, "treatment_group": 0, "has_converted": 1, "spend_eur": 0.0, "segment": "other"},
    ])
    pts = dict(evaluate.qini_curve(df, "uplift", step=1))
    assert pts[1] == pytest.approx(1.0)   # 1 treated conversion, no control yet
    assert pts[2] == pytest.approx(1.0)  # control row adds nothing
    assert pts[3] == pytest.approx(1.0)  # ratio correction: (2 treated / 1 control)
    assert pts[4] == pytest.approx(0.0)  # control conversion cancels the gain


def test_allocation_shares_sum_to_one():
    df = _frame([
        {"p_buy": 0.5, "uplift": 0.1, "treatment_group": 1, "has_converted": 1, "spend_eur": 10.0, "segment": "persuadable"},
        {"p_buy": 0.5, "uplift": 0.1, "treatment_group": 0, "has_converted": 0, "spend_eur": 0.0, "segment": "sure_thing"},
        {"p_buy": 0.5, "uplift": 0.1, "treatment_group": 1, "has_converted": 0, "spend_eur": 0.0, "segment": "lost_cause"},
        {"p_buy": 0.5, "uplift": 0.1, "treatment_group": 0, "has_converted": 1, "spend_eur": 10.0, "segment": "other"},
    ])
    alloc = evaluate.allocation(df)
    assert alloc == {"persuadable": 0.25, "sure_thing": 0.25,
                     "lost_cause": 0.25, "other": 0.25}


def test_calibration_reports_both_sides():
    rows = [
        {"p_buy": 0.9, "uplift": 0.40, "treatment_group": 1, "has_converted": 1, "spend_eur": 80.0, "segment": "persuadable"},
        {"p_buy": 0.1, "uplift": 0.40, "treatment_group": 1, "has_converted": 0, "spend_eur": 0.0, "segment": "persuadable"},
        {"p_buy": 0.2, "uplift": 0.40, "treatment_group": 0, "has_converted": 0, "spend_eur": 0.0, "segment": "persuadable"},
        {"p_buy": 0.3, "uplift": 0.40, "treatment_group": 0, "has_converted": 0, "spend_eur": 0.0, "segment": "persuadable"},
        {"p_buy": 0.9, "uplift": 0.02, "treatment_group": 1, "has_converted": 1, "spend_eur": 80.0, "segment": "sure_thing"},
        {"p_buy": 0.9, "uplift": 0.02, "treatment_group": 0, "has_converted": 1, "spend_eur": 100.0, "segment": "sure_thing"},
    ]
    table = evaluate.calibration_table(_frame(rows))
    by_seg = {r["segment"]: r for r in table}
    assert by_seg["persuadable"]["predicted_uplift_pp"] == pytest.approx(40.0)
    assert by_seg["persuadable"]["actual_uplift_pp"] == pytest.approx(50.0)  # 50% treated vs 0% control
    assert by_seg["sure_thing"]["actual_uplift_pp"] == pytest.approx(0.0)
