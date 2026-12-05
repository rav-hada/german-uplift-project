# 🇩🇪 German E-Commerce Uplift: Who Should Get the Next Coupon?

![Python](https://img.shields.io/badge/Python-3.8--3.11-blue)
![Airflow](https://img.shields.io/badge/Airflow-2.7-red)
![dbt](https://img.shields.io/badge/dbt-Core-orange)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED)
![Tests](https://img.shields.io/badge/tests-pytest-brightgreen)

## ❓ The question this repo answers

A retailer can afford to send coupons to 10% of its customer book. A coupon
to a customer who would have bought anyway gives margin away; a coupon to a
customer who will never buy is wasted. Most CRM stacks answer this with a
**propensity model** — rank customers by *likelihood to buy* and target the
top of that list.

> **Who should get the next coupon — and does ranking customers by "likely
> to buy", the common industry practice, actually pick the people the coupon
> works on?**

**This repo's data is SYNTHETIC, by design**: 20,000 simulated German retail
customers with a randomized 50/50 coupon assignment and designed true
segments (documented below). The models never see the true segments. What is
transferable is the method — the causal framing, the randomized-holdout
evaluation, the incremental-per-coupon metric — not the EUR figures, which
describe this simulated world only.

## 📊 The answer (from the simulated world; every number regenerates from committed scripts)

Coupon budget = 10% of the book = 400 coupons on the 4,000-customer holdout.
All effects are measured from the random assignment inside the holdout
(conversion(treated) − conversion(control)), with standard errors:

| Strategy | Coupons | Incr. conversions per 1,000 coupons | Net revenue per 1,000 coupons | Coupons to true persuadables |
|---|---:|---:|---:|---:|
| Blanket (random) — the floor, not a company method | 400 | 49 ± 16 | EUR -4,889 ± 1,460 | 4% |
| Propensity ranking — the common industry practice | 400 | 60 ± 38 | EUR -11,188 ± 3,895 | 0% |
| **Uplift ranking — this repo** | **400** | **224 ± 49** | **EUR +9,504 ± 4,562** | **35%** |

**The claims, sized to what the data shows:**

- **The common practice is statistically indistinguishable from spraying
  coupons at random** (60 ± 38 vs the floor's 49 ± 16) — and it *destroys*
  money per coupon: 100% of its coupons go to sure things, customers who buy
  at 85% with or without a coupon, so the 20% discount is a pure giveaway
  (net EUR -11,188 per 1,000, negative at all three budgets — decisively so
  at 10% and 20%; the 5% draw is -4,421 ± 5,766, within noise).
- **Uplift ranking beats the floor by 176 per 1,000 (3.4 SE) and the
  propensity ranking by 164 ± 61 per 1,000 (2.7 SE)** — one draw of one
  holdout, stated as such. The tighter evidence is where the coupons land
  (35% on true persuadables vs 0%) and the calibration table below.
- **The persuadable pool is finite, and the ranking finds it first:**
  incremental conversions per 1,000 coupons fall from 373 (200 coupons,
  5% budget) to 224 (400 coupons, 10%) to 143 (800 coupons, 20%) as the
  budget pushes past the customers the coupon actually changes.

**Calibration — the model rediscovers the world's true segments without
being told them** (predicted uplift vs the holdout's measured treated-control
difference; round 1 hand-coded the "Young Bavarian" hunch, round 2's model is
given no rule at all):

| True segment | n | Predicted uplift (pp) | Measured uplift (pp) |
|---|---:|---:|---:|
| persuadable | 140 | 44.4 | 51.3 ± 7.2 |
| sure_thing | 1,888 | 1.4 | 2.7 ± 1.7 |
| lost_cause | 316 | 0.9 | -0.8 ± 1.1 |
| other | 1,656 | 1.5 | 1.0 ± 1.1 |

![Qini curves](reports/figures/qini_curves.svg)

![Coupon allocation](reports/figures/coupon_allocation.svg)

![Segment calibration](reports/figures/segment_calibration.svg)

**It is not re-encoding the known answer.** The same pipeline, seeds and
hyperparameters run on an *alternate world* whose persuadables are defined by
purchase history (recency ≤ 60 days, value ≥ EUR 800) instead of region and
age — so anything that merely re-learns the round-1 Bavaria rule fails there.
At the same 10% budget on that world: uplift 249 ± 48 with 52% of coupons on
true persuadables (measured persuadable uplift 30.7 ± 6.3 pp), propensity
67 ± 33 with 0%, blanket 30 ± 16 (net revenue per 1,000 coupons: blanket
EUR -6,277, propensity EUR -8,608, uplift EUR +9,130). The method, not the
hunch, is what works.

## 💶 Cost of being wrong

Choosing the propensity ranking over uplift ranking costs 164 incremental
conversions and EUR 20,692 per 1,000 coupons at the 10% budget (the rates
are intensive: on the full 20,000-customer book with 2,000 coupons, multiply
by 2). The failure mode has a name: *treat the people who would buy anyway*.
The honest caveats are stated above and in the report — the money gap at one
budget is 3.4 SE vs propensity (uplift's own net vs zero 2.1), and the alt
world at the 20% budget shows the reverse failure: once a ranking runs past
its true persuadables, coupons revert to giveaway (net EUR -4,832 ± 3,168
per 1,000 there).

## 🧭 Recommendation a hiring manager can judge

1. Judge a targeting model by **incremental conversions and net revenue per
   coupon**, measured against what the company actually runs — never by
   conversion probability, which rewards targeting the sure things.
2. In this world the decision is unambiguous: **rank by uplift, send to the
   top of that ranking.** The propensity ranking — the common practice —
   destroys value per coupon sent.
3. On real campaign data, the same evaluation (randomized holdout,
   incremental-per-coupon vs the incumbent ranking) is the check to run
   first. Full checkable analysis:
   [`reports/targeting_analysis_2026-12-05.md`](reports/targeting_analysis_2026-12-05.md).

## 🌍 The world behind the answer (SYNTHETIC — the generator's designed rules)

`scripts/uplift/generator.py` builds the world deterministically (seed 42):

| True segment | Rule | Base conversion | Coupon effect |
|---|---|---:|---:|
| sure_thing | >10 past orders | 85% | +2 pp |
| persuadable | Bavaria, age < 30, ≤10 orders | 15% | **+50 pp** |
| lost_cause | >300 days since last purchase | 1% | 0 pp |
| other | everyone else | 5% | 0 pp |

Coupons go to 50% of customers at random; treated buyers pay 20% less, and
that discount is inside `spend_eur`, so every net-revenue figure already
carries the coupon's cost.

## 🏗️ The system behind the answer (end-to-end ELT + a checkable decision layer)

```mermaid
flowchart LR
    A["generate_german_data.py<br/>synthetic world, seed 42"] --> B("CSV")
    B -->|"Airflow: 1_ingest_german_data"| C[("Postgres raw")]
    C -->|"dbt stg + data tests"| D{"Quality gate"}
    D -->|fail| E[Stop the pipeline]
    D -->|pass| F["uplift_analysis.py<br/>T-learner + decision metrics"]
    F --> G["targeting_analysis.py<br/>standalone report + figures + JSON"]
    G --> H["verify_report.py<br/>fails on any drift"]
```

- **Orchestration:** Apache Airflow (ingestion + analysis DAGs, in Docker)
- **Warehousing:** PostgreSQL (local container)
- **Transformation & tests:** dbt Core (staging view + data-quality gate)
- **ML:** scikit-learn (T-learner; propensity comparator; round-1 model class and hyperparameters unchanged)
- **Testing:** pytest (42 tests: generator invariants, leakage guard, hand-computed evaluation math, gate semantics, figure legibility + bounds, README claim-mutation guard, no-drift)
- **Decision layer:** standalone, no database needed

## 🚀 How to run

### Pipeline (Docker)

```bash
git clone https://github.com/rav-hada/german-uplift-project.git
cd german-uplift-project
docker-compose up -d --build
```

1. Generate the data (inside the container):
   `docker exec -it german_project_airflow python /opt/airflow/scripts/generate_german_data.py`
2. Trigger `1_ingest_german_data` (loads Postgres, dbt transforms, **dbt runs
   its 20 named tests** — a failure stops the pipeline).
3. Trigger `2_uplift_analysis` (T-learner; prints calibration + the strategy comparison).
4. In-container end-to-end check, incl. a corrupt-data run the gate must
   reject by the named tests: `scripts/verify_pipeline.sh` and
   `scripts/verify_pipeline.sh --corrupt`.

### Decision analysis (standalone, no Docker)

```bash
python -m pip install -r requirements.txt -r requirements-dev.txt
python scripts/targeting_analysis.py     # -> reports/ + figures, byte-identical on rerun
python -m pytest                        # the test suite
python scripts/verify_report.py         # fails if any committed number drifts
python scripts/uplift_analysis.py --csv data/german_retail_data.csv   # the pipeline entrypoint, same core
```

Runtime pins live in `requirements.txt` (the container runs them on Python
3.8; the round-2 verification ran the same pins on 3.11). Reruns are
byte-identical: fixed seeds, committed CSV regenerates from the committed
generator, and the test suite proves both.

## 📂 Project structure

```text
├── dags/                        # Airflow: ingest (+dbt gate) and analysis DAGs
├── dbt_project/                # dbt models + data tests (the pipeline gate)
├── scripts/
│   ├── uplift/                  # the refactor: generator, validation, model, evaluate, figures
│   ├── generate_german_data.py  # deterministic synthetic world (no third-party data libs)
│   ├── uplift_analysis.py        # pipeline entrypoint (DB or --csv)
│   ├── targeting_analysis.py     # standalone decision analysis -> report + JSON + figures
│   ├── verify_report.py          # no-drift gate for report/JSON/README numbers
│   └── verify_pipeline.sh        # in-container end-to-end + corrupt-data check
├── tests/                       # pytest suite (42 tests)
├── data/german_retail_data.csv  # committed SYNTHETIC dataset (regenerates byte-identically)
└── reports/                     # generated analysis + figures (committed)
```

## ⚖️ Engineering decisions and limits

**Strengths**
- **Data-quality gate**: 20 named tests (15 schema tests + 5 range tests) stop
  the pipeline before the model trains on bad data — proven under dbt 1.7.0
  on a clean install: clean data passes 20/20, and a corrupt row (duplicate
  id, invalid flag, out-of-range age) is rejected by the named tests. The
  same semantics and the same five range checks exist in Python
  (`uplift/validation.py`), so the standalone path and tests enforce them
  without a database.
- **Leakage discipline**: split before fitting (80/20, stratified by
  treatment, seed 42); models never see holdout rows; every reported number
  is holdout-only; effects come from the randomization, not from model
  assumptions.
- **Comparator honesty**: the propensity ranking is what companies actually
  run, not a strawman; the blanket row is the floor; claims carry SEs and
  are sized to one holdout draw.
- **Truth discipline**: SYNTHETIC data labelled everywhere; the alternate
  world guards against hard-coding the answer; every figure and number
  regenerates from committed scripts (byte-identical), enforced by
  `verify_report.py` and the test suite.
- **Round 2 is a testability refactor**: the monolithic round-1 script
  became a package (`scripts/uplift/`) with pure, tested functions; the
  pipeline entrypoints are thin; model class and hyperparameters are
  unchanged from round 1.

**Known limits (the honest list)**
- The world is simulated. No real customer, campaign or market is described;
  the EUR figures are properties of the designed world. What transfers is
  the evaluation method, which needs only a randomized (or credibly
  quasi-random) treatment assignment.
- One holdout, one draw: the three budget rows are not independent
  confirmations; the conversion gap at the 10% budget is 164 ± 61 (2.7 SE)
  and the net-revenue gap vs propensity is 3.4 SE (uplift's own net vs zero:
  2.1 SE). The decisive evidence is allocation (35% vs 0% on true
  persuadables) and calibration (51.3 ± 7.2 pp vs 2.7 ± 1.7 pp).
- Propensity's per-budget point estimates are noisy (126 ± 55 at the 5%
  budget); its *negative* net revenue is the robust sign — negative at all
  three, clearly so at 10% and 20%.
- The ground-truth segment labels exist only because the world is synthetic.
  On real data the randomized-difference estimate stands on its own, but no
  allocation-by-true-segment check is possible without a holdout experiment.
- **Gate history, honestly:** round 1 shipped the dbt gate with the
  `data_tests` key, which dbt 1.7 silently ignores, so the public repo was
  running ZERO gate tests while its README described a working gate; the
  first draft of round 2 also wrongly claimed it "ran green". Public hotfix `177aa46` renamed the key
  to `tests:` and pinned protobuf below 5 (without the pin, fresh installs
  crash dbt 1.7). Round 2 adds the five range tests.
  `scripts/verify_pipeline.sh`, plain and `--corrupt`, has run against a
  local PostgreSQL 16.2 with dbt-postgres 1.7.0, with `docker exec` replaced
  by a local stand-in. Still NOT proven: the Airflow image build, a DAG run,
  Postgres 13 and any in-container execution (no container runtime exists on
  the build machine).
- Round 1 generated data with Faker, which was never in `requirements.txt`
  (the generate step could not run in the container) and whose multi-line
  addresses inflated the CSV. Round 2's generator is dependency-free and
  deterministic; the dataset was regenerated from it (the round-1 CSV
  remains in git history).

---

Checkable report: [`reports/targeting_analysis_2026-12-05.md`](reports/targeting_analysis_2026-12-05.md) ·
all numbers: [`reports/targeting_results.json`](reports/targeting_results.json) ·
regenerate: `python scripts/targeting_analysis.py`
