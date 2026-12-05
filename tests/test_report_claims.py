"""Round-3 regression guard: the verifier mutated nine README claim strings
and the old 21-string gate passed them all. Every numeric sentence and
table row in the README is now a JSON-composed claim string; this test
re-runs exactly those mutations (plus a few more) against check_claims()
and demands each one is caught."""
import importlib.util
import json
import os

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

MUTATIONS = [
    # the verifier's nine (round-3 verdict)
    ("164 ± 61 per 1,000 (2.7 SE)", "464 ± 11 (9.7 SE)"),
    ("126 ± 55", "926 ± 55"),
    ("-4,421 ± 5,766", "-9,421 ± 5,766"),
    ("-4,832 ± 3,168", "-9,832 ± 3,168"),
    ("35% on true persuadables vs 0%", "35% on true persuadables vs 9%"),
    ("100% of its coupons", "10% of its coupons"),
    ("at 85% with or without", "at 95% with or without"),
    ("calibration (51.3 ± 7.2 pp", "calibration (51.9 ± 7.2 pp"),
    ("with 2,000 coupons", "with 9,000 coupons"),
    # the table-row and world-table twins of the same numbers
    ("| 140 | 44.4 | 51.3 ± 7.2 |", "| 140 | 44.4 | 51.9 ± 7.2 |"),
    (">10 past orders | 85% |", ">10 past orders | 95% |"),
    ("**+50 pp**", "**+5 pp**"),
    # extra guards: headline table cells and the scale sentence
    ("**224 ± 49**", "**224 ± 48**"),
    ("beats the floor by 176", "beats the floor by 1766"),
    ("EUR +9,504 ± 4,562", "EUR +9,504 ± 4,563"),
    ("Coupons go to 50% of customers", "Coupons go to 5% of customers"),
]


def _gate():
    path = os.path.join(REPO, "scripts", "verify_report.py")
    spec = importlib.util.spec_from_file_location("verify_report", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _payload():
    with open(os.path.join(REPO, "reports", "targeting_results.json"),
              encoding="utf-8") as fh:
        return json.load(fh)


def _readme():
    with open(os.path.join(REPO, "README.md"), encoding="utf-8") as fh:
        return fh.read()


def test_unmutated_readme_passes_clean():
    assert _gate().check_claims(_payload(), _readme()) == []


def test_every_verifier_mutation_is_caught():
    gate = _gate()
    payload = _payload()
    readme = _readme()
    for old, new in MUTATIONS:
        assert old in readme, "mutation source missing from README: %r" % old
        missing = gate.check_claims(payload, readme.replace(old, new))
        assert missing, "mutation slipped through the claim gate: %r" % old
