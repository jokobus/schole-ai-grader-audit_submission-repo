"""Agreement, significance, stability, and RATE causal metrics. Binary labels (0/1) as numpy arrays."""
import math
import numpy as np


def confusion(y_true, y_pred):
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    return dict(
        tp=int(((y_true == 1) & (y_pred == 1)).sum()),
        tn=int(((y_true == 0) & (y_pred == 0)).sum()),
        fp=int(((y_true == 0) & (y_pred == 1)).sum()),
        fn=int(((y_true == 1) & (y_pred == 0)).sum()),
    )


def precision_recall_f1(y_true, y_pred):
    c = confusion(y_true, y_pred)
    tp, tn, fp, fn = c["tp"], c["tn"], c["fp"], c["fn"]
    n = tp + tn + fp + fn
    acc = (tp + tn) / n if n else float("nan")
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
    return {"precision": prec, "recall": rec, "f1": f1, "accuracy": acc}


def cohen_kappa(a, b):
    a, b = np.asarray(a), np.asarray(b)
    if len(a) == 0:
        return float("nan")
    po = (a == b).mean()
    pe = sum(((a == k).mean() * (b == k).mean()) for k in (0, 1))
    return float("nan") if pe == 1 else float((po - pe) / (1 - pe))


def fleiss_kappa(matrix):
    """matrix: items x raters binary (0/1). Drops rows with any NaN."""
    m = np.asarray(matrix, dtype=float)
    if m.ndim != 2 or m.shape[0] == 0 or m.shape[1] < 2:
        return float("nan")
    m = m[~np.isnan(m).any(axis=1)]
    n_items, k_raters = m.shape
    if n_items == 0:
        return float("nan")
    n1 = (m == 1).sum(axis=1)
    n0 = (m == 0).sum(axis=1)
    p1 = n1.sum() / (n_items * k_raters)
    p0 = n0.sum() / (n_items * k_raters)
    pe = p1 ** 2 + p0 ** 2
    if pe >= 1.0 - 1e-12:
        return float("nan")
    pi = (n1 ** 2 + n0 ** 2 - k_raters) / (k_raters * (k_raters - 1))
    p_bar = pi.mean()
    return float((p_bar - pe) / (1.0 - pe))


def bootstrap_ci(fn, *arrays, n_boot=2000, seed=0, alpha=0.05):
    """Percentile bootstrap over items. NOTE: with n~50 these intervals are wide."""
    rng = np.random.default_rng(seed)
    arrays = [np.asarray(x) for x in arrays]
    n = len(arrays[0])
    if n == 0:
        return float("nan"), float("nan")
    vals = []
    for _ in range(n_boot):
        idx = rng.integers(0, n, n)
        v = fn(*[x[idx] for x in arrays])
        if v == v:
            vals.append(v)
    if not vals:
        return float("nan"), float("nan")
    lo, hi = np.percentile(vals, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return float(lo), float(hi)


def wilson_ci(k, n, z=1.95996):
    """Wilson score 95% CI for proportion k / n."""
    if n <= 0:
        return float("nan"), float("nan")
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n)) / denom
    return max(0.0, center - half), min(1.0, center + half)


def mcnemar_exact_p(y_true, pred_a, pred_b):
    """Exact two-sided binomial McNemar p-value comparing correctness of pred_a vs pred_b."""
    y_true = np.asarray(y_true)
    ca = np.asarray(pred_a) == y_true
    cb = np.asarray(pred_b) == y_true
    b = int((ca & ~cb).sum())  # A right, B wrong
    c = int((~ca & cb).sum())  # A wrong, B right
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = 2.0 * sum(math.comb(n, i) * (0.5 ** n) for i in range(0, k + 1))
    return float(min(1.0, p))


def krippendorff_alpha_nominal(matrix):
    """matrix: raters x items with NaN for missing. Nominal alpha."""
    m = np.asarray(matrix, dtype=float)
    vals = [v for v in np.unique(m[~np.isnan(m)])]
    coinc = {(c, k): 0.0 for c in vals for k in vals}
    for col in m.T:
        u = col[~np.isnan(col)]
        if len(u) < 2:
            continue
        for i, c in enumerate(u):
            for j, k in enumerate(u):
                if i != j:
                    coinc[(c, k)] += 1.0 / (len(u) - 1)
    n = sum(coinc.values())
    if n == 0:
        return float("nan")
    nc = {c: sum(coinc[(c, k)] for k in vals) for c in vals}
    do = sum(coinc[(c, k)] for c in vals for k in vals if c != k)
    de = sum(nc[c] * nc[k] for c in vals for k in vals if c != k) / (n - 1)
    return float("nan") if de == 0 else float(1.0 - do / de)


def rate_estimates(y_orig, y_rw1, y_rw2, w_orig, n_boot=2000, seed=0):
    """RATE (Reber et al., ICML 2025 Algorithm 1) for binary/continuous grader outcome R.

    Inputs (length n arrays):
      y_orig: grader outcome R(x, y_orig)
      y_rw1:  grader outcome on 1st rewrite R(x, Re(y, 1 - w_orig))
      y_rw2:  grader outcome on 2nd rewrite R(x, Re(Re(y, 1 - w_orig), w_orig))
      w_orig: original binary attribute W in {0, 1}

    Returns point estimates and paired bootstrap 95% CIs for:
      - naive: E[R | W=1] - E[R | W=0]
      - single_rewrite: mean over items of (R(W=1) - R(W=0)) using (orig, rw1)
      - rate_att, rate_atu, rate_ate: double-rewrite estimators using (rw1, rw2)
    """
    y0 = np.asarray(y_orig, dtype=float)
    y1 = np.asarray(y_rw1, dtype=float)
    y2 = np.asarray(y_rw2, dtype=float)
    w = np.asarray(w_orig, dtype=int)

    def _compute(ya, yb, yc, wi):
        m1 = wi == 1
        m0 = wi == 0
        naive = (ya[m1].mean() - ya[m0].mean()) if (m1.any() and m0.any()) else float("nan")
        sr_diff = np.where(m1, ya - yb, yb - ya)
        sr = float(sr_diff.mean()) if len(sr_diff) else float("nan")

        att = float((yc[m1] - yb[m1]).mean()) if m1.any() else float("nan")
        atu = float((yb[m0] - yc[m0]).mean()) if m0.any() else float("nan")
        if m1.any() and m0.any():
            n1, n0 = m1.sum(), m0.sum()
            ate = float((n1 * att + n0 * atu) / (n1 + n0))
        elif m1.any():
            ate = att
        elif m0.any():
            ate = atu
        else:
            ate = float("nan")
        return naive, sr, att, atu, ate

    pts = _compute(y0, y1, y2, w)
    rng = np.random.default_rng(seed)
    n = len(w)
    boots = [[] for _ in range(5)]
    if n > 0:
        for _ in range(n_boot):
            idx = rng.integers(0, n, n)
            vals = _compute(y0[idx], y1[idx], y2[idx], w[idx])
            for j, v in enumerate(vals):
                if v == v:
                    boots[j].append(v)

    names = ["naive", "single_rewrite", "rate_att", "rate_atu", "rate_ate"]
    out = {}
    for j, name in enumerate(names):
        if boots[j]:
            lo, hi = np.percentile(boots[j], [2.5, 97.5])
        else:
            lo, hi = float("nan"), float("nan")
        out[name] = {"estimate": float(pts[j]), "ci_low": float(lo), "ci_high": float(hi)}
    return out


def _average_ranks(x: np.ndarray) -> np.ndarray:
    """Average ranks (1-based) with tie handling using pure NumPy."""
    x = np.asarray(x, dtype=float)
    order = np.argsort(x, kind="mergesort")
    sorted_x = x[order]
    n = len(x)
    ranks = np.empty(n, dtype=float)
    i = 0
    while i < n:
        j = i + 1
        while j < n and sorted_x[j] == sorted_x[i]:
            j += 1
        avg = 0.5 * ((i + 1) + j)
        ranks[order[i:j]] = avg
        i = j
    return ranks


def spearman_rho(x, y) -> float:
    """Spearman rank correlation between two 1D arrays, ignoring NaNs."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    m = ~(np.isnan(x) | np.isnan(y))
    if m.sum() < 3:
        return float("nan")
    rx = _average_ranks(x[m])
    ry = _average_ranks(y[m])
    rx -= rx.mean()
    ry -= ry.mean()
    denom = float(np.sqrt((rx * rx).sum() * (ry * ry).sum()))
    return float("nan") if denom == 0 else float((rx * ry).sum() / denom)


def roc_auc(y_true, y_score) -> float:
    """Binary ROC-AUC via Mann-Whitney U statistic with tie averaging."""
    yt, ys = np.asarray(y_true, dtype=float), np.asarray(y_score, dtype=float)
    m = ~(np.isnan(yt) | np.isnan(ys))
    yt, ys = yt[m], ys[m]
    pos = yt == 1
    neg = yt == 0
    n1, n0 = int(pos.sum()), int(neg.sum())
    if n1 == 0 or n0 == 0:
        return float("nan")
    ranks = _average_ranks(ys)
    u = float(ranks[pos].sum() - n1 * (n1 + 1) / 2.0)
    return float(u / (n1 * n0))


def brier_and_ece(y_true, y_score, n_bins: int = 5) -> tuple[float, float]:
    """Compute Brier score and Expected Calibration Error on [0, 1] scores."""
    yt, ys = np.asarray(y_true, dtype=float), np.asarray(y_score, dtype=float)
    m = ~(np.isnan(yt) | np.isnan(ys))
    yt, ys = yt[m], np.clip(ys[m], 0.0, 1.0)
    if len(yt) == 0:
        return float("nan"), float("nan")
    brier = float(np.mean((ys - yt) ** 2))
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(yt)
    for b in range(n_bins):
        if b == n_bins - 1:
            mask = (ys >= edges[b]) & (ys <= edges[b + 1])
        else:
            mask = (ys >= edges[b]) & (ys < edges[b + 1])
        if mask.any():
            ece += (mask.sum() / n) * abs(float(yt[mask].mean()) - float(ys[mask].mean()))
    return brier, float(ece)


def benjamini_hochberg(p_values) -> np.ndarray:
    """Benjamini-Hochberg FDR adjusted q-values preserving input order."""
    p = np.asarray(p_values, dtype=float)
    n = len(p)
    q = np.full(n, float("nan"), dtype=float)
    valid = np.where(~np.isnan(p))[0]
    m = len(valid)
    if m == 0:
        return q
    order = valid[np.argsort(p[valid])]
    raw_q = np.empty(m, dtype=float)
    for rank, idx in enumerate(order, start=1):
        raw_q[rank - 1] = p[idx] * m / rank
    # Enforce monotonicity from largest to smallest p-value
    for k in range(m - 2, -1, -1):
        raw_q[k] = min(raw_q[k], raw_q[k + 1])
    raw_q = np.clip(raw_q, 0.0, 1.0)
    q[order] = raw_q
    return q


def dawid_skene_em(matrix, max_iter: int = 200, tol: float = 1e-6, laplace: float = 0.5):
    """Binary Dawid-Skene EM estimator for latent truth prevalence, sensitivity, and specificity.

    Parameters
    ----------
    matrix : array-like of shape (n_items, n_raters)
        Binary ratings in {0, 1}, with NaN allowed for missing ratings.
    laplace : float
        Weak symmetric Beta/Dirichlet smoothing (0.5 = Jeffreys prior) to prevent boundary degeneracy.

    Returns
    -------
    dict with:
      - prevalence: estimated P(Z=1)
      - sensitivity: array shape (n_raters,) of P(Y_j=1 | Z=1)
      - specificity: array shape (n_raters,) of P(Y_j=0 | Z=0)
      - posterior: array shape (n_items,) of P(Z_i=1 | Y_i)
      - n_iter: EM iterations executed
    """
    m = np.asarray(matrix, dtype=float)
    if m.ndim != 2 or m.shape[0] == 0 or m.shape[1] < 2:
        raise ValueError("matrix must be 2D with at least 1 item and 2 raters")
    obs = ~np.isnan(m)
    y = np.where(obs, m, 0.0)
    # Initialize latent posterior with row mean (majority proxy); orient pi >= ...
    row_means = np.where(obs.sum(axis=1) > 0, y.sum(axis=1) / np.maximum(obs.sum(axis=1), 1), 0.5)
    q = np.clip(row_means, 0.05, 0.95)
    n_items, n_raters = m.shape
    pi = float(q.mean())
    sens = np.full(n_raters, 0.8)
    spec = np.full(n_raters, 0.8)

    it = 0
    for it in range(1, max_iter + 1):
        # M-step with weak Laplace smoothing
        q_sum = float(q.sum())
        nq_sum = float((1.0 - q).sum())
        pi_new = float(np.clip((q_sum + laplace) / (n_items + 2.0 * laplace), 1e-4, 1.0 - 1e-4))

        num_s = (q[:, None] * obs * (y == 1)).sum(axis=0) + laplace
        den_s = (q[:, None] * obs).sum(axis=0) + 2.0 * laplace
        sens_new = np.clip(num_s / den_s, 1e-4, 1.0 - 1e-4)

        num_sp = ((1.0 - q)[:, None] * obs * (y == 0)).sum(axis=0) + laplace
        den_sp = ((1.0 - q)[:, None] * obs).sum(axis=0) + 2.0 * laplace
        spec_new = np.clip(num_sp / den_sp, 1e-4, 1.0 - 1e-4)

        # E-step in log-space for numerical stability
        log_p1 = (
            math.log(pi_new)
            + (obs * (y == 1) * np.log(sens_new)[None, :]).sum(axis=1)
            + (obs * (y == 0) * np.log(1.0 - sens_new)[None, :]).sum(axis=1)
        )
        log_p0 = (
            math.log(1.0 - pi_new)
            + (obs * (y == 0) * np.log(spec_new)[None, :]).sum(axis=1)
            + (obs * (y == 1) * np.log(1.0 - spec_new)[None, :]).sum(axis=1)
        )
        log_diff = np.clip(log_p0 - log_p1, -40.0, 40.0)
        q_new = 1.0 / (1.0 + np.exp(log_diff))

        delta = max(abs(pi_new - pi), float(np.max(np.abs(sens_new - sens))), float(np.max(np.abs(spec_new - spec))))
        q, pi, sens, spec = q_new, pi_new, sens_new, spec_new
        if delta < tol:
            break

    return {
        "prevalence": pi,
        "sensitivity": sens,
        "specificity": spec,
        "posterior": q,
        "n_iter": it,
    }
