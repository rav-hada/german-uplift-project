# Discounts that pay: who should get the next coupon?

**The problem.** A retailer can afford coupons for one customer in ten. Giving them to the likeliest buyers looks sensible, and it loses money: those customers would have bought anyway.

**The result.** In a simulated shop of 20,000 retail customers, 4,000 of them held out for testing, ranking people by how much a coupon changes their decision earns **+EUR 9,504 net revenue per 1,000 coupons**. Ranking by likelihood to buy loses EUR 11,188 on the same budget.

**Why it works.** The coupons bring **224 extra sales per 1,000**, against 60 for the likely-to-buy ranking and 49 at random, because 35% of them reach customers a coupon can persuade.

![Who receives the coupons under each ranking](reports/figures/coupon_allocation.svg)

## Results

A budget of 400 coupons, or 10% of the 4,000 customers held out for testing:

| Who gets the coupon | Extra sales per 1,000 coupons | Net revenue per 1,000 coupons | Coupons to persuadable customers |
|---|---:|---:|---:|
| Send at random ("blanket") | 49 ± 16 | EUR -4,889 ± 1,460 | 4% |
| Rank by likely to buy ("propensity") | 60 ± 38 | EUR -11,188 ± 3,895 | 0% |
| **Rank by who the coupon persuades ("uplift")** | **224 ± 49** | **EUR +9,504 ± 4,562** | **35%** |

*Extra sales are sales that happen only because of the coupon. The coupon's cost is already inside net revenue. ± is one standard error.*

What a marketing team can take from this:

- **Judge targeting by money per coupon.** The likeliest buyers score well on conversion and still lose money.
- **Keep the budget tight.** Net revenue per 1,000 coupons falls from EUR +23,241 at a 5% budget to EUR +4,248 at 20%, as coupons run past the customers they can change.
- **Try it on your own campaign.** It needs one thing: a group chosen at random.

## Does it hold on a real campaign?

Yes. The same models, with nothing tuned, were run on [Kevin Hillstrom's public email test](https://blog.minethatdata.com/2008/03/minethatdata-e-mail-analytics-and-data.html): 42,693 real customers, half of them randomly sent an email.

Extra site visits per 1,000 emails, with 95% intervals:

| Share of customers emailed | Rank by who the email persuades | Rank by likely to visit | Difference |
|---|---:|---:|---:|
| 10% | 75 (52 to 98) | 50 (26 to 76) | 25 (-6 to 54) |
| 20% | 77 (63 to 92) | 49 (33 to 66) | 28 (8 to 46) |
| 30% | 75 (64 to 87) | 58 (45 to 71) | 17 (3 to 31) |
| 50% | 75 (65 to 84) | 54 (43 to 63) | 21 (14 to 29) |

Emailing at random brings 45. Across all budgets, the gain over random sending (Qini area) is **7.6 (5.7 to 9.4)** against **2.4 (0.7 to 4.2)**. The 10% budget was the comparison fixed in advance, and there the interval still includes zero; from 20% upwards the difference is clear. Spend per email was too variable to separate the two rankings. [Full results](reports/real_campaign.md).

## How it works

```mermaid
flowchart LR
    A["Simulate a shop<br/>half get a coupon at random"] --> B["20 data tests<br/>stop bad rows"]
    B --> C["Score each customer<br/>with coupon minus without"]
    C --> D["Spend the budget<br/>highest scores first"]
    D --> E["Compare fairly<br/>same 4,000 customers"]
```

1. **Simulate a shop.** 20,000 customers with realistic behaviour; half receive a coupon at random.
2. **Score each customer.** Two models predict the chance of buying with and without a coupon. The gap is the score.
3. **Spend the budget.** Coupons go to the highest scores, at 5%, 10% and 20% budgets.
4. **Compare fairly.** All three approaches are measured on the same held-out customers, using the random split.

The models never see which customers are persuadable. In a second simulated shop with different rules, the same ranking wins again at the 10% budget. Details are in [docs/method.md](docs/method.md), and the full output is in [the analysis report](reports/targeting_analysis_2026-12-05.md).

## Run it

**Reproduce the results** (Python 3.9, 3.10 or 3.11, no Docker; takes under a minute):

```bash
git clone https://github.com/rav-hada/german-uplift-project.git
cd german-uplift-project
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt

python scripts/targeting_analysis.py   # the results table, report and figures
python scripts/real_campaign_check.py  # the real email campaign
python -m pytest                       # 46 tests
python scripts/verify_report.py        # checks every published number against a fresh run
```

**Run the pipeline** (Docker):

```bash
docker compose up -d --build
```

Open `http://localhost:8080` (local login `admin` / `admin`) and switch both DAGs on. Trigger `1_ingest_german_data`, which loads PostgreSQL and runs the 20 dbt tests, then `2_uplift_analysis`, which prints the comparison in its log. `scripts/verify_pipeline.sh --corrupt` feeds in a bad row and confirms the tests catch it.

## Stack

Python, pandas, scikit-learn · PostgreSQL · dbt Core · Apache Airflow · Docker Compose · pytest

## Project map

```text
scripts/uplift/     the core: simulated shop, models, scoring, figures
scripts/            command-line entry points and the published-number check
dags/               Airflow: load and test, then analyse
dbt_project/        staging model and 20 data tests
data/               the simulated customers, and the public Hillstrom email test
reports/            generated reports, figures and raw results
docs/method.md      the simulated shop, statistics, second world, scope
tests/              46 tests
```

## Licence

[MIT](LICENSE). Built by [Gaurav Hada](https://github.com/rav-hada).
