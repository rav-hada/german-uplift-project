"""One place for seeds, features, model and budget knobs."""

SEED = 42

# Round-1 feature set, unchanged.
FEATURES = ["recency_days", "history_orders", "history_value_eur", "is_bavaria", "age"]
TARGET = "has_converted"
TREATMENT = "treatment_group"

# Round-1 model class and hyperparameters, unchanged.
MODEL_PARAMS = {"n_estimators": 100, "max_depth": 5, "random_state": SEED}

# Holdout discipline: models see train only; every reported number is test.
TEST_SIZE = 0.2

# Coupon budgets, as shares of the customer book (applied to the holdout).
BUDGET_SHARES = [0.05, 0.10, 0.20]
PRIMARY_BUDGET = 0.10

# Ground-truth groups of the synthetic world, evaluation only (never features).
GROUND_TRUTH_ORDER = ["persuadable", "sure_thing", "lost_cause", "other"]

WORLDS = ("main", "alt")
