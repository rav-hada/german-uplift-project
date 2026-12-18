"""Fails (exit 1) if the committed report, the results JSON, or any figure in
README.md or docs/method.md no longer matches a fresh run of the analysis.

Whole table rows and sentences are composed from the JSON and looked up in the
documents, so a changed digit cannot hide inside another number.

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
METHOD = os.path.join(REPO, "docs", "method.md")
ANALYSIS = os.path.join(REPO, "scripts", "targeting_analysis.py")


def _cell_inc(s):
    return "%.0f ± %.0f" % (s["inc_per_1000"], s["inc_per_1000_se"])


def _cell_net(s):
    return "EUR {:+,.0f} ± {:,.0f}".format(s["net_eur_per_1000"], s["net_eur_per_1000_se"])


def _pair(v, se):
    return "{:+,.0f} ± {:,.0f}".format(v, se)


def _cell_share(s):
    return "%.0f%%" % (100 * s["alloc"]["persuadable"])


def _readme_claims(payload):
    """Every result the README publishes, composed from the JSON."""
    main = payload["worlds"]["main"]
    budgets = ["%.2f" % b for b in payload["budgets"]]
    p = main["strategies"]["%.2f" % payload["primary_budget"]]
    up, pr, bl = p["uplift"], p["propensity"], p["blanket"]
    row = "| %s | %s | %s | %s |"
    return [
        "In a simulated shop of {:,} retail customers, {:,} of them held out for testing".format(
            main["n_rows"], main["n_test"]),
        "**{:+,.0f}".format(up["net_eur_per_1000"]).replace("**+", "**+EUR ")
        + " net revenue per 1,000 coupons**",
        "loses EUR {:,.0f} on the same budget".format(-pr["net_eur_per_1000"]),
        "**%.0f extra sales per 1,000**, against %.0f for the likely-to-buy ranking and %.0f at random"
        % (up["inc_per_1000"], pr["inc_per_1000"], bl["inc_per_1000"]),
        "%s of them reach customers a coupon can persuade" % _cell_share(up),
        "%d coupons, or %.0f%% of the %s customers held out for testing"
        % (up["coupons"], 100 * payload["primary_budget"], "{:,}".format(main["n_test"])),
        row % ('Send at random ("blanket")', _cell_inc(bl), _cell_net(bl), _cell_share(bl)),
        row % ('Rank by likely to buy ("propensity")', _cell_inc(pr), _cell_net(pr), _cell_share(pr)),
        row % ('**Rank by who the coupon persuades ("uplift")**', "**%s**" % _cell_inc(up),
               "**%s**" % _cell_net(up), "**%s**" % _cell_share(up)),
        "from %s at a 5%% budget to %s at 20%%"
        % (_eur_plain(main["strategies"][budgets[0]]["uplift"]["net_eur_per_1000"]),
           _eur_plain(main["strategies"][budgets[2]]["uplift"]["net_eur_per_1000"])),
    ]


def _method_claims(payload):
    """Every result docs/method.md publishes, composed from the JSON."""
    main, alt = payload["worlds"]["main"], payload["worlds"]["alt"]
    wd = payload["world_design"]
    budgets = ["%.2f" % b for b in payload["budgets"]]
    pb = "%.2f" % payload["primary_budget"]
    p, pa = main["strategies"][pb], alt["strategies"][pb]
    up, pr, bl = p["uplift"], p["propensity"], p["blanket"]

    def gap(a, b, key):
        diff = a[key] - b[key]
        se = (a[key + "_se"] ** 2 + b[key + "_se"] ** 2) ** 0.5
        return diff, se, diff / se

    claims = []
    for seg in ("sure_thing", "persuadable", "lost_cause", "other"):
        effect = wd["rules"][seg]["coupon_effect_pp"]
        cell = "%+.0f pp" % effect if effect else "0 pp"
        if seg == "persuadable":
            cell = "**%s**" % cell
        claims.append("| %s | %s | %.0f%% | %s |"
                      % (seg, wd["rule_text"][seg],
                         100 * wd["rules"][seg]["base_conversion"], cell))
    claims.append("Coupons go to %.0f%% of customers at random; treated buyers pay %.0f%% less"
                  % (100 * wd["treatment_share"], 100 * wd["coupon_discount"]))
    claims.append("80/20, stratified by treatment, seed 42")
    claims.append("{:,}-customer holdout".format(main["n_test"]))

    diff, _, ses = gap(up, bl, "inc_per_1000")
    claims.append("random sending by %.0f extra sales per 1,000 coupons (%.1f standard errors)" % (diff, ses))
    claims.append("propensity ranking by %.0f ± %.0f (%.1f standard errors)" % gap(up, pr, "inc_per_1000"))
    diff, _, ses = gap(up, pr, "net_eur_per_1000")
    claims.append("is EUR {:,.0f} per 1,000 coupons ({:.1f} standard errors)".format(diff, ses))
    claims.append("sends %.0f%% of its coupons to sure things, who buy at %.0f%% with or without one, so the %.0f%% discount"
                  % (100 * pr["alloc"]["sure_thing"],
                     100 * wd["rules"]["sure_thing"]["base_conversion"], 100 * wd["coupon_discount"]))
    nets = [_pair(main["strategies"][b]["propensity"]["net_eur_per_1000"],
                  main["strategies"][b]["propensity"]["net_eur_per_1000_se"]) for b in budgets]
    claims.append("negative at all three budgets: %s at 5%%, %s at 10%% and %s at 20%%" % tuple(nets))
    sat = [main["strategies"][b]["uplift"] for b in budgets]
    claims.append("fall from %.0f (%d coupons, 5%% budget) to %.0f (%d coupons, 10%%) to %.0f (%d coupons, 20%%)"
                  % tuple(x for s in sat for x in (s["inc_per_1000"], s["coupons"])))
    for r in main["calibration"]:
        claims.append("| %s | %s | %.1f | %.1f ± %.1f |"
                      % (r["segment"], "{:,}".format(r["n"]), r["predicted_uplift_pp"],
                         r["actual_uplift_pp"], r["actual_uplift_se_pp"]))
    claims.append("(%s)" % wd["alt_rule_text"]["persuadable"])
    for label, key in (("Blanket", "blanket"), ("Propensity", "propensity"), ("**Uplift**", "uplift")):
        claims.append("| %s | %s | %s | %s |"
                      % (label, _cell_inc(pa[key]), _eur_plain(pa[key]["net_eur_per_1000"]),
                         _cell_share(pa[key])))
    claims.append("turns negative (%s)" % _cell_net(alt["strategies"][budgets[-1]]["uplift"]))
    claims.append("20 named tests (15 schema tests + 5 range tests)")
    return claims


def _eur_plain(v):
    return "EUR {:+,.0f}".format(v)


def check_claims(payload, readme_text, method_text):
    """Every JSON-composed claim string must appear in its document.
    Returns the list of missing claim strings (empty = no drift)."""
    missing = []
    for claims, text in ((_readme_claims(payload), readme_text),
                         (_method_claims(payload), method_text)):
        flat = " ".join(text.split())
        missing += [c for c in claims if c not in flat]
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
    with open(METHOD, encoding="utf-8") as fh:
        method_text = fh.read()

    missing = check_claims(old_json, readme_text, method_text)
    if missing:
        sys.exit("FAIL: README.md or docs/method.md no longer matches the analysis. Missing claim strings "
                 "(first 5): %s. Regenerate and update them from "
                 "reports/targeting_results.json." % json.dumps(missing[:5], indent=1))

    print("PASS: report and JSON byte-identical on rerun; all %d published "
          "claims match" % (len(_readme_claims(old_json)) + len(_method_claims(old_json))))


if __name__ == "__main__":
    main()
