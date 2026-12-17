"""RQ1: Prompt x Model x Temperature/Thinking ablation against human reference.

  uv run python analysis/prompt_ablation.py --batch batch1
  uv run python analysis/prompt_ablation.py --batch batch1 --clean-only

Reports pass rate, accuracy, F1, Cohen's kappa (95% CI), TP/TN/FP/FN, McNemar exact p
vs. production (when available), and settings from configs/<batch>/.
Saves results/tables/prompt_ablation_<batch>.* and results/figures/fig_prompt_ablation_<batch>.*.
"""
import argparse
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from common import PALETTE, fmt_ci, pretty_batch_title, pretty_run_name, reference, save_figure, save_table, setup_ieee_plot  # noqa: E402
from grader_audit import labels, metrics  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", default="batch1")
    ap.add_argument("--clean-only", action="store_true")
    ap.add_argument("--reference-run", default=None)
    ap.add_argument("--human-ref", default="auto", help="auto | unanimous | r1 | r2 | r3")
    a = ap.parse_args()

    ref, desc = reference(a.batch, reference_run=a.reference_run, human_mode=a.human_ref)
    ai = labels.load_ai(a.batch)
    meta = labels.load_sample_meta(a.batch)
    cfgs = labels.load_run_configs(a.batch)

    if a.clean_only and not meta.empty and "is_non_attempt" in meta.columns:
        keep = meta.index[~meta["is_non_attempt"].astype(bool)]
        ref = ref.loc[ref.index.intersection(keep)]
        ai = ai.loc[ai.index.intersection(keep)]

    print(f"Reference: {desc}; items: {len(ref)}; reference pass rate: {ref.mean():.1%} (clean_only={a.clean_only})\n")
    prod_col = "production__prod__run1" if "production__prod__run1" in ai.columns else None

    rows = []
    plot_data = []
    for run in ai.columns:
        d = pd.concat([ref.rename("h"), ai[run].rename("a")], axis=1, join="inner").dropna()
        if d.empty:
            continue
        h, p = d["h"].values, d["a"].values
        c = metrics.confusion(h, p)
        prf = metrics.precision_recall_f1(h, p)
        k = metrics.cohen_kappa(h, p)
        klo, khi = metrics.bootstrap_ci(metrics.cohen_kappa, h, p)

        p_mcnemar = float("nan")
        if prod_col and run != prod_col:
            dp = pd.concat([ref.rename("h"), ai[run].rename("a"), ai[prod_col].rename("prod")], axis=1, join="inner").dropna()
            if not dp.empty:
                p_mcnemar = metrics.mcnemar_exact_p(dp["h"].values, dp["a"].values, dp["prod"].values)

        cfg = cfgs.get(run, {})
        temp = cfg.get("temperature")
        thk = cfg.get("thinking_level")
        rows.append({
            "run": run,
            "temp": "-" if temp is None else str(temp),
            "thinking": "-" if thk is None else str(thk),
            "n": len(d),
            "pass": f"{p.mean():.1%}",
            "acc": f"{prf['accuracy']:.1%}",
            "f1": f"{prf['f1']:.2f}",
            "kappa": f"{k:.2f}",
            "kappa_95ci": fmt_ci(klo, khi),
            "TP": c["tp"], "TN": c["tn"], "FP": c["fp"], "FN": c["fn"],
            "p_vs_prod": "-" if p_mcnemar != p_mcnemar else f"{p_mcnemar:.3f}",
        })
        plot_data.append({
            "run": pretty_run_name(run, cfg, short=False),
            "kappa": k, "klo": klo, "khi": khi,
            "pass": p.mean(), "fp": c["fp"], "fn": c["fn"],
        })

    out = pd.DataFrame(rows)
    print(out.to_string(index=False))
    suffix = f"{a.batch}_clean" if a.clean_only else a.batch
    save_table(
        out,
        f"prompt_ablation_{suffix}",
        f"Prompt and Model Comparison ({suffix})",
        f"Reference: {desc}. 95% bootstrap CIs (2000 resamples). Small-n intervals are wide.",
        label=f"tab:ablation_{suffix}",
    )

    # 2-panel IEEE figure: kappa with 95% CIs + FP/FN error asymmetry
    if plot_data:
        pdf = pd.DataFrame(plot_data).sort_values("kappa", ascending=True)
        w, h_fig = setup_ieee_plot(two_col=True, height=max(2.4, 0.175 * len(pdf) + 0.55))
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(w, h_fig), sharey=True,
                                       gridspec_kw={"width_ratios": [1.3, 1.0]})
        y = np.arange(len(pdf))
        xerr_lo = np.maximum(0, pdf["kappa"] - pdf["klo"])
        xerr_hi = np.maximum(0, pdf["khi"] - pdf["kappa"])
        ax1.errorbar(pdf["kappa"], y, xerr=[xerr_lo, xerr_hi], fmt="o", color=PALETTE[0],
                     ecolor=PALETTE[0], capsize=2.5, markersize=4.5)
        ax1.axvline(0.0, color="gray", linestyle="--", linewidth=0.8)
        ax1.set_yticks(y)
        ax1.set_yticklabels(pdf["run"], fontsize=7.2)
        ax1.set_xlabel("Cohen's $\\kappa$ vs. human ref (95% CI)")
        b_lbl = f"{pretty_batch_title(a.batch)}, clean" if a.clean_only else pretty_batch_title(a.batch)
        ax1.set_title(f"Agreement vs. Human Majority ({b_lbl})")

        ax2.barh(y - 0.16, pdf["fp"], height=0.32, color=PALETTE[1], label="FP (too lenient)")
        ax2.barh(y + 0.16, pdf["fn"], height=0.32, color=PALETTE[4], label="FN (too strict)")
        ax2.set_xlabel("Count of errors")
        ax2.set_title("Error Asymmetry")
        ax2.legend(loc="upper right", frameon=True)
        save_figure(fig, f"fig_prompt_ablation_{suffix}")
    print(f"\nSaved results/tables/prompt_ablation_{suffix}.* and fig_prompt_ablation_{suffix}.*")


if __name__ == "__main__":
    main()
