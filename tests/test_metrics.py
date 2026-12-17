"""Run: uv run pytest"""
import numpy as np

from grader_audit import metrics


def test_kappa_perfect_and_chance():
    a = np.array([1, 0, 1, 0, 1, 0])
    assert metrics.cohen_kappa(a, a) == 1.0
    assert abs(metrics.cohen_kappa(a, 1 - a) + 1.0) < 1e-9


def test_confusion():
    c = metrics.confusion([1, 1, 0, 0], [1, 0, 1, 0])
    assert c == dict(tp=1, tn=1, fp=1, fn=1)


def test_krippendorff_perfect_and_disagree():
    same = np.array([[1, 0, 1, 0], [1, 0, 1, 0]], dtype=float)
    assert abs(metrics.krippendorff_alpha_nominal(same) - 1.0) < 1e-9
    opp = np.array([[1, 0, 1, 0], [0, 1, 0, 1]], dtype=float)
    assert metrics.krippendorff_alpha_nominal(opp) < 0


def test_calibration_and_bh():
    y = np.array([0, 0, 1, 1])
    s = np.array([0.1, 0.3, 0.7, 0.9])
    assert abs(metrics.roc_auc(y, s) - 1.0) < 1e-9
    assert abs(metrics.spearman_rho(y, s) - 0.89442719) < 1e-5
    brier, ece = metrics.brier_and_ece(y, s, n_bins=2)
    assert 0.0 < brier < 0.1
    assert 0.0 <= ece <= 0.25

    q = metrics.benjamini_hochberg([0.005, 0.04, 0.20, np.nan])
    assert np.allclose(q[:3], [0.015, 0.06, 0.20])
    assert np.isnan(q[3])


def test_dawid_skene_recovers_asymmetric_raters():
    rng = np.random.default_rng(7)
    n_items = 600
    z = (rng.random(n_items) < 0.45).astype(float)
    # 5 raters: two lenient/noisy, three accurate
    true_sens = np.array([0.92, 0.90, 0.85, 0.88, 0.95])
    true_spec = np.array([0.55, 0.90, 0.88, 0.92, 0.94])
    mat = np.zeros((n_items, 5))
    for j in range(5):
        p1 = np.where(z == 1, true_sens[j], 1.0 - true_spec[j])
        mat[:, j] = (rng.random(n_items) < p1).astype(float)
    res = metrics.dawid_skene_em(mat)
    assert abs(res["prevalence"] - 0.45) < 0.05
    assert np.max(np.abs(res["sensitivity"] - true_sens)) < 0.06
    assert np.max(np.abs(res["specificity"] - true_spec)) < 0.06
    assert res["specificity"][0] < 0.65
