"""Does uplift ranking also win on a real campaign?

Kevin Hillstrom's public MineThatData email test (2008): 64,000 customers,
randomly sent a men's email, a women's email or nothing.

The design was fixed before any result was seen:
  - women's email against no email; primary outcome: a site visit within two weeks
  - the same models and settings as the simulated shop, nothing tuned
  - every customer is scored by models that never saw them (5 folds)
  - primary comparison: uplift against propensity ranking at a 10% budget
  - 95% intervals from 2,000 resamples of customers, with the scores held fixed

Writes reports/real_campaign.json and reports/real_campaign.md.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold

from uplift import config

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(REPO, "data", "hillstrom_email_2008.csv")
REPORTS = os.path.join(REPO, "reports")
BUDGETS = (0.10, 0.20, 0.30, 0.50)
PRIMARY = 0.10
FOLDS = 5
RESAMPLES = 2000


def load(path=DATA):
    """Women's email and no-email customers, with numeric features."""
    raw = pd.read_csv(path)
    raw = raw[raw["segment"].isin(["Womens E-Mail", "No E-Mail"])].reset_index(drop=True)
    features = pd.get_dummies(
        raw[["recency", "history", "mens", "womens", "newbie", "zip_code", "channel"]],
        columns=["zip_code", "channel"], dtype=int)
    treated = (raw["segment"] == "Womens E-Mail").astype(int).to_numpy()
    return features, treated, raw["visit"].to_numpy(), raw["spend"].to_numpy()


def cross_fitted_scores(features, treated, visit):
    """Uplift and propensity scores from models that never saw the customer."""
    uplift, propensity = np.zeros(len(visit)), np.zeros(len(visit))
    folds = StratifiedKFold(FOLDS, shuffle=True, random_state=config.SEED)

    def predict(rows, test):
        model = RandomForestClassifier(**config.MODEL_PARAMS).fit(features.iloc[rows], visit[rows])
        return model.predict_proba(features.iloc[test])[:, 1]

    for train, test in folds.split(features, 2 * treated + visit):
        uplift[test] = predict(train[treated[train] == 1], test) - predict(train[treated[train] == 0], test)
        propensity[test] = predict(train, test)
    return {"uplift": uplift, "propensity": propensity}


def _rate_gap(outcome, treated, weight):
    emailed, held = weight * treated, weight * (1 - treated)
    return (outcome * emailed).sum() / emailed.sum() - (outcome * held).sum() / held.sum()


def measures(order, treated, visit, spend, weight):
    """Extra visits and spend per 1,000 emails at each budget, and the Qini area."""
    t, v, s, w = treated[order], visit[order], spend[order], weight[order]
    reached = np.cumsum(w)
    out = {}
    for share in BUDGETS:
        k = int(np.searchsorted(reached, share * reached[-1])) + 1
        out["visits_%.2f" % share] = 1000 * _rate_gap(v[:k], t[:k], w[:k])
        out["spend_%.2f" % share] = 1000 * _rate_gap(s[:k], t[:k], w[:k])
    n_t, n_c = np.cumsum(w * t), np.cumsum(w * (1 - t))
    gain = np.cumsum(v * w * t) - np.cumsum(v * w * (1 - t)) * np.divide(
        n_t, n_c, out=np.zeros(len(t)), where=n_c > 0)
    # Area above random sending, as extra visits per 1,000 customers.
    out["qini"] = 1000 * float(np.average(gain - gain[-1] * reached / reached[-1], weights=w)) / n_t[-1]
    return out


def analyse(resamples=RESAMPLES):
    features, treated, visit, spend = load()
    scores = cross_fitted_scores(features, treated, visit)
    orders = {name: np.argsort(-score, kind="stable") for name, score in scores.items()}
    ones = np.ones(len(visit))
    point = {name: measures(order, treated, visit, spend, ones) for name, order in orders.items()}

    rng = np.random.default_rng(config.SEED)
    draws = {name: [] for name in orders}
    everyone = []
    for _ in range(resamples):
        weight = rng.multinomial(len(visit), ones / len(visit)).astype(float)
        everyone.append(1000 * _rate_gap(visit, treated, weight))
        for name, order in orders.items():
            draws[name].append(measures(order, treated, visit, spend, weight))

    def interval(values):
        return [float(x) for x in np.percentile(values, [2.5, 97.5])]

    result = {"customers": int(len(visit)), "emailed": int(treated.sum()), "resamples": resamples,
              "random_visits": float(1000 * _rate_gap(visit, treated, ones)), "random_visits_ci": interval(everyone),
              "rankings": {}, "difference": {}}
    for name in orders:
        result["rankings"][name] = {
            key: {"value": float(value), "ci": interval([d[key] for d in draws[name]])}
            for key, value in point[name].items()}
    for key in point["uplift"]:
        gap = [u[key] - p[key] for u, p in zip(draws["uplift"], draws["propensity"])]
        result["difference"][key] = {
            "value": float(point["uplift"][key] - point["propensity"][key]), "ci": interval(gap)}
    return result


def cell(item, digits=0):
    return "{:,.{d}f} ({:,.{d}f} to {:,.{d}f})".format(item["value"], *item["ci"], d=digits)


def render(result):
    up, pr, gap = result["rankings"]["uplift"], result["rankings"]["propensity"], result["difference"]
    lines = [
        "# Check on a real campaign", "",
        "Kevin Hillstrom's public email test: {:,} customers, {:,} of them randomly sent the women's email. "
        "Made by `scripts/real_campaign_check.py`; brackets are 95% intervals.".format(
            result["customers"], result["emailed"]), "",
        "## Extra site visits per 1,000 emails", "",
        "Sending to everyone, or at random, brings {:.0f} ({:.0f} to {:.0f}).".format(
            result["random_visits"], *result["random_visits_ci"]), "",
        "| Budget | Rank by who the email persuades | Rank by likely to visit | Difference |",
        "|---|---:|---:|---:|"]
    for share in BUDGETS:
        key = "visits_%.2f" % share
        lines.append("| %.0f%% of customers | %s | %s | %s |" % (100 * share, cell(up[key]), cell(pr[key]), cell(gap[key])))
    lines += ["", "## Extra spend per 1,000 emails, in US dollars", "",
              "| Budget | Rank by who the email persuades | Rank by likely to visit | Difference |",
              "|---|---:|---:|---:|"]
    for share in BUDGETS:
        key = "spend_%.2f" % share
        lines.append("| %.0f%% of customers | %s | %s | %s |" % (100 * share, cell(up[key]), cell(pr[key]), cell(gap[key])))
    lines += ["", "## Across all budgets", "",
              "Qini area, the average extra visits per 1,000 emailed customers above random sending: "
              "**%s** for uplift ranking and **%s** for likely-to-visit ranking; difference %s." % (
                  cell(up["qini"], 1), cell(pr["qini"], 1), cell(gap["qini"], 1)), ""]
    return "\n".join(lines)


def main():
    result = analyse()
    with open(os.path.join(REPORTS, "real_campaign.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, sort_keys=True)
        f.write("\n")
    with open(os.path.join(REPORTS, "real_campaign.md"), "w", encoding="utf-8") as f:
        f.write(render(result))
    print(render(result))


if __name__ == "__main__":
    main()
