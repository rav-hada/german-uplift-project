"""The synthetic world: determinism, invariants, and the hidden rules."""
import io
import os
import re

import pandas as pd
import pytest

from uplift.generator import make_customers, segment_of

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMMITTED_CSV = os.path.join(REPO, "data", "german_retail_data.csv")
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-"
                     r"[0-9a-f]{12}$")


def _rates(df, segment):
    sub = df[df["segment"] == segment]
    treated = sub[sub["treatment_group"] == 1]["conversion"]
    control = sub[sub["treatment_group"] == 0]["conversion"]
    return treated.mean(), control.mean()


def _labeled(df, world):
    labels = [segment_of(world, r.is_bavaria, r.age, r.history_orders,
                         r.recency_days, r.history_value_eur)
              for r in df.itertuples()]
    out = df.copy()
    out["segment"] = labels
    return out


def test_deterministic_same_seed():
    a = make_customers(n=500, seed=9)
    b = make_customers(n=500, seed=9)
    pd.testing.assert_frame_equal(a, b)


def test_different_seed_differs():
    a = make_customers(n=500, seed=9)
    b = make_customers(n=500, seed=10)
    assert not a["user_id"].equals(b["user_id"])


def test_invariants():
    df = make_customers(n=3000, seed=17)
    assert len(df) == 3000
    assert df["user_id"].is_unique
    assert df["user_id"].map(lambda s: bool(UUID_RE.match(s))).all()
    assert not df.isna().any().any()
    for col in ["is_bavaria", "treatment_group", "conversion"]:
        assert set(df[col].unique()) <= {0, 1}
    assert 0.25 < df["is_bavaria"].mean() < 0.35      # designed 30%
    assert 0.45 < df["treatment_group"].mean() < 0.55  # designed 50/50
    assert df["age"].between(18, 69).all()
    assert df["recency_days"].between(1, 364).all()
    assert df["history_orders"].between(1, 19).all()
    assert df["history_value_eur"].between(50, 1999).all()
    assert (df["spend_eur"] >= 0).all()
    # spend only for converters; treated converters pay the 20% discount
    assert (df.loc[df["conversion"] == 0, "spend_eur"] == 0).all()
    buyers = df[df["conversion"] == 1]
    treated_buyers = buyers[buyers["treatment_group"] == 1]["spend_eur"]
    control_buyers = buyers[buyers["treatment_group"] == 0]["spend_eur"]
    assert control_buyers.mean() > treated_buyers.mean()


def test_hidden_rules_main_world():
    df = _labeled(make_customers(n=4000, seed=3), "main")
    t_p, c_p = _rates(df, "persuadable")
    assert t_p - c_p >= 0.35          # designed +50pp
    t_s, c_s = _rates(df, "sure_thing")
    assert abs(t_s - c_s) <= 0.06     # designed +2pp
    assert 0.75 < c_s < 0.95         # buys anyway, control
    t_l, c_l = _rates(df, "lost_cause")
    assert c_l < 0.05 and abs(t_l - c_l) <= 0.04  # coupon does nothing
    t_o, c_o = _rates(df, "other")
    assert abs(t_o - c_o) <= 0.04


def test_alt_world_moves_the_rule():
    df = make_customers(n=6000, seed=5, world="alt")
    labeled = _labeled(df, "alt")
    pers = labeled[labeled["segment"] == "persuadable"]
    assert (pers["history_orders"] <= 10).all()
    assert (pers["recency_days"] <= 60).all()
    assert (pers["history_value_eur"] >= 800).all()
    t_p, c_p = _rates(labeled, "persuadable")
    assert t_p - c_p >= 0.20          # designed +35pp
    # the round-1 Bavaria hunch has no power in the alt world
    hunch = df[(df["is_bavaria"] == 1) & (df["age"] < 30) & (df["history_orders"] <= 10)
               & (df["recency_days"] > 60)]
    t_h = hunch[hunch["treatment_group"] == 1]["conversion"].mean()
    c_h = hunch[hunch["treatment_group"] == 0]["conversion"].mean()
    assert abs(t_h - c_h) <= 0.15  # designed zero; bound is noise, far below +35pp


def test_committed_csv_regenerates_byte_identically():
    df = make_customers(n=20000, seed=42, world="main")
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    with open(COMMITTED_CSV, encoding="utf-8") as fh:
        assert buf.getvalue() == fh.read()


def test_unknown_world_rejected():
    with pytest.raises(ValueError):
        make_customers(n=10, seed=1, world="nope")
