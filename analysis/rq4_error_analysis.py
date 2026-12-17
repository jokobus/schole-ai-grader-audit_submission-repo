"""RQ4: Raw vs. Cleaned Impact and Stratified Structural Error Breakdown.

  uv run python analysis/rq4_error_analysis.py --batch batch1
  uv run python analysis/rq4_error_analysis.py --batch batch2 --private-inspect

Breaks down grader accuracy, kappa, lenient FP rate, and strict FN rate by:
  - Raw vs. Cleaned (filtering non-attempts)
  - Word count bins: 1-2, 3-10, 11-25, 26-60, >60
  - Question type: explain, identify, produce, other
  - Language: en, de, es, fr
With --private-inspect, writes qualitative disagreement review to ../private/error_reviews/
(NEVER inside git!).
"""
import argparse
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from common import PALETTE, fmt_ci, pretty_batch_title, pretty_run_name, reference, save_figure, save_table, setup_ieee_plot  # noqa: E402
from grader_audit import labels, metrics, paths  # noqa: E402


def _len_bin(w: int) -> str:
    if w <= 2:
        return "1-2"
    if w <= 10:
        return "3-10"
    if w <= 25:
        return "11-25"
    if w <= 60:
        return "26-60"
    return ">60"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", default="batch1")
    ap.add_argument("--grader", default=None, help="specific grader column; defaults to best available + production")
    ap.add_argument("--reference-run", default=None)
    ap.add_argument("--human-ref", default="auto")
    ap.add_argument("--private-inspect", action="store_true")
    a = ap.parse_args()

    ref, desc = reference(a.batch, reference_run=a.reference_run, human_mode=a.human_ref)
    ai = labels.load_ai(a.batch)
    meta = labels.load_sample_meta(a.batch)
    if meta.empty:
        raise SystemExit(f"Missing {a.batch}_items.csv; run scripts/clean_dataset.py first.")

    # Raw vs Cleaned summary across all graders
    clean_mask = ~meta["is_non_attempt"].astype(bool)
    rc_rows = []
    for col in ai.columns:
        d_raw = pd.concat([ref.rename("h"), ai[col].rename("p")], axis=1, join="inner").dropna()
        d_cln = d_raw.loc[d_raw.index.intersection(meta.index[clean_mask])]
        k_raw = metrics.cohen_kappa(d_raw["h"], d_raw["p"])
        k_cln = metrics.cohen_kappa(d_cln["h"], d_cln["p"])
        rc_rows.append({
            "grader": col.replace("__run1", ""),
            "raw_n": len(d_raw),
            "raw_acc": f"{(d_raw['h'] == d_raw['p']).mean():.1%}",
            "raw_kappa": f"{k_raw:.3f}",
            "clean_n": len(d_cln),
            "clean_acc": f"{(d_cln['h'] == d_cln['p']).mean():.1%}",
            "clean_kappa": f"{k_cln:.3f}",
            "delta_kappa": f"{k_cln - k_raw:+.3f}",
        })
    rc_df = pd.DataFrame(rc_rows)
    print(f"=== Raw vs. Cleaned Impact ({a.batch}) | ref: {desc} ===")
    print(rc_df.to_string(index=False))

    # Pick graders for stratified breakdown
    targets = []
    if a.grader and a.grader in ai.columns:
        targets = [a.grader]
    else:
        for cand in [
            "production__prod__run1",
            "gemini-4-neon__calibrated_gt__t1.0_low__run1",
            "gemini-4-neon__untuned_baseline__t1.0_low__run1",
            "gemini-4-neon__untuned_baseline__run1",
            "gemini-3.5-flash__untuned_baseline__t1.0_med__run1",
            "gemini-2.5-flash__untuned_baseline__t1.0__run1",
            "gemini-3.5-flash__conceptual__run1",
        ]:
            if cand in ai.columns and cand != a.reference_run:
                targets.append(cand)
        if not targets:
            targets = [c for c in ai.columns if c != a.reference_run][:2]

    meta = meta.copy()
    meta["len_bin"] = meta["word_count"].map(_len_bin)
    strat_rows = []
    dims = [("word_bin", "len_bin"), ("question_type", "question_type"), ("language", "language")]
    if "lesson_class" in meta.columns:
        dims.append(("lesson_class", "lesson_class"))
    for gr in targets:
        d = pd.concat([ref.rename("h"), ai[gr].rename("p"), meta], axis=1, join="inner").dropna(subset=["h", "p"])
        for dim, col in dims:
            order = ["1-2", "3-10", "11-25", "26-60", ">60"] if dim == "word_bin" else sorted(d[col].unique())
            for val in order:
                sub = d[d[col] == val]
                if sub.empty:
                    continue
                c = metrics.confusion(sub["h"], sub["p"])
                n = len(sub)
                strat_rows.append({
                    "grader": gr.replace("__run1", ""),
                    "dimension": dim,
                    "stratum": val,
                    "n": n,
                    "ref_pass": f"{sub['h'].mean():.1%}",
                    "gr_pass": f"{sub['p'].mean():.1%}",
                    "acc": f"{(sub['h'] == sub['p']).mean():.1%}",
                    "fp_rate": f"{c['fp'] / n:.1%}",
                    "fn_rate": f"{c['fn'] / n:.1%}",
                    "_fp_num": c["fp"] / n,
                    "_fn_num": c["fn"] / n,
                })

    sdf = pd.DataFrame(strat_rows)
    print(f"\n=== Stratified Error Breakdown ({a.batch}) ===")
    print(sdf.drop(columns=["_fp_num", "_fn_num"]).to_string(index=False))
    save_table(sdf.drop(columns=["_fp_num", "_fn_num"]), f"error_breakdown_{a.batch}",
               f"Stratified Error Breakdown ({a.batch})",
               f"Reference: {desc}. fp_rate = lenient errors / n; fn_rate = strict errors / n.",
               label=f"tab:err_{a.batch}")

    # Plot word-bin FP vs FN for primary target
    primary = targets[0].replace("__run1", "")
    sub_plot = sdf[(sdf["grader"] == primary) & (sdf["dimension"] == "word_bin")]
    if not sub_plot.empty:
        cfgs = labels.load_run_configs(a.batch)
        w, h_fig = setup_ieee_plot(two_col=False, height=2.45)
        fig, ax = plt.subplots(figsize=(w, h_fig))
        x = np.arange(len(sub_plot))
        ax.bar(x - 0.18, sub_plot["_fp_num"], width=0.36, color=PALETTE[1], label="Lenient (FP/n)")
        ax.bar(x + 0.18, sub_plot["_fn_num"], width=0.36, color=PALETTE[4], label="Strict (FN/n)")
        max_bar = max(0.08, float(max(sub_plot["_fp_num"].max(), sub_plot["_fn_num"].max())))
        for xi, fp_val, fn_val in zip(x, sub_plot["_fp_num"], sub_plot["_fn_num"]):
            if fp_val == 0.0:
                ax.text(xi - 0.18, max_bar * 0.015, "0", ha="center", va="bottom", fontsize=6.5, color="#777777")
            if fn_val == 0.0:
                ax.text(xi + 0.18, max_bar * 0.015, "0", ha="center", va="bottom", fontsize=6.5, color="#777777")
        ax.set_ylim(0.0, max_bar * 1.28)
        ax.set_xticks(x)
        ax.set_xticklabels([f"{r['stratum']}\n(n={r['n']})" for _, r in sub_plot.iterrows()], fontsize=7)
        ax.set_ylabel("Disagreement share")
        p_clean = "Production" if primary == "production__prod" else pretty_run_name(targets[0], cfgs.get(targets[0]), short=True)
        ax.set_title(f"{p_clean} Disagreements by Answer Length ({pretty_batch_title(a.batch)})")
        ax.legend(fontsize=6.5, frameon=True, loc="upper left")
        save_figure(fig, f"fig_error_breakdown_{a.batch}")

    if a.private_inspect:
        paths.assert_private_outside_repo()
        priv_sample = json.loads((paths.SAMPLES_PRIVATE / f"{a.batch}.json").read_text(encoding="utf-8"))["items"]
        by_id = {it["item_id"]: it for it in priv_sample}
        paths.ERROR_REVIEWS_PRIVATE.mkdir(parents=True, exist_ok=True)
        out_md = paths.ERROR_REVIEWS_PRIVATE / f"{a.batch}_disagreements.md"
        lines = [f"# Private Qualitative Disagreement Log ({a.batch})\n",
                 f"Reference: {desc}. Primary grader: {targets[0]}.\n\n"]
        d = pd.concat([ref.rename("h"), ai[targets[0]].rename("p")], axis=1, join="inner").dropna()
        dis = d[d["h"] != d["p"]]
        for iid, row in dis.iterrows():
            it = by_id.get(iid, {})
            kind = "LENIENT_FP" if row["p"] == 1 else "STRICT_FN"
            lines.append(f"## {iid} [{kind}] ({it.get('language', '')})\n")
            lines.append(f"- **Q:** {it.get('question', '')}\n")
            lines.append(f"- **Ref:** {it.get('reference_answer', '')}\n")
            lines.append(f"- **Learner:** {it.get('learner_answer', '')}\n\n")
        out_md.write_text("".join(lines), encoding="utf-8")
        print(f"\nWrote private qualitative review (NEVER commit) to: {out_md}")


if __name__ == "__main__":
    main()
