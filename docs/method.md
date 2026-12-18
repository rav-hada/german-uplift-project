# Method

How the numbers in the README are produced. `scripts/verify_report.py` reruns the analysis and fails if any figure on this page or in the README differs from the fresh result.

## The simulated shop

`scripts/uplift/generator.py` builds 20,000 customers from a fixed seed. Four groups react differently to a coupon:

| Group | Rule | Buys without a coupon | Effect of a coupon |
|---|---|---:|---:|
| sure_thing | >10 past orders | 85% | +2 pp |
| persuadable | Bavaria, age < 30, ≤10 orders | 15% | **+50 pp** |
| lost_cause | >300 days since last purchase | 1% | 0 pp |
| other | everyone else | 5% | 0 pp |

Coupons go to 50% of customers at random; treated buyers pay 20% less, so every net-revenue figure already carries the coupon's cost. The groups are used to check the result and are never shown to the models.

## The models

- **Uplift ranking** is a T-learner: one random forest trained on customers with a coupon, one on customers without. The difference between their predictions is the score.
- **Propensity ranking** is one random forest that predicts who will buy, the ranking many teams use today.
- **Blanket** sends coupons at random and is the floor.

The data is split 80/20, stratified by treatment, seed 42. Every reported number comes from the 4,000-customer holdout.

## Measuring extra sales

Because coupons were assigned at random, the effect in any group is the conversion rate with a coupon minus the rate without. That holds whether or not the model is right.

At the 10% budget, uplift ranking beats random sending by 176 extra sales per 1,000 coupons (3.4 standard errors) and propensity ranking by 164 ± 61 (2.7 standard errors). The net-revenue gap to propensity ranking is EUR 20,692 per 1,000 coupons (3.4 standard errors).

Propensity ranking sends 100% of its coupons to sure things, who buy at 85% with or without one, so the 20% discount is given away. Its net revenue is negative at all three budgets: -4,421 ± 5,766 at 5%, -11,188 ± 3,895 at 10% and -12,408 ± 2,620 at 20%.

![Extra sales as more coupons are sent](../reports/figures/qini_curves.svg)

## How the budget changes the answer

Extra sales per 1,000 coupons fall from 373 (200 coupons, 5% budget) to 224 (400 coupons, 10%) to 143 (800 coupons, 20%). Persuadable customers are a small group and the ranking reaches them first. The three budgets share one test group.

## Does the model find the right people?

Predicted effect against the effect measured on held-out customers, in percentage points:

| Group | Customers | Predicted | Measured |
|---|---:|---:|---:|
| persuadable | 140 | 44.4 | 51.3 ± 7.2 |
| sure_thing | 1,888 | 1.4 | 2.7 ± 1.7 |
| lost_cause | 316 | 0.9 | -0.8 ± 1.1 |
| other | 1,656 | 1.5 | 1.0 ± 1.1 |

![Predicted and measured effect by group](../reports/figures/segment_calibration.svg)

## A second shop with different rules

The same code and settings run on a second simulated shop, where the persuadable customers are defined by purchase history (recency ≤ 60 days, value ≥ EUR 800) instead of region and age. At the 10% budget:

| Ranking | Extra sales per 1,000 | Net revenue per 1,000 | Coupons to persuadables |
|---|---:|---:|---:|
| Blanket | 30 ± 16 | EUR -6,277 | 5% |
| Propensity | 67 ± 33 | EUR -8,608 | 0% |
| **Uplift** | 249 ± 48 | EUR +9,130 | 52% |

At a 20% budget the uplift ranking in this second shop runs past its persuadable customers and net revenue turns negative (EUR -4,832 ± 3,168), which is why the budget matters as much as the ranking.

## The real campaign

`scripts/real_campaign_check.py` uses Kevin Hillstrom's public MineThatData email test from 2008. The women's email is compared with no email, and the outcome is a site visit within two weeks. These choices, the models and the 10% primary budget were fixed before any result was seen.

Every customer is scored by models trained on the other four fifths of the data. The 95% intervals come from 2,000 resamples of customers with the scores held fixed, so they do not include the variation from retraining the models.

## Data tests

dbt runs 20 named tests (15 schema tests + 5 range tests) before the model sees any data. The same range checks exist in `scripts/uplift/validation.py` for runs without a database.

## Scope

The coupon customers are simulated, so the euro amounts describe this shop. The real campaign measures visits from an email, not profit from a coupon. What carries over to a real campaign is the method: assign some coupons at random, rank by the change they cause, and compare net revenue per coupon with the current ranking.
