"""Fails (exit 1) if the committed report, the results JSON or the README's
CLAIM STRINGS no longer match a fresh run of scripts/targeting_analysis.py.

Drift protection compares long, exact strings composed from the JSON (whole
table rows, whole claim sentences) - never bare short numbers, which can hide
inside other figures and let a mutated cell slip through. EVERY numeric
sentence and table row in the README has a claim string here; the round-3
verdict mutated nine README numbers that the old 21-string list did not
cover, and tests/test_report_claims.py now re-runs exactly those mutations
against check_claims().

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


def _pair(v, se):
    return "{:+,.0f} ± {:,.0f}".format(v, se)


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
    wd = payload["world_design"]
    budgets = payload["budgets"]
    p5 = main["strategies"]["%.2f" % budgets[0]]
    a20u = alt["strategies"]["%.2f" % budgets[-1]]["uplift"]

    claims = []
    # ---- question section ----
    claims.append("%.0f%% of its customer book" % (100 * payload["primary_budget"]))
    claims.append("randomized %.0f/%.0f coupon assignment"
                  % (100 * wd["treatment_share"], 100 * (1 - wd["treatment_share"])))
    claims.append("{:,} simulated German retail customers".format(main["n_rows"]))
    # ---- the answer: intro sentence ----
    claims.append("= %.0f%% of the book = %d coupons on the %s-customer holdout"
                  % (100 * payload["primary_budget"], p["uplift"]["coupons"],
                     "{:,}".format(main["n_test"])))
    # ---- headline table rows (primary budget) ----
    claims.append("| Blanket (random) — the floor, not a company method | %d | %s | %s | %s |"
                  % (p["blanket"]["coupons"], _cell_inc(p["blanket"]),
                     _cell_net(p["blanket"]), _cell_share(p["blanket"])))
    claims.append("| Propensity ranking — the common industry practice | %d | %s | %s | %s |"
                  % (p["propensity"]["coupons"], _cell_inc(p["propensity"]),
                     _cell_net(p["propensity"]), _cell_share(p["propensity"])))
    claims.append("| **Uplift ranking — this repo** | **%d** | **%s** | **%s** | **%s** |"
                  % (p["uplift"]["coupons"], _cell_inc(p["uplift"]),
                     _cell_net(p["uplift"]), _cell_share(p["uplift"])))
    # ---- claim bullet 1 ----
    claims.append("(%s vs the floor's %s)"
                  % (_cell_inc(p["propensity"]), _cell_inc(p["blanket"])))
    claims.append("%.0f%% of its coupons go to sure things, customers who buy at %.0f%% with or without a coupon"
                  % (100 * p["propensity"]["alloc"]["sure_thing"],
                     100 * wd["rules"]["sure_thing"]["base_conversion"]))
    claims.append("the %.0f%% discount is a pure giveaway"
                  % (100 * wd["coupon_discount"]))
    claims.append("%s per 1,000, negative at all three budgets"
                  % _eur_plain(p["propensity"]["net_eur_per_1000"]))
    claims.append("decisively so at %.0f%% and %.0f%%"
                  % (100 * budgets[1], 100 * budgets[2]))
    claims.append("the 5%% draw is %s, within noise"
                  % _pair(p5["propensity"]["net_eur_per_1000"],
                          p5["propensity"]["net_eur_per_1000_se"]))
    # ---- claim bullet 2 ----
    gap_floor = p["uplift"]["inc_per_1000"] - p["blanket"]["inc_per_1000"]
    se_floor = (p["uplift"]["inc_per_1000_se"] ** 2 + p["blanket"]["inc_per_1000_se"] ** 2) ** 0.5
    claims.append("beats the floor by %.0f per 1,000 (%.1f SE)"
                  % (gap_floor, gap_floor / se_floor))
    gap = p["uplift"]["inc_per_1000"] - p["propensity"]["inc_per_1000"]
    gap_se = (p["uplift"]["inc_per_1000_se"] ** 2 + p["propensity"]["inc_per_1000_se"] ** 2) ** 0.5
    claims.append("the propensity ranking by %.0f ± %.0f per 1,000 (%.1f SE)"
                  % (gap, gap_se, gap / gap_se))
    claims.append("(%.0f%% on true persuadables vs %.0f%%)"
                  % (100 * p["uplift"]["alloc"]["persuadable"],
                     100 * p["propensity"]["alloc"]["persuadable"]))
    # ---- claim bullet 3: saturation sentence across budgets ----
    sat = []
    for share in payload["budgets"]:
        s = main["strategies"]["%.2f" % share]["uplift"]
        sat.append("%s (%d coupons" % ("%.0f" % s["inc_per_1000"], s["coupons"]))
    claims.append("fall from %s, 5%% budget) to %s, 10%%) to %s, 20%%)" % tuple(sat))
    # ---- calibration table rows ----
    for seg in ("persuadable", "sure_thing", "lost_cause", "other"):
        r = cal[seg]
        claims.append("| %s | %s | %.1f | %.1f ± %.1f |"
                      % (seg, "{:,}".format(r["n"]), r["predicted_uplift_pp"],
                         r["actual_uplift_pp"], r["actual_uplift_se_pp"]))
    # ---- alt-world paragraph ----
    cal_a = {r["segment"]: r for r in alt["calibration"]}
    claims.append("purchase history (%s) instead of region and age"
                  % wd["alt_rule_text"]["persuadable"])
    claims.append("At the same %.0f%% budget on that world"
                  % (100 * payload["primary_budget"]))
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
    # ---- cost of being wrong ----
    net_gap = p["uplift"]["net_eur_per_1000"] - p["propensity"]["net_eur_per_1000"]
    net_gap_se = (p["uplift"]["net_eur_per_1000_se"] ** 2
                  + p["propensity"]["net_eur_per_1000_se"] ** 2) ** 0.5
    claims.append("costs %.0f incremental conversions and %s per 1,000 coupons"
                  % (gap, "EUR {:,.0f}".format(net_gap)))
    book = int(round(payload["primary_budget"] * main["n_rows"]))
    claims.append("on the full %s-customer book with %s coupons, multiply by %d"
                  % ("{:,}".format(main["n_rows"]), "{:,}".format(book), book // 1000))
    claims.append("the money gap at one budget is %.1f SE vs propensity (uplift's own net vs zero %.1f)"
                  % (abs(net_gap) / net_gap_se,
                     p["uplift"]["net_eur_per_1000"] / p["uplift"]["net_eur_per_1000_se"]))
    claims.append("at the %.0f%% budget shows the reverse failure"
                  % (100 * budgets[-1]))
    claims.append("(net %s per 1,000 there)" % _cell_net(a20u))
    # ---- the designed world (SYNTHETIC): rules table + assignment facts ----
    for seg in ("sure_thing", "persuadable", "lost_cause", "other"):
        effect = wd["rules"][seg]["coupon_effect_pp"]
        cell = "%+.0f pp" % effect if effect else "0 pp"
        if seg == "persuadable":
            cell = "**%+.0f pp**" % effect
        claims.append("| %s | %s | %.0f%% | %s |"
                      % (seg, wd["rule_text"][seg],
                         100 * wd["rules"][seg]["base_conversion"], cell))
    claims.append("Coupons go to %.0f%% of customers at random"
                  % (100 * wd["treatment_share"]))
    claims.append("treated buyers pay %.0f%% less" % (100 * wd["coupon_discount"]))
    # ---- known limits ----
    claims.append("the conversion gap at the 10%% budget is %.0f ± %.0f (%.1f SE)"
                  % (gap, gap_se, gap / gap_se))
    claims.append("the net-revenue gap vs propensity is %.1f SE" % (abs(net_gap) / net_gap_se))
    claims.append("(uplift's own net vs zero: %.1f SE)"
                  % (p["uplift"]["net_eur_per_1000"] / p["uplift"]["net_eur_per_1000_se"]))
    claims.append("(%.0f%% vs %.0f%% on true persuadables)"
                  % (100 * p["uplift"]["alloc"]["persuadable"],
                     100 * p["propensity"]["alloc"]["persuadable"]))
    claims.append("calibration (%.1f ± %.1f pp vs %.1f ± %.1f pp)"
                  % (cal["persuadable"]["actual_uplift_pp"],
                     cal["persuadable"]["actual_uplift_se_pp"],
                     cal["sure_thing"]["actual_uplift_pp"],
                     cal["sure_thing"]["actual_uplift_se_pp"]))
    claims.append("noisy (%.0f ± %.0f at the %.0f%% budget)"
                  % (p5["propensity"]["inc_per_1000"],
                     p5["propensity"]["inc_per_1000_se"], 100 * budgets[0]))
    claims.append("negative at all three, clearly so at %.0f%% and %.0f%%"
                  % (100 * budgets[1], 100 * budgets[2]))
    claims.append("{:,}-customer holdout".format(main["n_test"]))
    # ---- engineering facts the README states (static strings) ----
    claims.append("20 named tests (15 schema tests + 5 range tests)")
    claims.append("rejected by the named tests")
    claims.append("80/20, stratified by treatment, seed 42")
    claims.append("running ZERO gate tests")
    return claims


def _eur_plain(v):
    return "EUR {:+,.0f}".format(v)


def check_claims(payload, readme_text):
    """Every JSON-composed claim string must appear in the README text.
    Returns the list of missing claim strings (empty = no drift)."""
    readme = " ".join(readme_text.split())
    missing = []
    for claim in _claims(payload):
        flattened = " ".join(claim.split())
        if flattened not in readme:
            missing.append(flattened)
    return missing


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
        readme_text = fh.read()

    missing = check_claims(old_json, readme_text)
    if missing:
        sys.exit("FAIL: README no longer matches the analysis. Missing claim strings "
                 "(first 5): %s. Regenerate and update README.md from "
                 "reports/targeting_results.json." % json.dumps(missing[:5], indent=1))

    print("PASS: report and JSON byte-identical on rerun; all %d exact README "
          "claim strings match" % len(_claims(old_json)))


if __name__ == "__main__":
    main()
