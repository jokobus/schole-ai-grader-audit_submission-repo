"""RQ5: Behavioural (Predictive) Validity & Benjamini-Hochberg Multiplicity Audit.

  uv run python analysis/rq5_behavioural_validity.py
  uv run python analysis/rq5_behavioural_validity.py --silver gemini-4-neon__calibrated_gt__t1.0_med__run1

Reconstructs the next key-scored activity outcome (mcq, fill-blank, categorization,
connection, sequencing) in the same subsection from levelB_2026-10-15, fits covariate-
adjusted logistic models (controlling for learner prior accuracy logit, log prior
count, and next activity modality) with learner-cluster-robust sandwich SEs and
Benjamini-Hochberg FDR q-values across all tested graders (addressing AIED Review W1).

Privacy: never writes learner text, answers, or raw hashes to git; only item_id,
anonymized integer learner/lesson cluster indices, and structural outcome covariates.
"""
import argparse
import glob
import io
import json
import math
import sys
import zipfile
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from common import PALETTE, fmt_ci, pretty_run_name, save_figure, save_table, setup_ieee_plot  # noqa: E402
from grader_audit import labels, metrics, paths  # noqa: E402

MCQ = {"mcq", "multiple-choice-question"}
FILL = {"fill-blank", "fill-in-the-blank-question"}
CRIT_MODS = MCQ | FILL | {"categorization", "connection", "sequencing"}


def _norm(s: str) -> str:
    return " ".join((s or "").split()).lower()


def _score_keyed(mod: str, chunk: dict, me: dict) -> bool | None:
    try:
        if mod in MCQ:
            sel = me.get("selected_option_id")
            opts = chunk.get("options") or []
            if sel is None or not isinstance(sel, int) or sel >= len(opts):
                return None
            return bool(opts[sel].get("is_correct"))
        if mod in FILL:
            ans = me.get("answers") or {}
            blanks = (chunk.get("content") or {}).get("blanks") or []
            if not ans or not blanks:
                return None
            hits = []
            for b in blanks:
                a = ans.get(b.get("id"))
                if a is None:
                    hits.append(False)
                    continue
                match = [o for o in b.get("options") or [] if (o.get("text") or "").strip().lower() == str(a).strip().lower()]
                if not match:
                    return None
                hits.append(bool(match[0].get("is_correct")))
            return all(hits)
        data = chunk.get("data") or {}
        if mod == "categorization":
            items = data.get("items") or []
            pl = me.get("placements") or {}
            if not items or not pl:
                return None
            return all(pl.get(str(i)) == it.get("correctZone") for i, it in enumerate(items))
        if mod == "connection":
            pairs = me.get("pairs") or {}
            items = data.get("items") or []
            if not pairs or not items:
                return None
            return all(pairs.get(it.get("id")) == it.get("id") for it in items)
        if mod == "sequencing":
            order = me.get("order")
            items = data.get("items") or []
            if not order or not items or len(order) != len(items):
                return None
            return all(items[idx].get("correctPosition") == pos for pos, idx in enumerate(order))
    except Exception:
        return None
    return None


def _norm_cdf_two_sided_p(z: float) -> float:
    return float(math.erfc(abs(z) / math.sqrt(2.0)))


def fit_cluster_logit(y: np.ndarray, X: np.ndarray, clusters: np.ndarray, l2: float = 1e-4):
    """Pure-NumPy Newton-IRLS logistic regression with Liang-Zeger cluster-robust sandwich SEs."""
    n, p = X.shape
    beta = np.zeros(p, dtype=float)
    pen = np.eye(p, dtype=float) * l2
    pen[0, 0] = 0.0  # do not ridge intercept

    for _ in range(35):
        eta = np.clip(X @ beta, -20.0, 20.0)
        mu = 1.0 / (1.0 + np.exp(-eta))
        w = np.maximum(mu * (1.0 - mu), 1e-8)
        grad = X.T @ (y - mu) - pen @ beta
        hess = (X * w[:, None]).T @ X + pen
        step = np.linalg.solve(hess, grad)
        beta += step
        if float(np.max(np.abs(step))) < 1e-7:
            break

    eta = np.clip(X @ beta, -20.0, 20.0)
    mu = 1.0 / (1.0 + np.exp(-eta))
    w = np.maximum(mu * (1.0 - mu), 1e-8)
    bread = np.linalg.inv((X * w[:, None]).T @ X + pen)

    # Cluster-summed score vectors -> Liang-Zeger sandwich variance
    resid = y - mu
    u_rows = X * resid[:, None]
    uniq, inv = np.unique(clusters, return_inverse=True)
    G = len(uniq)
    cluster_u = np.zeros((G, p), dtype=float)
    np.add.at(cluster_u, inv, u_rows)
    dfc = (G / max(G - 1, 1)) * ((n - 1) / max(n - p, 1))
    meat = cluster_u.T @ cluster_u
    cov = dfc * (bread @ meat @ bread)
    se = np.sqrt(np.maximum(np.diag(cov), 1e-12))
    return beta, se


def build_behavioural_dataset() -> pd.DataFrame:
    """Extract next-key-scored outcome and prior ability for batch_all items."""
    parts = sorted(glob.glob(str(paths.REPO.parent / "ml4science" / "Data (restricted, NDA only)" / "levelB_2026-10-15.zip.part-*")))
    if not parts:
        raise FileNotFoundError("Could not find levelB_2026-10-15.zip.part-*")
    buf = io.BytesIO()
    for p in parts:
        buf.write(Path(p).read_bytes())
    buf.seek(0)
    zf = zipfile.ZipFile(buf)

    gen = pd.read_csv(zf.open([n for n in zf.namelist() if n.endswith("prod/generations.csv")][0]))
    cur = pd.read_csv(zf.open([n for n in zf.namelist() if n.endswith("prod/curricula.csv")][0]), usecols=["curriculum", "template"])
    gen = gen.merge(cur, on="curriculum", how="left").set_index("generation")
    act_p = [n for n in zf.namelist() if n.endswith("prod/activities.jsonl")][0]

    batch_all = json.loads((paths.SAMPLES_PRIVATE / "batch_all.json").read_text(encoding="utf-8"))["items"]
    qa_to_id = {(_norm(it["question"]), _norm(it["learner_answer"])): it["item_id"] for it in batch_all}

    seen_qa = set()
    open_rows = []
    keyed_rows = []
    with zf.open(act_p) as f:
        for line in f:
            r = json.loads(line)
            mod = r.get("modality")
            gen_id = r.get("generation")
            if gen_id not in gen.index:
                continue
            g = gen.loc[gen_id]
            acct_cls = str(g["account_class"])
            if mod in ("open-answer", "open-answer-question"):
                if acct_cls == "research_participant":
                    continue
                ch = r.get("chunk") or {}
                qt = ch.get("question_text", "")
                for e in r.get("engagement") or []:
                    if e.get("play_number") != 1:
                        continue
                    me = e.get("modality_engagement") or {}
                    lf = me.get("llm_feedback")
                    if "answer" not in me or not isinstance(lf, dict) or "is_correct" not in lf:
                        continue
                    key = (_norm(qt), _norm(me.get("answer", "")))
                    if key in seen_qa:
                        continue
                    seen_qa.add(key)
                    iid = qa_to_id.get(key)
                    if not iid:
                        continue
                    gv = "v2_alpha_beta" if "alpha" in lf else ("v1_score" if "score" in lf else "v1_verdict")
                    open_rows.append({
                        "item_id": iid,
                        "generation": gen_id,
                        "order": r.get("order"),
                        "curriculum": g["curriculum"],
                        "learner": g["learner"],
                        "lesson": g["lesson"],
                        "ts": e.get("submitted_at"),
                        "grader_version": gv,
                    })
            elif mod in CRIT_MODS:
                eng = r.get("engagement") or []
                first = next((e for e in eng if not e.get("skipped")), None)
                if first is None:
                    continue
                c = _score_keyed(mod, r.get("chunk") or {}, first.get("modality_engagement") or {})
                if c is None:
                    continue
                keyed_rows.append({
                    "generation": gen_id,
                    "order": r.get("order"),
                    "curriculum": g["curriculum"],
                    "learner": g["learner"],
                    "modality": "mcq" if mod in MCQ else ("fill-blank" if mod in FILL else mod),
                    "ts": first.get("submitted_at"),
                    "correct": int(bool(c)),
                })

    odf = pd.DataFrame(open_rows)
    kdf = pd.DataFrame(keyed_rows)
    odf["ts"] = pd.to_datetime(odf["ts"], utc=True, format="ISO8601")
    kdf["ts"] = pd.to_datetime(kdf["ts"], utc=True, format="ISO8601")

    m = odf[["item_id", "generation", "order"]].merge(
        kdf[["generation", "order", "correct", "modality"]], on="generation", suffixes=("", "_k")
    )
    m = m[m["order_k"] > m["order"]].sort_values(["item_id", "order_k"])
    nxt = m.groupby("item_id").head(1).set_index("item_id")
    later_mean = m.groupby("item_id")["correct"].mean()
    odf["next_correct"] = odf["item_id"].map(nxt["correct"])
    odf["next_modality"] = odf["item_id"].map(nxt["modality"])
    odf["later_mean"] = odf["item_id"].map(later_mean)

    # Prior key-scored accuracy in same curriculum strictly before open-answer timestamp
    pri = odf[["item_id", "curriculum", "ts"]].merge(
        kdf.dropna(subset=["ts"])[["curriculum", "ts", "correct"]].rename(columns={"ts": "ts_k"}),
        on="curriculum",
        how="left",
    )
    pri = pri[pri["ts_k"] < pri["ts"]].groupby("item_id")["correct"].agg(["sum", "count"])
    odf["prior_k"] = odf["item_id"].map(pri["sum"]).fillna(0).astype(int)
    odf["prior_n"] = odf["item_id"].map(pri["count"]).fillna(0).astype(int)
    odf["prior_acc"] = (odf["prior_k"] + 1.0) / (odf["prior_n"] + 2.0)

    # Pseudonymize hashes to compact integers before saving anywhere in repo
    odf["learner_idx"] = pd.factorize(odf["learner"])[0]
    odf["lesson_idx"] = pd.factorize(odf["lesson"])[0]
    keep_cols = ["item_id", "learner_idx", "lesson_idx", "grader_version", "next_correct", "next_modality", "prior_n", "prior_acc", "later_mean"]
    return odf[keep_cols].sort_values("item_id")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--silver", default=None, help="optional silver standard AI run column name")
    a = ap.parse_args()

    out_cache = paths.SAMPLES_PUBLIC / "batch_all_behavioural.csv"
    df_beh = build_behavioural_dataset()
    df_beh.to_csv(out_cache, index=False)

    ai = labels.load_ai("batch_all")
    d = df_beh.set_index("item_id").join(ai, how="inner")
    d = d[d["next_correct"].notna()].copy()

    # Candidate graders available on batch_all
    graders = [c for c in ai.columns if d[c].notna().sum() == len(d)]
    if a.silver and a.silver in graders:
        # Ensure production first and silver ordered clearly
        ordered = [c for c in ["production__prod__run1"] if c in graders]
        ordered += [c for c in graders if c not in ordered]
        graders = ordered

    if not graders:
        raise SystemExit("No complete AI runs found on batch_all for behavioural validity.")

    d["y"] = d["next_correct"].astype(int)
    d["prior_logit"] = np.log(d["prior_acc"] / (1.0 - d["prior_acc"]))
    d["log_prior_n"] = np.log1p(d["prior_n"])
    mod_dummies = pd.get_dummies(d["next_modality"].fillna("mcq"), prefix="mod", drop_first=True, dtype=float)
    ver_dummies = pd.get_dummies(d["grader_version"].fillna("v1"), prefix="ver", drop_first=True, dtype=float)

    print(f"=== RQ5 Behavioural Validity (batch_all next key-scored criterion, n={len(d)}/{len(df_beh)}, learners={d['learner_idx'].nunique()}, base_rate={d['y'].mean():.1%}) ===")

    rows = []
    pvals = []
    for g in graders:
        X_df = pd.concat([
            pd.Series(1.0, index=d.index, name="intercept"),
            d[g].astype(float).rename("verdict"),
            d["prior_logit"],
            d["log_prior_n"],
            mod_dummies,
            ver_dummies,
        ], axis=1)
        beta, se = fit_cluster_logit(d["y"].values, X_df.to_numpy(dtype=float), d["learner_idx"].values)
        b_g, se_g = float(beta[1]), float(se[1])
        z = b_g / se_g
        pval = _norm_cdf_two_sided_p(z)
        pvals.append(pval)
        or_est = math.exp(b_g)
        or_lo = math.exp(b_g - 1.96 * se_g)
        or_hi = math.exp(b_g + 1.96 * se_g)
        auc_v = metrics.roc_auc(d["y"].values, d[g].values)
        r_pass = float(d.loc[d[g] == 1, "y"].mean())
        r_fail = float(d.loc[d[g] == 0, "y"].mean())
        rows.append({
            "grader": g.replace("__run1", ""),
            "n": len(d),
            "learners": int(d["learner_idx"].nunique()),
            "next_after_fail": f"{r_fail:.1%}",
            "next_after_pass": f"{r_pass:.1%}",
            "OR": f"{or_est:.2f}",
            "OR_95ci": fmt_ci(or_lo, or_hi),
            "p_raw": f"{pval:.4f}",
            "AUC": f"{auc_v:.3f}",
            "_or": or_est, "_lo": or_lo, "_hi": or_hi, "_p": pval,
        })

    qvals = metrics.benjamini_hochberg(pvals)
    for r, q in zip(rows, qvals):
        r["q_BH"] = f"{q:.4f}"
        r["_q"] = float(q)

    res_df = pd.DataFrame(rows)
    disp_cols = ["grader", "n", "learners", "next_after_fail", "next_after_pass", "OR", "OR_95ci", "p_raw", "q_BH", "AUC"]
    print(res_df[disp_cols].to_string(index=False))

    save_table(
        res_df[disp_cols],
        "behavioural_validity_batch_all",
        "Behavioural Validity on Next Key-Scored Activity (batch_all)",
        "Logistic regression adjusted for learner prior accuracy, log prior count, next-activity modality, and grader version, with learner-cluster sandwich SEs and Benjamini-Hochberg FDR q-values.",
        label="tab:behav_all",
    )

    # Forest plot
    cfgs = labels.load_run_configs("batch_all")
    w, h_fig = setup_ieee_plot(two_col=False, height=2.25)
    fig, ax = plt.subplots(figsize=(w, h_fig))
    ax.axvline(1.0, ls="--", color="#888888", lw=1.0)
    y_pos = np.arange(len(res_df))
    for i, r in res_df.iterrows():
        col = PALETTE[1] if "production" in r["grader"] else PALETTE[0]
        ax.errorbar(
            r["_or"], i,
            xerr=[[max(0.0, r["_or"] - r["_lo"])], [max(0.0, r["_hi"] - r["_or"])]],
            fmt="o", color=col, capsize=3, markersize=5.5,
        )
    ax.set_yticks(y_pos)
    y_lbls = [pretty_run_name(f"{r['grader']}__run1", cfgs.get(f"{r['grader']}__run1"), short=False)
              for _, r in res_df.iterrows()]
    ax.set_yticklabels(y_lbls, fontsize=6.5)
    ax.set_xlabel("Adjusted Odds Ratio (next key-scored success)")
    q_max = max(float(r["_q"]) for r in rows) if rows else 0.48
    ax.set_title(f"Behavioural Validity on Next Activity (n={len(d)}, all $q_{{BH}}={q_max:.2f}$)")
    ax.invert_yaxis()
    save_figure(fig, "fig_behavioural_validity")


if __name__ == "__main__":
    main()
