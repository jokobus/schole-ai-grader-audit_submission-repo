"""RQ0: Inter-rater agreement among human raters and all available graders.

  uv run python analysis/rq0_human_agreement.py --batch batch1
  uv run python analysis/rq0_human_agreement.py --batch batch2 --clean-only

Computes pairwise Cohen's kappa (95% bootstrap CI), raw agreement, Fleiss' kappa,
and Krippendorff's alpha; saves results/tables/agreement_matrix_<batch>.* and
results/figures/fig_agreement_heatmap_<batch>.{pdf,png}.
"""
import argparse
import itertools
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from common import fmt_ci, pretty_batch_title, pretty_run_name, save_figure, save_table, setup_ieee_plot  # noqa: E402
from grader_audit import labels, metrics  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", default="batch1")
    ap.add_argument("--clean-only", action="store_true")
    a = ap.parse_args()

    h = labels.load_human(a.batch)
    ai = labels.load_ai(a.batch)
    meta = labels.load_sample_meta(a.batch)
    cfgs = labels.load_run_configs(a.batch)

    if a.clean_only and not meta.empty and "is_non_attempt" in meta.columns:
        keep = meta.index[~meta["is_non_attempt"].astype(bool)]
        h = h.loc[h.index.intersection(keep)] if not h.empty else h
        ai = ai.loc[ai.index.intersection(keep)] if not ai.empty else ai

    print(f"=== RQ0 Agreement Summary ({a.batch}, clean_only={a.clean_only}) ===")
    if not h.empty:
        print("Human raters:", list(h.columns), "| items:", h.notna().sum().to_dict())
        if h.shape[1] < 2:
            col = h.columns[0]
            print(f"Only one human rater ({col}): human-human agreement cannot be computed yet.")
            print(f"Single-rater pass rate: {h[col].mean():.1%} (n={h[col].notna().sum()})")
        else:
            for r1, r2 in itertools.combinations(h.columns, 2):
                d = h[[r1, r2]].dropna()
                k = metrics.cohen_kappa(d[r1].values, d[r2].values)
                lo, hi = metrics.bootstrap_ci(metrics.cohen_kappa, d[r1].values, d[r2].values)
                print(f"{r1} vs {r2}: n={len(d)} raw={(d[r1]==d[r2]).mean():.1%} kappa={k:.2f} {fmt_ci(lo, hi)}")
            print("Human Krippendorff alpha:", f"{metrics.krippendorff_alpha_nominal(h.T.values):.2f}")
            print("Human Fleiss kappa:", f"{metrics.fleiss_kappa(h.values):.2f}")

    # Combined matrix: human + all AI graders
    comb = pd.concat([h, ai], axis=1).dropna()
    if comb.shape[1] >= 2 and len(comb) > 0:
        cols = list(comb.columns)
        mat = np.zeros((len(cols), len(cols)), dtype=float)
        for i, c1 in enumerate(cols):
            for j, c2 in enumerate(cols):
                mat[i, j] = 1.0 if i == j else metrics.cohen_kappa(comb[c1].values, comb[c2].values)
        df_mat = pd.DataFrame(np.round(mat, 3), index=cols, columns=cols)
        print(f"\nPairwise Cohen's kappa across {len(cols)} raters/graders (n={len(comb)}):")
        print(df_mat.to_string())
        print(f"Overall Fleiss' kappa (all {len(cols)}): {metrics.fleiss_kappa(comb.values):.3f}")
        print(f"Overall Krippendorff's alpha (all {len(cols)}): {metrics.krippendorff_alpha_nominal(comb.T.values):.3f}")

        suffix = f"{a.batch}_clean" if a.clean_only else a.batch
        df_out = df_mat.reset_index().rename(columns={"index": "grader"})
        save_table(df_out, f"agreement_matrix_{suffix}", f"Pairwise Cohen kappa ({suffix})",
                   f"n={len(comb)} items. Fleiss kappa={metrics.fleiss_kappa(comb.values):.2f}.",
                   label=f"tab:agree_{suffix}")

        # IEEE Heatmap figure
        n_c = len(cols)
        cell = 0.34 if n_c <= 26 else 0.28
        setup_ieee_plot(two_col=True, height=max(4.5, n_c * cell + 2.4))
        fig, ax = plt.subplots(figsize=(n_c * cell + 2.8, n_c * cell + 2.4))
        im = ax.imshow(mat, vmin=0.0, vmax=1.0, cmap="YlGnBu")
        labels_short = [pretty_run_name(c, cfgs.get(c), short=True) for c in cols]
        tick_fs = 6.4 if n_c <= 26 else 5.2
        cell_fs = 5.6 if n_c <= 26 else 4.5
        ax.set_xticks(range(n_c))
        ax.set_yticks(range(n_c))
        ax.set_xticklabels(labels_short, rotation=45, ha="right", rotation_mode="anchor", fontsize=tick_fs)
        ax.set_yticklabels(labels_short, fontsize=tick_fs)
        for i in range(n_c):
            for j in range(n_c):
                val = mat[i, j]
                ax.text(j, i, f"{val:.2f}", ha="center", va="center",
                        fontsize=cell_fs, color="white" if val > 0.62 else "black")
        ax.grid(False)
        ax.set_title(f"Pairwise Cohen's $\\kappa$ ({pretty_batch_title(a.batch)}, n={len(comb)})", fontsize=9.0, pad=10)
        fig.colorbar(im, ax=ax, fraction=0.042, pad=0.03)
        save_figure(fig, f"fig_agreement_heatmap_{suffix}")


if __name__ == "__main__":
    main()
