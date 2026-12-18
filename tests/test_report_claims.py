"""The published numbers are guarded: changing any one of them in README.md or
docs/method.md must be caught by scripts/verify_report.py."""
import importlib.util
import json
import os

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

README_MUTATIONS = [
    ("+EUR 9,504", "+EUR 9,604"),
    ("loses EUR 11,188", "loses EUR 11,988"),
    ("**224 extra sales", "**324 extra sales"),
    ("35% of them", "45% of them"),
    ("**224 ± 49**", "**224 ± 48**"),
    ("EUR +9,504 ± 4,562", "EUR +9,504 ± 4,563"),
    ("EUR +23,241", "EUR +28,241"),
]
METHOD_MUTATIONS = [
    ("164 ± 61", "464 ± 11"),
    ("EUR 20,692", "EUR 29,692"),
    ("-4,421 ± 5,766", "-9,421 ± 5,766"),
    ("100% of its coupons", "10% of its coupons"),
    ("at 85% with or without", "at 95% with or without"),
    ("| 140 | 44.4 | 51.3 ± 7.2 |", "| 140 | 44.4 | 51.9 ± 7.2 |"),
    (">10 past orders | 85% |", ">10 past orders | 95% |"),
    ("**+50 pp**", "**+5 pp**"),
    ("249 ± 48", "349 ± 48"),
    ("-4,832 ± 3,168", "-9,832 ± 3,168"),
    ("Coupons go to 50% of customers", "Coupons go to 5% of customers"),
]


def _read(*parts):
    with open(os.path.join(REPO, *parts), encoding="utf-8") as fh:
        return fh.read()


@pytest.fixture(scope="module")
def published():
    path = os.path.join(REPO, "scripts", "verify_report.py")
    spec = importlib.util.spec_from_file_location("verify_report", path)
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)
    payload = json.loads(_read("reports", "targeting_results.json"))
    return gate, payload, _read("README.md"), _read("docs", "method.md")


def test_published_numbers_match_the_results(published):
    gate, payload, readme, method = published
    assert gate.check_claims(payload, readme, method) == []


def test_every_changed_number_is_caught(published):
    gate, payload, readme, method = published
    for old, new in README_MUTATIONS:
        assert old in readme, "not in README.md: %r" % old
        assert gate.check_claims(payload, readme.replace(old, new), method), old
    for old, new in METHOD_MUTATIONS:
        assert old in method, "not in docs/method.md: %r" % old
        assert gate.check_claims(payload, readme, method.replace(old, new)), old
