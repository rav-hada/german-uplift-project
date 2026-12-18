"""The real-campaign check: sound maths, no leakage, and published numbers that match."""
import json
import os
import sys

import numpy as np
import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "scripts"))
import real_campaign_check as rc


def read(*parts):
    with open(os.path.join(REPO, *parts), encoding="utf-8") as f:
        return f.read()


@pytest.fixture(scope="module")
def published():
    return json.loads(read("reports", "real_campaign.json"))


def test_data_is_the_public_campaign_without_outcome_columns_in_the_features():
    features, treated, visit, spend = rc.load()
    assert len(features) == 42693 and treated.sum() == 21387
    assert not {"visit", "conversion", "spend", "segment"} & set(features.columns)


def test_a_perfect_ranking_beats_a_reversed_one():
    rng = np.random.default_rng(0)
    persuadable = np.repeat([1, 0], 5000)
    treated = rng.integers(0, 2, 10000)
    visit = (rng.random(10000) < 0.1 + 0.4 * persuadable * treated).astype(int)
    ones = np.ones(10000)
    best = rc.measures(np.argsort(-persuadable, kind="stable"), treated, visit, visit, ones)
    worst = rc.measures(np.argsort(persuadable, kind="stable"), treated, visit, visit, ones)
    assert best["visits_0.50"] == pytest.approx(400, abs=40)
    assert worst["visits_0.50"] == pytest.approx(0, abs=40)
    assert best["qini"] > 0 > worst["qini"]


def test_fresh_run_reproduces_the_published_point_estimates(published):
    fresh = rc.analyse(resamples=2)
    for name, values in published["rankings"].items():
        for key, item in values.items():
            assert fresh["rankings"][name][key]["value"] == pytest.approx(item["value"], rel=1e-6)


def test_report_and_readme_match_the_results(published):
    assert read("reports", "real_campaign.md") == rc.render(published)
    readme = read("README.md")
    up, pr = published["rankings"]["uplift"], published["rankings"]["propensity"]
    gap = published["difference"]
    for share in rc.BUDGETS:
        key = "visits_%.2f" % share
        assert "| %.0f%% | %s | %s | %s |" % (
            100 * share, rc.cell(up[key]), rc.cell(pr[key]), rc.cell(gap[key])) in readme
    assert "**%s** against **%s**" % (rc.cell(up["qini"], 1), rc.cell(pr["qini"], 1)) in readme
