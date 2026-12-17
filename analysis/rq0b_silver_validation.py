"""RQ0b: Dev tuning (batch1 3-rater majority) & out-of-sample validation (batch2) of silver standard.

  uv run python analysis/rq0b_silver_validation.py
  uv run python analysis/rq0b_silver_validation.py --validate-batch2

Evaluates accuracy, Cohen's kappa (95% CI), unanimous/split accuracy, Spearman rho with human
vote counts, ROC-AUC, Brier score, and ECE for every AI run, plus optional ensemble candidates.
Strictly enforces dev (batch1) -> held-out (batch2: r2, r3, unanimous r2==r3) separation.
"""
import argparse
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from common import PALETTE, fmt_ci, save_figure, save_table, setup_ieee_plot  # noqa: E402
from grader_audit import labels, metrics  # noqa: E402


def _eval_vs_binary(name: str, model_note: str, pred_bin: pd.Series, score_s: pd.Series | None,
                    ref_bin: pd.Series, votes: pd.Series | None = None,
                    r1_score: pd.Series | None = None) -> dict:
    cols = {"h": ref_bin, "p": pred_bin}
    if score_s is not None:
        cols["s"] = score_s
    if votes is not None:
        cols["v"] = votes
    if r1_score is not None:
        cols["r1s"] = r1_score
    d = pd.DataFrame(cols).dropna(subset=["h", "p"])
    h = d["h"].astype(int).values
    p = d["p"].astype(int).values
    prf = metrics.precision_recall_f1(h, p)
    k = metrics.cohen_kappa(h, p)
    klo, khi = metrics.bootstrap_ci(metrics.cohen_kappa, h, p)
    c = metrics.confusion(h, p)

    unam_acc = float("nan")
    split_acc = float("nan")
    if "v" in d.columns:
        vm = d["v"].astype(int).values
        unam = (vm == 0) | (vm == 3)
        split = ~unam
        if unam.any():
            unam_acc = float((h[unam] == p[unam]).mean())
        if split.any():
            split_acc = float((h[split] == p[split]).mean())

    auc = brier = ece = rho_v = rho_r1 = float("nan")
    if "s" in d.columns and d["s"].notna().sum() >= 10:
        ds = d.dropna(subset=["s"])
        auc = metrics.roc_auc(ds["h"].values, ds["s"].values)
        brier, ece = metrics.brier_and_ece(ds["h"].values, ds["s"].values, n_bins=5)
        if "v" in ds.columns:
            rho_v = metrics.spearman_rho(ds["s"].values, ds["v"].values)
        if "r1s" in ds.columns:
            dsr = ds.dropna(subset=["r1s"])
            if len(dsr) >= 10:
                rho_r1 = metrics.spearman_rho(dsr["s"].values, dsr["r1s"].values)

    return {
        "grader": name,
        "notes": model_note,
        "n": len(d),
        "pass": f"{p.mean():.1%}",
        "acc": f"{prf['accuracy']:.1%}",
        "kappa": f"{k:.3f}",
        "kappa_95ci": fmt_ci(klo, khi),
        "FP": c["fp"],
        "FN": c["fn"],
        "unam_acc": "-" if unam_acc != unam_acc else f"{unam_acc:.1%}",
        "split_acc": "-" if split_acc != split_acc else f"{split_acc:.1%}",
        "roc_auc": "-" if auc != auc else f"{auc:.3f}",
        "rho_votes": "-" if rho_v != rho_v else f"{rho_v:.3f}",
        "rho_r1": "-" if rho_r1 != rho_r1 else f"{rho_r1:.3f}",
        "ece": "-" if ece != ece else f"{ece:.3f}",
        "brier": "-" if brier != brier else f"{brier:.3f}",
        "_k": k,
        "_acc": prf["accuracy"],
    }


def _calibration_figure(votes: pd.Series, maj: pd.Series, scores: pd.DataFrame, batch_tag: str, out_name: str):
    fig_candidates = [
        ("gemini-3.5-flash__untuned_baseline__t1.0_med__run1", "Gemini 3.5 Flash (Med)"),
        ("gemini-4-neon__untuned_baseline__t1.0_low__run1", "Gemini 4 Neon (Low)"),
        ("gemini-4-neon__untuned_baseline__t1.0_high__run1", "Gemini 4 Neon (High)"),
        ("gemini-3.5-flash__calibrated_gt__t1.0_med__run1", "Gemini 3.5 Flash Cal. (Med)"),
        ("gemini-4-neon__calibrated_gt__t1.0_low__run1", "Gemini 4 Neon Cal. (Low)"),
    ]
    avail = [(c, lbl) for c, lbl in fig_candidates if c in scores.columns]
    if not avail:
        return
    title_tag = "n=100" if batch_tag == "batch100" else ("n=50 dev" if batch_tag == "batch1" else batch_tag)
    w, h_fig = setup_ieee_plot(two_col=True, height=2.5)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(w, h_fig))
    for idx, (col, lbl) in enumerate(avail[:4]):
        d = pd.concat([votes.rename("v"), scores[col].rename("s")], axis=1).dropna()
        grp = d.groupby("v")["s"].agg(["mean", "sem"])
        ax1.errorbar(grp.index, grp["mean"], yerr=grp["sem"], marker="o", lw=1.5, capsize=3,
                     color=PALETTE[idx % len(PALETTE)], label=lbl)
    ax1.set_xticks([0, 1, 2, 3])
    ax1.set_xticklabels(["0/3\n(unan. fail)", "1/3\n(split fail)", "2/3\n(split pass)", "3/3\n(unan. pass)"], fontsize=7)
    ax1.set_ylim(-0.05, 1.05)
    ax1.set_ylabel("Mean AI score [0, 1]")
    ax1.set_title(f"AI Score vs. Human Consensus ({title_tag})")
    ax1.legend(fontsize=6.0, frameon=True, loc="upper left")

    ax2.plot([0, 1], [0, 1], "--", color="#888888", lw=1, label="Perfect calibration")
    edges = np.linspace(0.0, 1.0, 6)
    for idx, (col, lbl) in enumerate(avail[:4]):
        d = pd.concat([maj.rename("h"), scores[col].rename("s")], axis=1).dropna()
        xs, ys = [], []
        for b in range(5):
            m = (d["s"] >= edges[b]) & (d["s"] <= edges[b + 1] if b == 4 else d["s"] < edges[b + 1])
            if m.any():
                xs.append(float(d.loc[m, "s"].mean()))
                ys.append(float(d.loc[m, "h"].mean()))
        if xs:
            ax2.plot(xs, ys, marker="s", lw=1.5, color=PALETTE[idx % len(PALETTE)], label=lbl)
    ax2.set_xlim(-0.05, 1.05)
    ax2.set_ylim(-0.05, 1.05)
    ax2.set_xlabel("Mean predicted score")
    ax2.set_ylabel("Empirical 3-rater majority pass")
    ax2.set_title(f"Reliability Diagram ({title_tag})")
    ax2.legend(fontsize=6.0, frameon=True, loc="upper left")
    save_figure(fig, out_name)


def _evaluate_split(batch: str, table_name: str, title: str, fig_name: str | None = None):
    h = labels.load_human(batch)
    h3 = h.dropna(thresh=3) if not h.empty else h
    votes = h3.sum(axis=1)
    maj = labels.human_majority(h3).dropna()
    r1_path = Path(f"data/labels/human/{batch}/r1.csv")
    r1_score = None
    if r1_path.exists():
        r1_df = pd.read_csv(r1_path).set_index("item_id")
        if "score" in r1_df.columns:
            r1_score = pd.to_numeric(r1_df["score"], errors="coerce")

    ai = labels.load_ai(batch)
    scores = labels.load_ai_scores(batch)
    cfgs = labels.load_run_configs(batch)

    rows = []
    for col in ai.columns:
        cfg = cfgs.get(col, {})
        note = f"T={cfg.get('temperature', '-')}, thk={cfg.get('thinking_level', '-')}"
        sc = scores[col] if col in scores.columns else None
        rows.append(_eval_vs_binary(col, note, ai[col], sc, maj, votes=votes, r1_score=r1_score))

    prefixes = {}
    for col in ai.columns:
        if "__run" in col:
            pref = col.rsplit("__run", 1)[0]
            prefixes.setdefault(pref, []).append(col)
    for pref, cols in sorted(prefixes.items()):
        if len(cols) >= 3:
            cols3 = sorted(cols)[:3]
            sub = ai[cols3].dropna()
            if len(sub) == len(maj):
                maj_pred = (sub.sum(axis=1) >= 2).astype(int)
                sc_mean = scores[cols3].mean(axis=1) if all(c in scores.columns for c in cols3) else None
                rows.append(_eval_vs_binary(f"{pref}__3vote_maj", "3-run majority vote", maj_pred, sc_mean, maj, votes=votes, r1_score=r1_score))

    df = pd.DataFrame(rows).sort_values(["_k", "_acc"], ascending=[False, False]).drop(columns=["_k", "_acc"])
    n_unan = int(((votes == 0) | (votes == 3)).sum())
    n_split = int(len(maj) - n_unan)
    print(f"\n=== {title} (n={len(maj)}, unanimous={n_unan}, split={n_split}) ===")
    print(df.to_string(index=False))
    save_table(
        df,
        table_name,
        title,
        f"Ranked by Cohen's kappa vs 3-rater majority. unanimous={n_unan}; split={n_split}.",
        label=f"tab:{table_name}",
    )
    if fig_name:
        _calibration_figure(votes, maj, scores, batch, fig_name)


def _evaluate_batch1():
    _evaluate_split("batch1", "silver_dev_batch1", "Dev Silver-Standard Benchmark on batch1 (H001..H050, 3-Rater Majority)", "fig_calibration_batch1")


def _evaluate_batch2():
    h2 = labels.load_human("batch2")
    ai2 = labels.load_ai("batch2")
    sc2 = labels.load_ai_scores("batch2")
    if h2.empty or ai2.empty:
        print("batch2 human or AI labels not yet present.")
        return

    maj2 = labels.human_majority(h2).dropna()
    h2_3 = h2.loc[maj2.index]
    votes2 = h2_3.sum(axis=1)
    refs = [("3rater_maj", maj2)]
    both = h2[["r2", "r3"]].dropna() if {"r2", "r3"}.issubset(h2.columns) else pd.DataFrame()
    if not both.empty:
        refs.append(("r2==r3_unam", both[both["r2"] == both["r3"]]["r2"]))
    for col in sorted(h2.columns):
        refs.append((col, h2[col].dropna()))

    rows = []
    for ref_name, ref_s in refs:
        v = votes2 if ref_name == "3rater_maj" else None
        for col in ai2.columns:
            sc = sc2[col] if col in sc2.columns else None
            r = _eval_vs_binary(col, ref_name, ai2[col], sc, ref_s, votes=v)
            r["reference"] = ref_name
            r.pop("notes", None)
            rows.append(r)

    df = pd.DataFrame(rows)
    cols = ["reference", "grader", "n", "pass", "acc", "kappa", "kappa_95ci", "FP", "FN", "unam_acc", "split_acc", "roc_auc", "ece"]
    df_out = df.sort_values(["reference", "_k"], ascending=[True, False])[cols]
    print("\n=== RQ0b Held-Out Validation (batch2, 3-rater majority H051..H100 n=50) ===")
    print(df_out[df_out["reference"] == "3rater_maj"].to_string(index=False))
    save_table(
        df_out,
        "silver_validation",
        "Held-Out Silver-Standard Validation on batch2 (H051..H100, seed=13)",
        "Out-of-sample evaluation against 3-rater majority (n=50), individual raters r1/r2 (n=50), r3 (n=60), and r2==r3 unanimous (n=41).",
        label="tab:silver_val",
    )

    if labels.load_human("batch100").shape[0] >= 100:
        # Check rater homogeneity across H001..H050 vs H051..H100
        h1 = labels.load_human("batch1")[["r1", "r2", "r3"]].dropna()
        h2_c = h2[["r1", "r2", "r3"]].dropna()
        h100 = labels.load_human("batch100")[["r1", "r2", "r3"]].dropna()
        print("\n=== Rater Homogeneity Check (H001..H050 vs H051..H100 vs H001..H100) ===")
        for lbl_s, sub in [("H001..H050 (n=50)", h1), ("H051..H100 (n=50)", h2_c), ("Pooled n=100", h100)]:
            rates = ", ".join(f"{c}={sub[c].mean():.1%}" for c in ("r1", "r2", "r3"))
            fk = metrics.fleiss_kappa(sub.astype(int).values)
            ka = metrics.krippendorff_alpha_nominal(sub.astype(int).values.T)
            maj_p = labels.human_majority(sub).mean()
            print(f"  {lbl_s:20s}: {rates} | maj={maj_p:.1%} | Fleiss k={fk:.3f} | alpha={ka:.3f}")
        _evaluate_split("batch100", "silver_batch100", "Unified Human Benchmark on batch100 (H001..H100, 3-Rater Majority)", "fig_calibration_batch100")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--validate-batch2", action="store_true")
    a = ap.parse_args()
    _evaluate_batch1()
    if a.validate_batch2:
        _evaluate_batch2()


if __name__ == "__main__":
    main()
