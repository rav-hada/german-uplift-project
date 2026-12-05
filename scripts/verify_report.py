"""Fails (exit 1) if the committed report, the results JSON or the README's
CLAIM STRINGS no longer match a fresh run of scripts/targeting_analysis.py.

Drift protection compares long, exact strings composed from the JSON (whole
table rows, whole claim sentences) - never bare short numbers, which can hide
inside other figures and let a mutated cell slip through.

    python scripts/verify_report.py
"""
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORTS = os.path.join(REPO, "reports")
README = os.path.join(REPO, "README.md")
ANALYSIS = os.path.join(REPO, "scripts", "targeting_analysis.py")


def _cell_inc(s):
    return "%.0f ± %.0f" % (s["inc_per_1000"], s["inc_per_1000_se"])


def _cell_net(s):
    return "EUR {:+,.0f} ± {:,.0f}".format(s["net_eur_per_1000"], s["net_eur_per_1000_se"])


def _cell_share(s):
    return "%.0f%%" % (100 * s["alloc"]["persuadable"])


def _claims(payload):
    """The exact strings the README claims, composed from the JSON."""
    main = payload["worlds"]["main"]
    alt = payload["worlds"]["alt"]
    pb = "%.2f" % payload["primary_budget"]
    p = main["strategies"][pb]
    pa = alt["strategies"][pb]
    cal = {r["segment"]: r for r in main["calibration"]}
    cal_a = {r["segment"]: r for r in alt["calibration"]}

    claims = []
    # headline table rows (10% budget)
    claims.append("| Blanket (random) — the floor, not a company method | %d | %s | %s | %s |"
                  % (p["blanket"]["coupons"], _cell_inc(p["blanket"]),
                     _cell_net(p["blanket"]), _cell_share(p["blanket"])))
    claims.append("| Propensity ranking — the common industry practice | %d | %s | %s | %s |"
                  % (p["propensity"]["coupons"], _cell_inc(p["propensity"]),
                     _cell_net(p["propensity"]), _cell_share(p["propensity"])))
    claims.append("| **Uplift ranking — this repo** | **%d** | **%s** | **%s** | **%s** |"
                  % (p["uplift"]["coupons"], _cell_inc(p["uplift"]),
                     _cell_net(p["uplift"]), _cell_share(p["uplift"])))
    # saturation sentence across budgets
    sat = []
    for share in payload["budgets"]:
        s = main["strategies"]["%.2f" % share]["uplift"]
        sat.append("%s (%d coupons" % ("%.0f" % s["inc_per_1000"], s["coupons"]))
    claims.append("fall from %s, 5%% budget) to %s, 10%%) to %s, 20%%)" % tuple(sat))
    # floor-vs-propensity and money-gap claim sentences
    gap_floor = p["uplift"]["inc_per_1000"] - p["blanket"]["inc_per_1000"]
    se_floor = (p["uplift"]["inc_per_1000_se"] ** 2 + p["blanket"]["inc_per_1000_se"] ** 2) ** 0.5
    claims.append("beats the floor by %.0f per 1,000 (%.1f SE)"
                  % (gap_floor, gap_floor / se_floor))
    gap = p["uplift"]["inc_per_1000"] - p["propensity"]["inc_per_1000"]
    gap_se = (p["uplift"]["inc_per_1000_se"] ** 2 + p["propensity"]["inc_per_1000_se"] ** 2) ** 0.5
    net_gap = p["uplift"]["net_eur_per_1000"] - p["propensity"]["net_eur_per_1000"]
    net_gap_se = (p["uplift"]["net_eur_per_1000_se"] ** 2
                  + p["propensity"]["net_eur_per_1000_se"] ** 2) ** 0.5
    claims.append("(%s vs the floor's %s)" % (_cell_inc(p["propensity"]), _cell_inc(p["blanket"])))
    claims.append("%s per 1,000, negative at all three budgets" % _eur_plain(p["propensity"]["net_eur_per_1000"]))
    claims.append("the conversion gap at the 10%% budget is %.0f ± %.0f (%.1f SE)"
                  % (gap, gap_se, gap / gap_se))
    claims.append("the net-revenue gap vs propensity is %.1f SE" % (abs(net_gap) / net_gap_se))
    claims.append("(uplift's own net vs zero: %.1f SE)"
                  % (p["uplift"]["net_eur_per_1000"] / p["uplift"]["net_eur_per_1000_se"]))
    # calibration table rows
    for seg in ("persuadable", "sure_thing", "lost_cause", "other"):
        r = cal[seg]
        claims.append("| %s | %s | %.1f | %.1f ± %.1f |"
                      % (seg, "{:,}".format(r["n"]), r["predicted_uplift_pp"],
                         r["actual_uplift_pp"], r["actual_uplift_se_pp"]))
    # alt-world claim sentence
    claims.append("uplift %s with %s of coupons on true persuadables (measured persuadable uplift %.1f ± %.1f pp), propensity %s with %s, blanket %s"
                  % (_cell_inc(pa["uplift"]), _cell_share(pa["uplift"]),
                     cal_a["persuadable"]["actual_uplift_pp"],
                     cal_a["persuadable"]["actual_uplift_se_pp"],
                     _cell_inc(pa["propensity"]), _cell_share(pa["propensity"]),
                     _cell_inc(pa["blanket"])))
    claims.append("(net revenue per 1,000 coupons: blanket %s, propensity %s, uplift %s)"
                  % (_eur_plain(pa["blanket"]["net_eur_per_1000"]),
                     _eur_plain(pa["propensity"]["net_eur_per_1000"]),
                     _eur_plain(pa["uplift"]["net_eur_per_1000"])))
    # cost-of-wrong sentence
    claims.append("costs %.0f incremental conversions and %s per 1,000 coupons"
                  % (gap, "EUR {:,.0f}".format(net_gap)))
    # scale sentence + counts
    claims.append("{:,} simulated German retail customers".format(main["n_rows"]))
    claims.append("{:,}-customer holdout".format(main["n_test"]))
    # gate + environment claims (static strings the README must keep)
    claims.append("20 named tests (15 schema tests + 5 range tests)")
    claims.append("rejected by the named tests")
    return claims


def _eur_plain(v):
    return "EUR {:+,.0f}".format(v)


def main():
    committed = sorted(glob.glob(os.path.join(REPORTS, "targeting_analysis_*.md")))
    if not committed:
        sys.exit("FAIL: no committed report found under reports/")
    report_path = committed[-1]
    date = re.search(r"targeting_analysis_(\d{4}-\d{2}-\d{2})\.md$", report_path).group(1)

    tmp = tempfile.mkdtemp(prefix="uplift-verify-")
    subprocess.run([sys.executable, ANALYSIS, "--date", date,
                    "--reports-dir", tmp, "--figures-dir", os.path.join(tmp, "figures")],
                   check=True, capture_output=True)

    with open(report_path, encoding="utf-8") as fh:
        old_report = fh.read()
    with open(os.path.join(tmp, "targeting_analysis_%s.md" % date), encoding="utf-8") as fh:
        new_report = fh.read()
    if old_report != new_report:
        sys.exit("FAIL: committed report differs from a fresh run (rerun with "
                 "scripts/targeting_analysis.py --date %s and diff)" % date)

    with open(os.path.join(REPORTS, "targeting_results.json"), encoding="utf-8") as fh:
        old_json = json.load(fh)
    with open(os.path.join(tmp, "targeting_results.json"), encoding="utf-8") as fh:
        new_json = json.load(fh)
    old_env = old_json.pop("environment", None)
    new_json.pop("environment", None)
    if old_json != new_json:
        sys.exit("FAIL: committed targeting_results.json differs from a fresh run "
                 "(environment versions are ignored)")
    old_json["environment"] = old_env

    with open(README, encoding="utf-8") as fh:
        readme = " ".join(fh.read().split())  # wrap-proof: newlines -> spaces

    missing = [" ".join(c.split()) for c in _claims(old_json)
               if " ".join(c.split()) not in readme]
    if missing:
        sys.exit("FAIL: README no longer matches the analysis. Missing claim strings "
                 "(first 5): %s. Regenerate and update README.md from "
                 "reports/targeting_results.json." % json.dumps(missing[:5], indent=1))

    print("PASS: report and JSON byte-identical on rerun; all %d exact README "
          "claim strings match" % len(_claims(old_json)))


if __name__ == "__main__":
    main()
