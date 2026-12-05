"""Standalone decision analysis: who should get the next coupon?

Reads the committed synthetic CSV (no database, no Docker needed), evaluates
the targeting strategies on the holdout, and writes - deterministically,
fixed seeds on the pinned requirements.txt:

  reports/targeting_analysis_<date>.md    the checkable report
  reports/targeting_results.json           every number behind it
  reports/figures/qini_curves.svg
  reports/figures/coupon_allocation.svg
  reports/figures/segment_calibration.svg

scripts/verify_report.py fails if the committed report, the JSON or the
README numbers drift from a fresh run.
"""
import argparse
import datetime as dt
import json
import os
import platform
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import pandas as pd
import sklearn

from uplift import config, evaluate, figures
from uplift import generator as world_design_source
from uplift.generator import make_customers
from uplift.model import fit_propensity, fit_t_learner, holdout_split
from uplift.validation import check_frame, normalize

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_CSV = os.path.join(REPO, "data", "german_retail_data.csv")
DEFAULT_REPORTS = os.path.join(REPO, "reports")
DEFAULT_FIGURES = os.path.join(REPO, "reports", "figures")

STRATEGY_ORDER = ("blanket", "propensity", "uplift")
STRATEGY_NAMES = {
    "blanket": "Blanket (random) - the floor, not a company method",
    "propensity": "Propensity ranking - the common industry practice",
    "uplift": "Uplift ranking - this repo's method",
}
ALT_N, ALT_SEED = 20000, 42


def selected_group(scored, strategy, k, seed=config.SEED):
    if strategy == "blanket":
        return evaluate.select_random(scored, k, seed)
    return evaluate.select_top_k(scored, "p_buy" if strategy == "propensity" else "uplift", k)


def run_world(world, source_df):
    staged = normalize(source_df)
    failures = check_frame(staged)
    if failures:
        raise SystemExit("data quality gate failed: %s" % failures)
    train, test = holdout_split(staged)
    t_learner = fit_t_learner(train)
    propensity = fit_propensity(train)
    scored = evaluate.add_scores(test, t_learner, propensity)
    scored = evaluate.add_ground_truth(scored, world)

    strategies = {"%.2f" % share: row
                  for share, row in evaluate.strategy_table(scored, config.BUDGET_SHARES).items()}

    return {
        "n_rows": int(len(staged)),
        "n_train": int(len(train)),
        "n_test": int(len(test)),
        "strategies": strategies,
        "calibration": evaluate.calibration_table(scored),
        "curves": {
            "uplift": [[x, g] for x, g in evaluate.qini_curve(scored, "uplift")],
            "propensity": [[x, g] for x, g in evaluate.qini_curve(scored, "p_buy")],
            "blanket": [[x, g] for x, g in evaluate.qini_curve(scored, None)],
        },
    }


def _eur(v):
    return "EUR {:+,.0f}".format(v)


def _strategy_table(world, share_key):
    rows = ["| Strategy | Coupons | Incr. conversions per 1,000 coupons | "
            "Net revenue per 1,000 coupons | Coupons to true persuadables |",
            "|---|---:|---:|---:|---:|"]
    for strategy in STRATEGY_ORDER:
        s = world["strategies"][share_key][strategy]
        a = s["alloc"]
        rows.append("| %s | %d | %.0f ± %.0f | %s ± %s | %.0f%% |"
                    % (STRATEGY_NAMES[strategy], s["coupons"],
                       s["inc_per_1000"], s["inc_per_1000_se"],
                       _eur(s["net_eur_per_1000"]), "{:,.0f}".format(s["net_eur_per_1000_se"]),
                       100 * a["persuadable"]))
    return rows


def build_report(payload, date_str):
    main = payload["worlds"]["main"]
    alt = payload["worlds"]["alt"]
    pb = "%.2f" % payload["primary_budget"]
    p = main["strategies"][pb]
    pa = alt["strategies"][pb]
    book_coupons = int(round(payload["primary_budget"] * main["n_rows"]))

    L = []
    A = L.append
    A("# Targeting analysis - generated %s by scripts/targeting_analysis.py" % date_str)
    A("")
    A("**Question:** a retailer can send coupons to 10% of its customer book. A")
    A("coupon to a customer who would have bought anyway gives margin away; a")
    A("coupon to a customer who will never buy is wasted. **Who should get the")
    A("next coupon - and does ranking customers by 'likely to buy' (the common")
    A("industry practice) actually pick the right people?**")
    A("")
    A("**Data: SYNTHETIC, by design** - {:,} simulated German retail customers with a"
      .format(main["n_rows"]))
    A("randomized 50/50 coupon assignment. The world has designed true segments")
    A("(documented below); the models never see them. Treated buyers pay 20%")
    A("less (the coupon), and that discount is inside `spend_eur`, so every EUR")
    A("figure below already carries the cost of the coupon.")
    A("")
    A("## Candidate questions considered (and why this one)")
    A("")
    A("1. **Who should get the next coupon? (chosen)** - the decision the pipeline's")
    A("   scores exist for; it has the comparator companies actually run (propensity")
    A("   ranking), the randomized assignment supports an honest holdout estimate,")
    A("   and the cost of being wrong is concrete margin.")
    A("2. *Did the campaign break even?* - one aggregate number; a t-test on the whole")
    A("   campaign, not a targeting decision. Rejected: it exercises no model and")
    A("   answers no future budget question.")
    A("3. *What coupon depth is optimal?* - rejected: the world has a single fixed")
    A("   20% discount and no price sensitivity; answering it needs a new data-")
    A("   generating process whose answer would be assumed, not discovered.")
    A("4. *Which lapsed customers can be won back?* - rejected: recency marks only the")
    A("   lost-cause rule here; the targeting question already covers where coupons")
    A("   are wasted on exactly those customers.")
    A("")
    A("## Discipline")
    A("")
    A("- Split before any fitting: {:,} train / {:,} holdout (80/20, stratified by"
      .format(main["n_train"], main["n_test"]))
    A("  treatment, seed 42). Every reported number is holdout-only.")
    A("- Effects are estimated from the 50/50 randomization inside the holdout")
    A("  (conversion(treated) - conversion(control) per selected group) - no")
    A("  model assumption needed for that difference.")
    A("- Ground-truth segment labels are evaluation-only, never model features.")
    A("- Model class and hyperparameters unchanged from round 1 (RandomForest, 100")
    A("  trees, depth 5); nothing was tuned on the holdout.")
    A("- Fixed seeds, pinned `requirements.txt`; reruns are byte-identical")
    A("  (`scripts/verify_report.py` proves it and the test suite checks it).")
    A("")
    A("## The answer (holdout: {:,} customers; budgets are shares of the book)"
      .format(main["n_test"]))
    A("")
    A("*Blanket row:* coupons to random customers realize, in expectation, the")
    A("holdout-wide randomized difference; a single realized draw of that size")
    A("scatters around it by roughly the stated SE (the Qini diagonal shows the")
    A("wander).")
    A("")
    for share in payload["budgets"]:
        key = "%.2f" % share
        A("### Budget: %.0f%% of the book (%d coupons)"
          % (100 * share, main["strategies"][key]["uplift"]["coupons"]))
        A("")
        L.extend(_strategy_table(main, key))
        A("")
    A("Reading the 10%% budget: uplift ranking turns %d coupons into %.0f ± %.0f"
      % (p["uplift"]["coupons"], p["uplift"]["inc_per_1000"], p["uplift"]["inc_per_1000_se"]))
    A("incremental conversions per 1,000 sent; the propensity ranking, the common"
      " practice, gets %.0f ± %.0f - and its selections buy LESS net revenue"
      % (p["propensity"]["inc_per_1000"], p["propensity"]["inc_per_1000_se"]))
    A("than the same customers would have paid without the coupon (%s per 1,000)."
      % _eur(p["propensity"]["net_eur_per_1000"]))
    A("")
    gap = p["uplift"]["inc_per_1000"] - p["propensity"]["inc_per_1000"]
    gap_se = (p["uplift"]["inc_per_1000_se"] ** 2
              + p["propensity"]["inc_per_1000_se"] ** 2) ** 0.5
    cal = {row["segment"]: row for row in main["calibration"]}
    cal_a = {row["segment"]: row for row in alt["calibration"]}
    A("Sized honestly: the uplift-vs-propensity gap at this budget is %.0f ± %.0f"
      % (gap, gap_se))
    A("per 1,000 coupons (%.1f SE) - real, but one draw of one holdout. The"
      % (gap / gap_se))
    A("tighter evidence is where the coupons land (%.0f%% of uplift's coupons go"
      % (100 * p["uplift"]["alloc"]["persuadable"]))
    A("to true persuadables vs %.0f%% for propensity) and the calibration table"
      % (100 * p["propensity"]["alloc"]["persuadable"]))
    A("(persuadables measured at %.1f ± %.1f pp vs sure things at %.1f ± %.1f pp)."
      % (cal["persuadable"]["actual_uplift_pp"], cal["persuadable"]["actual_uplift_se_pp"],
         cal["sure_thing"]["actual_uplift_pp"], cal["sure_thing"]["actual_uplift_se_pp"]))
    A("The three budget rows share one holdout; they are not three independent")
    A("confirmations.")
    A("")
    A("![Qini curves](figures/qini_curves.svg)")
    A("")
    A("![Coupon allocation](figures/coupon_allocation.svg)")
    A("")
    A("## Calibration: the model rediscovers the world's true segments")
    A("")
    A("Round 1 hand-coded the 'Young Bavarian' hunch. Round 2's model was given")
    A("no segment rule at all - the table below is its predicted uplift against")
    A("the holdout's measured treated-control difference, grouped by what was")
    A("actually true:")
    A("")
    A("| True segment | n | Predicted uplift (pp) | Measured uplift (pp) |")
    A("|---|---:|---:|---:|")
    for row in main["calibration"]:
        A("| %s | %d | %.1f | %.1f ± %.1f |"
          % (row["segment"], row["n"], row["predicted_uplift_pp"],
             row["actual_uplift_pp"], row["actual_uplift_se_pp"]))
    A("")
    A("![Segment calibration](figures/segment_calibration.svg)")
    A("")
    A("## The alternate world: it is not re-encoding the known answer")
    A("")
    A("The same pipeline, same seeds, same hyperparameters - but the world's")
    A("persuadables are now defined by purchase history (recency <= 60 days and")
    A("history value >= EUR 800) instead of region and age, so anything that")
    A("merely re-learns the round-1 Bavaria rule fails. Results at the 10% budget")
    A("on that world's holdout:")
    A("")
    L.extend(_strategy_table(alt, pb))
    A("")
    A("Uplift ranking finds the new persuadables too (%.0f%% of its coupons go to"
      % (100 * pa["uplift"]["alloc"]["persuadable"]))
    A("true persuadables vs %.0f%% for propensity ranking), and the measured"
      % (100 * pa["propensity"]["alloc"]["persuadable"]))
    A("persuadable uplift on that world is %.1f ± %.1f pp: the method, not"
      % (cal_a["persuadable"]["actual_uplift_pp"],
         cal_a["persuadable"]["actual_uplift_se_pp"]))
    A("the hunch, is what works.")
    alt20 = alt["strategies"]["%.2f" % 0.20]["uplift"]
    A("")
    A("And the ranking runs out: at the 20% budget on the alt world the")
    A("selection extends past the true persuadables and nets %s ± %s per"
      % (_eur(alt20["net_eur_per_1000"]), "{:,.0f}".format(alt20["net_eur_per_1000_se"])))
    A("1,000 coupons - the supply of persuadables, not the ranking, is the")
    A("binding constraint.")
    A("")
    A("## Cost of being wrong")
    A("")
    A("Per 1,000 coupons at the 10% budget: choosing the propensity ranking over")
    A("uplift ranking costs %.0f incremental conversions and %s of net revenue"
      % (p["uplift"]["inc_per_1000"] - p["propensity"]["inc_per_1000"],
         _eur(p["uplift"]["net_eur_per_1000"] - p["propensity"]["net_eur_per_1000"]).replace("EUR +", "EUR ")))
    A("(the rates are intensive, so they scale: on the full {:,}-customer book with"
      .format(main["n_rows"]))
    A("{:,} coupons, multiply by {:,}). The mechanism is visible in the allocation"
      .format(book_coupons, book_coupons // 1000))
    A("figure: propensity sends %.0f%% of its coupons to sure things - customers"
      % (100 * p["propensity"]["alloc"]["sure_thing"]))
    A("who buy at 85% with or without a coupon - so the 20% discount is a pure")
    A("giveaway, while it misses the customers who only convert when treated.")
    A("")
    A("## Recommendation a hiring manager can judge")
    A("")
    A("1. Judge a targeting model by incremental conversions and net revenue per")
    A("   coupon, measured against what the company actually runs - never by")
    A("   conversion probability, which rewards targeting the sure things.")
    A("2. In this world the decision is unambiguous: rank by uplift, send to the")
    A("   top of that ranking. The propensity ranking - the common practice -")
    A("   destroys value per coupon sent.")
    A("3. The pattern behind both: the money is in the customers the coupon")
    A("   changes, and only the causal framing can find them. That claim is sized")
    A("   to this simulated world - on real campaign data the same evaluation")
    A("   (randomized holdout, incremental-per-coupon) is the check to run first.")
    A("")
    A("## Rerun")
    A("")
    A("```bash")
    A("python scripts/targeting_analysis.py        # regenerates this report byte-identically")
    A("python -m pytest                           # the test suite")
    A("python scripts/verify_report.py             # fails if any committed number drifts")
    A("```")
    A("")
    return "\n".join(L)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the targeting decision analysis")
    parser.add_argument("--csv", default=DEFAULT_CSV)
    parser.add_argument("--date", default=dt.date.today().isoformat())
    parser.add_argument("--reports-dir", default=DEFAULT_REPORTS)
    parser.add_argument("--figures-dir", default=DEFAULT_FIGURES)
    args = parser.parse_args(argv)

    main_df = pd.read_csv(args.csv)
    results = {
        "main": run_world("main", main_df),
        "alt": run_world("alt", make_customers(n=ALT_N, seed=ALT_SEED, world="alt")),
    }
    payload = {
        "date": args.date,
        "primary_budget": config.PRIMARY_BUDGET,
        "budgets": list(config.BUDGET_SHARES),
        "world_design": {
            "treatment_share": world_design_source.TREATMENT_SHARE,
            "coupon_discount": world_design_source.COUPON_DISCOUNT,
            "rules": {seg: {"base_conversion": base,
                            "coupon_effect_pp": 100 * effect}
                      for seg, (base, effect)
                      in world_design_source.RULES["main"].items()},
            "rule_text": world_design_source.RULE_TEXT["main"],
            "alt_rule_text": world_design_source.RULE_TEXT["alt"],
        },
        "worlds": results,
        "environment": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scikit_learn": sklearn.__version__,
        },
    }

    os.makedirs(args.reports_dir, exist_ok=True)
    report_path = os.path.join(args.reports_dir, "targeting_analysis_%s.md" % args.date)
    json_path = os.path.join(args.reports_dir, "targeting_results.json")

    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, sort_keys=True)
        fh.write("\n")
    with open(report_path, "w", encoding="utf-8") as fh:
        fh.write(build_report(payload, args.date))
        fh.write("\n")

    pb = "%.2f" % config.PRIMARY_BUDGET
    main_world = results["main"]
    fig_data_alloc = {}
    for strategy in STRATEGY_ORDER:
        s = main_world["strategies"][pb][strategy]
        fig_data_alloc[strategy] = dict(s["alloc"])
        fig_data_alloc[strategy]["coupons"] = s["coupons"]

    figures.qini_svg(
        [(name, [tuple(pt) for pt in main_world["curves"][name]]) for name in
         ("uplift", "propensity", "blanket")],
        os.path.join(args.figures_dir, "qini_curves.svg"),
        "Uplift vs propensity vs blanket",
        "Simulated world · cumulative incremental conversions (holdout)",
    )
    figures.allocation_svg(
        fig_data_alloc,
        os.path.join(args.figures_dir, "coupon_allocation.svg"),
        "Where the coupons go (10% budget)",
        "Simulated world · true segments from the generator's hidden rules",
    )
    figures.calibration_svg(
        main_world["calibration"],
        os.path.join(args.figures_dir, "segment_calibration.svg"),
        "Predicted vs measured uplift",
        "Simulated world · by true segment (holdout, ±SE)",
    )

    p = main_world["strategies"][pb]
    print("report:  %s" % report_path)
    print("numbers: %s" % json_path)
    print("10%% budget: uplift %.0f inc conv / 1,000 coupons vs propensity %.0f, blanket %.0f"
          % (p["uplift"]["inc_per_1000"], p["propensity"]["inc_per_1000"],
             p["blanket"]["inc_per_1000"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
