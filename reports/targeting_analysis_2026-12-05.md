# Targeting analysis - generated 2026-12-05 by scripts/targeting_analysis.py

**Question:** a retailer can send coupons to 10% of its customer book. A
coupon to a customer who would have bought anyway gives margin away; a
coupon to a customer who will never buy is wasted. **Who should get the
next coupon - and does ranking customers by 'likely to buy' (the common
industry practice) actually pick the right people?**

**Data: SYNTHETIC, by design** - 20,000 simulated German retail customers with a
randomized 50/50 coupon assignment. The world has designed true segments
(documented below); the models never see them. Treated buyers pay 20%
less (the coupon), and that discount is inside `spend_eur`, so every EUR
figure below already carries the cost of the coupon.

## Candidate questions considered (and why this one)

1. **Who should get the next coupon? (chosen)** - the decision the pipeline's
   scores exist for; it has the comparator companies actually run (propensity
   ranking), the randomized assignment supports an honest holdout estimate,
   and the cost of being wrong is concrete margin.
2. *Did the campaign break even?* - one aggregate number; a t-test on the whole
   campaign, not a targeting decision. Rejected: it exercises no model and
   answers no future budget question.
3. *What coupon depth is optimal?* - rejected: the world has a single fixed
   20% discount and no price sensitivity; answering it needs a new data-
   generating process whose answer would be assumed, not discovered.
4. *Which lapsed customers can be won back?* - rejected: recency marks only the
   lost-cause rule here; the targeting question already covers where coupons
   are wasted on exactly those customers.

## Discipline

- Split before any fitting: 16,000 train / 4,000 holdout (80/20, stratified by
  treatment, seed 42). Every reported number is holdout-only.
- Effects are estimated from the 50/50 randomization inside the holdout
  (conversion(treated) - conversion(control) per selected group) - no
  model assumption needed for that difference.
- Ground-truth segment labels are evaluation-only, never model features.
- Model class and hyperparameters unchanged from round 1 (RandomForest, 100
  trees, depth 5); nothing was tuned on the holdout.
- Fixed seeds, pinned `requirements.txt`; reruns are byte-identical
  (`scripts/verify_report.py` proves it and the test suite checks it).

## The answer (holdout: 4,000 customers; budgets are shares of the book)

*Blanket row:* coupons to random customers realize, in expectation, the
holdout-wide randomized difference; a single realized draw of that size
scatters around it by roughly the stated SE (the Qini diagonal shows the
wander).

### Budget: 5% of the book (200 coupons)

| Strategy | Coupons | Incr. conversions per 1,000 coupons | Net revenue per 1,000 coupons | Coupons to true persuadables |
|---|---:|---:|---:|---:|
| Blanket (random) - the floor, not a company method | 200 | 49 ± 16 | EUR -4,889 ± 1,460 | 4% |
| Propensity ranking - the common industry practice | 200 | 126 ± 55 | EUR -4,421 ± 5,766 | 0% |
| Uplift ranking - this repo's method | 200 | 373 ± 65 | EUR +23,241 ± 6,035 | 70% |

### Budget: 10% of the book (400 coupons)

| Strategy | Coupons | Incr. conversions per 1,000 coupons | Net revenue per 1,000 coupons | Coupons to true persuadables |
|---|---:|---:|---:|---:|
| Blanket (random) - the floor, not a company method | 400 | 49 ± 16 | EUR -4,889 ± 1,460 | 4% |
| Propensity ranking - the common industry practice | 400 | 60 ± 38 | EUR -11,188 ± 3,895 | 0% |
| Uplift ranking - this repo's method | 400 | 224 ± 49 | EUR +9,504 ± 4,562 | 35% |

### Budget: 20% of the book (800 coupons)

| Strategy | Coupons | Incr. conversions per 1,000 coupons | Net revenue per 1,000 coupons | Coupons to true persuadables |
|---|---:|---:|---:|---:|
| Blanket (random) - the floor, not a company method | 800 | 49 ± 16 | EUR -4,889 ± 1,460 | 4% |
| Propensity ranking - the common industry practice | 800 | 43 ± 26 | EUR -12,408 ± 2,620 | 0% |
| Uplift ranking - this repo's method | 800 | 143 ± 35 | EUR +4,248 ± 3,156 | 18% |

Reading the 10% budget: uplift ranking turns 400 coupons into 224 ± 49
incremental conversions per 1,000 sent; the propensity ranking, the common practice, gets 60 ± 38 - and its selections buy LESS net revenue
than the same customers would have paid without the coupon (EUR -11,188 per 1,000).

Sized honestly: the uplift-vs-propensity gap at this budget is 164 ± 61
per 1,000 coupons (2.7 SE) - real, but one draw of one holdout. The
tighter evidence is where the coupons land (35% of uplift's coupons go
to true persuadables vs 0% for propensity) and the calibration table
(persuadables measured at 51.3 ± 7.2 pp vs sure things at 2.7 ± 1.7 pp).
The three budget rows share one holdout; they are not three independent
confirmations.

![Qini curves](figures/qini_curves.svg)

![Coupon allocation](figures/coupon_allocation.svg)

## Calibration: the model rediscovers the world's true segments

Round 1 hand-coded the 'Young Bavarian' hunch. Round 2's model was given
no segment rule at all - the table below is its predicted uplift against
the holdout's measured treated-control difference, grouped by what was
actually true:

| True segment | n | Predicted uplift (pp) | Measured uplift (pp) |
|---|---:|---:|---:|
| persuadable | 140 | 44.4 | 51.3 ± 7.2 |
| sure_thing | 1888 | 1.4 | 2.7 ± 1.7 |
| lost_cause | 316 | 0.9 | -0.8 ± 1.1 |
| other | 1656 | 1.5 | 1.0 ± 1.1 |

![Segment calibration](figures/segment_calibration.svg)

## The alternate world: it is not re-encoding the known answer

The same pipeline, same seeds, same hyperparameters - but the world's
persuadables are now defined by purchase history (recency <= 60 days and
history value >= EUR 800) instead of region and age, so anything that
merely re-learns the round-1 Bavaria rule fails. Results at the 10% budget
on that world's holdout:

| Strategy | Coupons | Incr. conversions per 1,000 coupons | Net revenue per 1,000 coupons | Coupons to true persuadables |
|---|---:|---:|---:|---:|
| Blanket (random) - the floor, not a company method | 400 | 30 ± 16 | EUR -6,277 ± 1,473 | 5% |
| Propensity ranking - the common industry practice | 400 | 67 ± 33 | EUR -8,608 ± 3,386 | 0% |
| Uplift ranking - this repo's method | 400 | 249 ± 48 | EUR +9,130 ± 4,568 | 52% |

Uplift ranking finds the new persuadables too (52% of its coupons go to
true persuadables vs 0% for propensity ranking), and the measured
persuadable uplift on that world is 30.7 ± 6.3 pp: the method, not
the hunch, is what works.

And the ranking runs out: at the 20% budget on the alt world the
selection extends past the true persuadables and nets EUR -4,832 ± 3,168 per
1,000 coupons - the supply of persuadables, not the ranking, is the
binding constraint.

## Cost of being wrong

Per 1,000 coupons at the 10% budget: choosing the propensity ranking over
uplift ranking costs 164 incremental conversions and EUR 20,692 of net revenue
(the rates are intensive, so they scale: on the full 20,000-customer book with
2,000 coupons, multiply by 2). The mechanism is visible in the allocation
figure: propensity sends 100% of its coupons to sure things - customers
who buy at 85% with or without a coupon - so the 20% discount is a pure
giveaway, while it misses the customers who only convert when treated.

## Recommendation a hiring manager can judge

1. Judge a targeting model by incremental conversions and net revenue per
   coupon, measured against what the company actually runs - never by
   conversion probability, which rewards targeting the sure things.
2. In this world the decision is unambiguous: rank by uplift, send to the
   top of that ranking. The propensity ranking - the common practice -
   destroys value per coupon sent.
3. The pattern behind both: the money is in the customers the coupon
   changes, and only the causal framing can find them. That claim is sized
   to this simulated world - on real campaign data the same evaluation
   (randomized holdout, incremental-per-coupon) is the check to run first.

## Rerun

```bash
python scripts/targeting_analysis.py        # regenerates this report byte-identically
python -m pytest                           # the test suite
python scripts/verify_report.py             # fails if any committed number drifts
```

