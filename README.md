# 🇩🇪 German E-Commerce Uplift Modeling Pipeline

![Python](https://img.shields.io/badge/Python-3.9-blue)
![Airflow](https://img.shields.io/badge/Airflow-2.7-red)
![dbt](https://img.shields.io/badge/dbt-Core-orange)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED)

## 🎯 Executive Summary
Traditional marketing campaigns often waste budget by offering discounts to customers who were going to buy anyway ("Sure Things").

This project implements an **End-to-End Causal Inference Pipeline** to identify "Persuadables"—customers who *only* convert if they receive a treatment. By targeting specifically the **"Young Bavarian"** segment, this model demonstrated an **11x increase in campaign efficiency** compared to random targeting.

## 📊 Key Results

| Segment | Uplift Score (Probability Increase) | Recommendation |
| :--- | :--- | :--- |
| **Random Baseline** | `+1.7%` | ❌ Do Not Target (Waste of Spend) |
| **Young Bavarians** | `+19.6%` | ✅ **Target Aggressively** |

> **Business Impact:** shifting budget from the general population to the target segment increases conversion probability by **~18 percentage points** per interaction.

---

## 🏗 Architecture & Tech Stack
This project runs entirely locally using **Docker**, simulating a production-grade Modern Data Stack (MDS) without cloud costs.

`CSV (Raw)` -> `Airflow Ingestion` -> `Postgres` -> `dbt Transformation` -> `Python Causal Model`

* **Orchestration:** Apache Airflow (DAGs for Ingestion & Analysis)
* **Warehousing:** PostgreSQL (Local Container)
* **Transformation:** dbt Core (Data cleaning, feature engineering, lineage)
* **Machine Learning:** scikit-learn (T-Learner / Causal Random Forest)
* **Infrastructure:** Docker & Docker Compose (Custom image with baked-in dependencies)

```mermaid
flowchart LR
    A["Raw CSV"] -->|Ingest| B("Postgres Raw")
    B -->|dbt Clean| C("Staging View")
    C -->|dbt Feature Eng| D("Analysis Table")
    D -->|Python T-Learner| E["Uplift Scores"]

    subgraph Docker_Environment ["Docker Container: Airflow"]
        B
        C
        D
    end
```

---

## 🚀 How to Run (3 Steps)

### 1. Prerequisite
Ensure you have **Docker Desktop** installed and running.

### 2. Build the Environment
We use a custom Docker image to pre-install `dbt`, `pandas`, and `scikit-learn`.

```bash
# Clone the repo
git clone https://github.com/rav-hada/german-uplift-project.git
cd german-uplift-project

# Build and Start the Containers (Run once)
docker-compose up -d --build
```

### 3. Run the Pipeline
Access the Airflow UI at `http://localhost:8080` (User/Pass: `admin`/`admin`).

1.  **Generate Data:** Run the script locally to create the synthetic dataset.
    ```bash
    # Run inside the container
    docker exec -it german_project_airflow python scripts/generate_german_data.py
    ```
2.  **Trigger `1_ingest_german_data`:**
    * Loads CSV to Postgres.
    * **Automatically** triggers dbt to clean data and rebuild views (`stg_german_retail`).
    * dbt also runs its **data tests** (`dbt test`): unique and non-null customer IDs, 0/1-only flags, non-null metrics — a failing test stops the pipeline before bad data reaches the model. **Correction in this commit:** dbt 1.7 silently ignored the `data_tests:` key this file previously used, so these tests were not actually running before this fix — the key is renamed to `tests:` and the tests run from this commit on.
3.  **Trigger `2_uplift_analysis`:**
    * Runs the T-Learner model.
    * Outputs the Uplift Scores in the logs.

---

## 📂 Project Structure
```bash
├── dags/
│   ├── ingest_german_data.py    # ELT: Ingests data -> Triggers dbt
│   └── analysis_dag.py          # ML: Runs Causal Inference Model
├── dbt_project/                 # SQL Transformations & Tests
│   ├── models/                  # Staging views & feature engineering
│   └── dbt_project.yml
├── scripts/
│   ├── generate_german_data.py  # Synthetic Data Generator (Faker)
│   ├── ingest_data.py           # Database Loader
│   └── uplift_analysis.py       # T-Learner Implementation (scikit-learn)
├── Dockerfile                   # Custom image definition
├── docker-compose.yml           # Infrastructure as Code
└── requirements.txt             # Python dependencies
```

## 🧠 Methodology: The T-Learner
To solve the "Fundamental Problem of Causal Inference" (we can't see parallel universes), I used a **Two-Model (T-Learner)** approach:

1.  **Split Data:** Stratified Train/Test split to prevent leakage.
2.  **Control Model:** Trained only on users who *did not* get a coupon.
3.  **Treatment Model:** Trained only on users who *did* get a coupon.
4.  **Counterfactual Inference:** Both models predict probabilities for the *same* test user.
    * `Uplift = P(Buy | Treatment) - P(Buy | Control)`

---