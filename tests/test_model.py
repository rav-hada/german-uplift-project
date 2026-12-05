"""Split discipline, T-learner wiring, and the propensity comparator."""
import numpy as np
import pandas as pd

from uplift import config
from uplift.generator import make_customers, segment_of
from uplift.model import fit_propensity, fit_t_learner, holdout_split
from uplift.validation import normalize


def _scored_world(n=4000, seed=11):
    df = normalize(make_customers(n=n, seed=seed, world="main"))
    train, test = holdout_split(df)
    return df, train, test


def test_split_is_disjoint_and_complete():
    df, train, test = _scored_world()
    assert train.index.intersection(test.index).empty  # leakage guard
    assert len(train) + len(test) == len(df)
    for part in (train, test):
        share = part[config.TREATMENT].mean()
        assert 0.45 < share < 0.55  # stratified assignment holds


def test_tlearner_score_is_probability_difference():
    df, train, test = _scored_world()
    t = fit_t_learner(train)
    X = test[config.FEATURES]
    p_ctrl, p_treat, uplift = t.score(X)
    assert np.allclose(p_ctrl, t.model_ctrl.predict_proba(X)[:, 1])
    assert np.allclose(p_treat, t.model_treat.predict_proba(X)[:, 1])
    assert np.allclose(uplift, p_treat - p_ctrl)
    assert ((p_ctrl >= 0) & (p_ctrl <= 1)).all()
    assert ((uplift >= -1) & (uplift <= 1)).all()


def test_fit_is_deterministic():
    df, train, test = _scored_world()
    a = fit_t_learner(train).score(test[config.FEATURES])[2]
    b = fit_t_learner(train).score(test[config.FEATURES])[2]
    assert np.array_equal(a, b)


def test_propensity_model_cannot_see_the_coupon():
    df, train, test = _scored_world()
    model = fit_propensity(train)
    flipped = train.copy()
    flipped[config.TREATMENT] = 1 - flipped[config.TREATMENT]
    model_flipped = fit_propensity(flipped)
    X = test[config.FEATURES]
    assert np.array_equal(model.predict_proba(X), model_flipped.predict_proba(X))


def test_model_finds_the_designed_ordering():
    # At quarter scale (n=4000) the forest underfits the designed 50pp rule,
    # but the ordering must still hold with margin; full scale (the committed
    # report) shows 44.4 vs 1.4 pp.
    df, train, test = _scored_world()
    t = fit_t_learner(train)
    uplift = t.score(test[config.FEATURES])[2]
    seg = [segment_of("main", r.is_bavaria, r.age, r.history_orders,
                       r.recency_days, r.history_value_eur)
           for r in test.itertuples()]
    scored = pd.DataFrame({"uplift": uplift, "segment": seg})
    pers = scored.loc[scored["segment"] == "persuadable", "uplift"].mean()
    sure = scored.loc[scored["segment"] == "sure_thing", "uplift"].mean()
    assert pers > sure + 0.08
