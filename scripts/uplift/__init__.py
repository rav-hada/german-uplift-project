"""Uplift pipeline core: generator, validation, model, evaluation, figures.

Only pandas / numpy / scikit-learn, so the same code runs in the Docker
pipeline (Python 3.8, pinned requirements.txt) and in local tests.
"""
