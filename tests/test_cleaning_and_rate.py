"""Unit tests for data cleaning, deterministic perturbations, RATE, and statistical helpers."""
import sys
from pathlib import Path

import numpy as np

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from clean_dataset import classify_non_attempt, classify_question_type  # noqa: E402
from generate_perturbations import PERTURBATIONS, apply_perturbation  # noqa: E402
from grader_audit import metrics  # noqa: E402


def test_classify_non_attempt():
    for bad in ["", "   ", "idk", "I don't know.", "n/a", "???", "asdfgh", "x"]:
        flag, _ = classify_non_attempt(bad)
        assert flag is True, f"Expected non-attempt for {bad!r}"
    for good in ["yes", "no", "42", "bias", "Clustering groups similar points together."]:
        flag, _ = classify_non_attempt(good)
        assert flag is False, f"Expected valid attempt for {good!r}"


def test_classify_question_type():
    assert classify_question_type("Why does k-means fail on non-convex clusters?") == "explain"
    assert classify_question_type("Identify two limitations of this model.") == "identify"
    assert classify_question_type("Write a clear system prompt for grading.") == "produce"


def test_perturbations_deterministic_and_nonempty():
    items = [
        {"item_id": "T1", "learner_answer": "The model behavior is analyzed to optimize color categorization."},
        {"item_id": "T2", "learner_answer": "A short conceptual answer without typos."},
    ]
    for kind in PERTURBATIONS:
        out1, m1 = apply_perturbation(items, kind, seed=42)
        out2, _ = apply_perturbation(items, kind, seed=42)
        assert out1[0]["learner_answer"] == out2[0]["learner_answer"]
        assert all(x["learner_answer"].strip() for x in out1)
        if kind == "uk_us":
            assert "behaviour" in out1[0]["learner_answer"]
            assert "analysed" in out1[0]["learner_answer"]
            assert m1.loc[0, "changed"]


def test_rate_recovers_zero_ate_under_confounded_typos():
    """Reproduces Reber et al. (2025) Sec 5.1 structure: true ATE=0, typos hurt R and correlate with W."""
    rng = np.random.default_rng(123)
    n = 600
    w = rng.integers(0, 2, n)
    # Confounding: W=1 has typos (xi=1) 80% of the time; W=0 has typos 10% of the time
    xi_orig = np.where(w == 1, rng.random(n) < 0.8, rng.random(n) < 0.1).astype(float)
    base = rng.normal(0.6, 0.1, n)
    # R depends ONLY on base and typos (-0.4 * xi), NOT on W!
    y_orig = base - 0.4 * xi_orig
    # Imperfect rewriter ALWAYS fixes typos (xi -> 0) regardless of W
    y_rw1 = base.copy()
    y_rw2 = base.copy()

    est = metrics.rate_estimates(y_orig, y_rw1, y_rw2, w, n_boot=300, seed=0)
    # Naive and single-rewrite are strongly biased away from 0
    assert abs(est["naive"]["estimate"]) > 0.20
    assert abs(est["single_rewrite"]["estimate"]) > 0.10
    # RATE recovers ~0
    assert abs(est["rate_ate"]["estimate"]) < 0.03


def test_fleiss_wilson_and_mcnemar():
    m = np.array([[1, 1, 1], [0, 0, 0], [1, 1, 0], [0, 0, 1]], dtype=float)
    fk = metrics.fleiss_kappa(m)
    assert 0.2 < fk < 0.5
    lo, hi = metrics.wilson_ci(5, 50)
    assert 0.03 < lo < 0.10 < hi < 0.23
    y = np.array([1, 1, 1, 1, 0, 0, 0, 0])
    a = np.array([1, 1, 1, 1, 0, 0, 0, 0])
    b = np.array([0, 0, 0, 0, 1, 1, 1, 1])
    assert metrics.mcnemar_exact_p(y, a, b) < 0.02
