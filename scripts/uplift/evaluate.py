"""Holdout evaluation: targeting strategies, Qini curves, calibration.

Every estimate uses only the 50/50 randomized assignment inside the holdout:
within any selected group, conversion(treated) - conversion(control) is an
unbiased estimate of the coupon's incremental effect. Ground-truth segment
labels come from the generator's hidden rules and are evaluation-only.
"""
import numpy as np
import pandas as pd

from . import config
from .generator import segment_of

STRATEGIES = ("blanket", "propensity", "uplift")


def add_scores(test, t_learner, propensity):
    """Attach model scores to the holdout (p_buy: propensity, uplift: T-learner)."""
    df = test.copy()
    p_ctrl, p_treat, uplift = t_learner.score(df[config.FEATURES])
    df["p_ctrl"] = p_ctrl
    df["p_treat"] = p_treat
    df["uplift"] = uplift
    df["p_buy"] = propensity.predict_proba(df[config.FEATURES])[:, 1]
    return df


def add_ground_truth(df, world):
    """Label each holdout row with the world's true segment (evaluation only)."""
    labels = [segment_of(world, r.is_bavaria, r.age, r.history_orders,
                         r.recency_days, r.history_value_eur)
              for r in df.itertuples()]
    out = df.copy()
    out["segment"] = labels
    return out


def select_top_k(scored, score_col, k):
    """Top-k by score; ties broken by original row order (stable sort)."""
    ordered = scored.sort_values(score_col, ascending=False, kind="mergesort")
    return ordered.head(k)


def select_random(scored, k, seed=config.SEED):
    """Blanket targeting: coupons to a random sample of the holdout."""
    rng = np.random.default_rng(seed)
    idx = rng.choice(len(scored), size=k, replace=False)
    return scored.iloc[np.sort(idx)]


def strategy_stats(selected):
    """Incremental effect of the coupon inside a selected group.

    inc_per_1000:     extra conversions per 1,000 coupons (treated - control rate)
    net_eur_per_1000: extra net revenue per 1,000 coupons; treated spend already
                      carries the 20% coupon discount, so the giveaway is inside.
    Both carry binomial / two-sample standard errors.
    """
    t = selected[selected[config.TREATMENT] == 1]
    c = selected[selected[config.TREATMENT] == 0]
    n_t, n_c = len(t), len(c)
    conv_t = float(t[config.TARGET].mean()) if n_t else 0.0
    conv_c = float(c[config.TARGET].mean()) if n_c else 0.0
    inc = conv_t - conv_c
    se = np.sqrt(conv_t * (1 - conv_t) / max(n_t, 1)
                 + conv_c * (1 - conv_c) / max(n_c, 1))
    spend_t = float(t["spend_eur"].mean()) if n_t else 0.0
    spend_c = float(c["spend_eur"].mean()) if n_c else 0.0
    net = spend_t - spend_c
    net_se = np.sqrt(float(t["spend_eur"].var(ddof=1)) / max(n_t, 1)
                     + float(c["spend_eur"].var(ddof=1)) / max(n_c, 1)
                     if n_t > 1 and n_c > 1 else 0.0)
    return {
        "coupons": int(len(selected)),
        "n_treated": int(n_t), "n_control": int(n_c),
        "inc_per_1000": float(1000.0 * inc), "inc_per_1000_se": float(1000.0 * se),
        "net_eur_per_1000": float(1000.0 * net), "net_eur_per_1000_se": float(1000.0 * net_se),
    }


def allocation(selected):
    """Where the coupons went, by the world's true segments (shares, sum to 1)."""
    counts = selected["segment"].value_counts()
    total = len(selected)
    return {label: float(counts.get(label, 0)) / total
            for label in config.GROUND_TRUTH_ORDER}


def strategy_table(scored, budgets, seed=config.SEED):
    """Evaluate blanket/propensity/uplift at each budget share of the holdout.

    Blanket (coupons to random customers) realizes, in expectation, the
    holdout-wide randomized difference; that population rate is the floor.
    A single realized draw scatters around it by roughly the stated SE -
    the Qini diagonal shows that wander. propensity/uplift rank the holdout
    by their scores and take the top k.
    """
    floor = dict(strategy_stats(scored))
    floor["alloc"] = allocation(scored)
    table = {}
    for share in budgets:
        k = int(round(share * len(scored)))
        propensity = strategy_stats(select_top_k(scored, "p_buy", k))
        propensity["alloc"] = allocation(select_top_k(scored, "p_buy", k))
        uplift = strategy_stats(select_top_k(scored, "uplift", k))
        uplift["alloc"] = allocation(select_top_k(scored, "uplift", k))
        blanket = dict(floor)
        blanket["coupons"] = k
        table[share] = {"blanket": blanket,
                        "propensity": propensity,
                        "uplift": uplift}
    return table


def qini_curve(scored, score_col=None, seed=config.SEED, step=50):
    """Ratio-corrected Qini: cumulative incremental conversions as coupons
    are sent to customers in ranked order (score_col=None: random order)."""
    if score_col is None:
        ordered = scored.sample(frac=1.0, random_state=seed)
    else:
        ordered = scored.sort_values(score_col, ascending=False, kind="mergesort")
    is_t = (ordered[config.TREATMENT] == 1).to_numpy()
    conv = ordered[config.TARGET].to_numpy()
    cum_t = np.cumsum(conv * is_t)
    cum_c = np.cumsum(conv * (1 - is_t))
    n_t = np.cumsum(is_t)
    n_c = np.cumsum(1 - is_t)
    ratio = np.divide(n_t, n_c, out=np.ones_like(n_t, dtype=float), where=n_c > 0)
    gain = cum_t - cum_c * ratio
    xs = np.arange(1, len(ordered) + 1)
    keep = np.arange(step - 1, len(ordered), step)
    if keep.size == 0 or keep[-1] != len(ordered) - 1:
        keep = np.append(keep, len(ordered) - 1)
    return [(int(xs[i]), float(gain[i])) for i in keep]


def calibration_table(scored):
    """Per true segment: model-predicted uplift vs the holdout's measured
    treated-control difference (the randomization estimate)."""
    rows = []
    for label in config.GROUND_TRUTH_ORDER:
        sub = scored[scored["segment"] == label]
        if len(sub) == 0:
            continue
        stats = strategy_stats(sub)
        rows.append({
            "segment": label,
            "n": int(len(sub)),
            "n_treated": stats["n_treated"], "n_control": stats["n_control"],
            "predicted_uplift_pp": 100.0 * float(sub["uplift"].mean()),
            "actual_uplift_pp": 100.0 * stats["inc_per_1000"] / 1000.0,
            "actual_uplift_se_pp": 100.0 * stats["inc_per_1000_se"] / 1000.0,
        })
    return rows
