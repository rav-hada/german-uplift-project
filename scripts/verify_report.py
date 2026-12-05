"""Fails (exit 1) if the committed report, the results JSON or the README
numbers no longer match a fresh run of scripts/targeting_analysis.py.

Run it after any change to the generator, the models or the evaluation:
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


def _eur(v):
    return "EUR {:+,.0f}".format(v)


def main():
    committed = sorted(glob.glob(os.path.join(REPORTS, "targeting_analysis_*.md")))
    if not committed:
        sys.exit("FAIL: no committed report found under reports/")
    report_path = committed[-1]
    date = re.search(r"targeting_analysis_(\d{4}-\d{2}-\d{2})\.md$", report_path).group(1)

    tmp = tempfile.mkdtemp(prefix="uplift-verify-")
    cmd = [sys.executable, ANALYSIS, "--date", date,
           "--reports-dir", tmp, "--figures-dir", os.path.join(tmp, "figures")]
    subprocess.run(cmd, check=True, capture_output=True)

    fresh_report = os.path.join(tmp, "targeting_analysis_%s.md" % date)
    with open(report_path, encoding="utf-8") as fh:
        old_report = fh.read()
    with open(fresh_report, encoding="utf-8") as fh:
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
        readme = fh.read()

    # The claims the README makes, in the exact formats it writes them.
    main = old_json["worlds"]["main"]
    alt = old_json["worlds"]["alt"]
    pb = "%.2f" % old_json["primary_budget"]
    p = main["strategies"][pb]
    pa = alt["strategies"][pb]
    cal = {r["segment"]: r for r in main["calibration"]}
    cal_a = {r["segment"]: r for r in alt["calibration"]}

    checks = ["{:,}".format(main["n_rows"]), "{:,}".format(main["n_test"])]
    for strategy in ("blanket", "propensity", "uplift"):
        s = p[strategy]
        checks += ["%.0f" % s["inc_per_1000"], "%.0f" % s["inc_per_1000_se"],
                   _eur(s["net_eur_per_1000"]), "{:,.0f}".format(s["net_eur_per_1000_se"]),
                   "%.0f%%" % (100 * s["alloc"]["persuadable"])]
    for share in old_json["budgets"]:
        s = main["strategies"]["%.2f" % share]["uplift"]
        checks += ["%.0f" % s["inc_per_1000"], "%d" % s["coupons"]]
    for seg in ("persuadable", "sure_thing", "lost_cause", "other"):
        row = cal[seg]
        checks += ["%.1f" % row["predicted_uplift_pp"], "%.1f" % row["actual_uplift_pp"],
                   "%.1f" % row["actual_uplift_se_pp"]]
    for strategy in ("blanket", "propensity", "uplift"):
        s = pa[strategy]
        checks += ["%.0f" % s["inc_per_1000"], _eur(s["net_eur_per_1000"]),
                   "%.0f%%" % (100 * s["alloc"]["persuadable"])]
    checks.append("%.1f" % cal_a["persuadable"]["actual_uplift_pp"])

    missing = [c for c in checks if c not in readme]
    if missing:
        sys.exit("FAIL: README no longer matches the analysis (missing: %s). "
                 "Regenerate and update README.md from reports/targeting_results.json."
                 % ", ".join(missing[:10]))

    print("PASS: report and JSON byte-identical on rerun; all %d README numbers match"
          % len(checks))


if __name__ == "__main__":
    main()
