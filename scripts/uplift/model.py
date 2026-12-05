"""Models: the T-learner and the propensity comparator.

Both are the round-1 model class and hyperparameters (RandomForest, 100
trees, depth 5, seed 42) - only the code around them changed in round 2.
"""
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split

from . import config


class TLearner:
    """Two-model uplift: one classifier per treatment arm.

    uplift(x) = P(buy | coupon, x) - P(buy | no coupon, x)
    """

    def __init__(self, model_ctrl, model_treat):
        self.model_ctrl = model_ctrl
        self.model_treat = model_treat

    def score(self, X):
        p_ctrl = self.model_ctrl.predict_proba(X)[:, 1]
        p_treat = self.model_treat.predict_proba(X)[:, 1]
        return p_ctrl, p_treat, p_treat - p_ctrl


def holdout_split(df, seed=config.SEED, test_size=config.TEST_SIZE):
    """Stratified by treatment assignment; train and test never overlap."""
    train, test = train_test_split(
        df, test_size=test_size, random_state=seed, stratify=df[config.TREATMENT])
    return train, test


def fit_t_learner(train):
    """Fit the two arm models on the training split only."""
    ctrl_rows = train[train[config.TREATMENT] == 0]
    treat_rows = train[train[config.TREATMENT] == 1]
    model_ctrl = RandomForestClassifier(**config.MODEL_PARAMS)
    model_ctrl.fit(ctrl_rows[config.FEATURES], ctrl_rows[config.TARGET])
    model_treat = RandomForestClassifier(**config.MODEL_PARAMS)
    model_treat.fit(treat_rows[config.FEATURES], treat_rows[config.TARGET])
    return TLearner(model_ctrl, model_treat)


def fit_propensity(train):
    """The comparator companies actually run: a 'likely to buy' model.

    Trained on all training rows, ignoring the treatment flag entirely -
    it ranks customers by purchase probability and cannot see the coupon.
    """
    model = RandomForestClassifier(**config.MODEL_PARAMS)
    model.fit(train[config.FEATURES], train[config.TARGET])
    return model
