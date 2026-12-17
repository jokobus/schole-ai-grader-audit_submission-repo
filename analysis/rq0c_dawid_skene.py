"""RQ0c: Dawid-Skene Latent-Class Sensitivity & Specificity Analysis.

  uv run python analysis/rq0c_dawid_skene.py --batch batch1
  uv run python analysis/rq0c_dawid_skene.py --batch batch_all

Estimates each rater's / grader's latent sensitivity P(pass | true=1) and
specificity P(fail | true=0) with bootstrap 95% CIs under a binary Dawid-Skene EM model,
directly addressing AIED Review W2 (separating leniency/low-specificity from strictness).
Supports both:
  - Label-free audit panel (production + independent LLMs, plus sensitivity check)
  - Grounded human + AI panel when human labels exist (batch1)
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


def _fit_panel_with_ci(panel_name: str, df: pd.DataFrame, n_boot: int = 400, seed: int = 42) -> tuple[pd.DataFrame, float]:
    """Fit Dawid-Skene EM on (items x raters) DataFrame with item-bootstrap 95% CIs."""
    mat = df.to_numpy(dtype=float)
    point = metrics.dawid_skene_em(mat)
    rng = np.random.default_rng(seed)
    n_items, n_raters = mat.shape
    boot_sens = np.empty((n_boot, n_raters), dtype=float)
    boot_spec = np.empty((n_boot, n_raters), dtype=float)
    boot_prev = np.empty(n_boot, dtype=float)
    for b in range(n_boot):
        idx = rng.integers(0, n_items, n_items)
        rb = metrics.dawid_skene_em(mat[idx])
        boot_sens[b] = rb["sensitivity"]
        boot_spec[b] = rb["specificity"]
        boot_prev[b] = rb["prevalence"]

    rows = []
    p_lo, p_hi = np.percentile(boot_prev, [2.5, 97.5])
    for j, col in enumerate(df.columns):
        slo, shi = np.percentile(boot_sens[:, j], [2.5, 97.5])
        plo, phi = np.percentile(boot_spec[:, j], [2.5, 97.5])
        s = float(point["sensitivity"][j])
        sp = float(point["specificity"][j])
        rows.append({
            "panel": panel_name,
            "rater": col,
            "n_obs": int(df[col].notna().sum()),
            "raw_pass": f"{float(df[col].mean()):.1%}",
            "est_prev": f"{point['prevalence']:.3f} {fmt_ci(p_lo, p_hi)}",
            "sensitivity": f"{s:.3f}",
            "sens_95ci": fmt_ci(slo, shi),
            "specificity": f"{sp:.3f}",
            "spec_95ci": fmt_ci(plo, phi),
            "_sens": s, "_slo": float(slo), "_shi": float(shi),
            "_spec": sp, "_plo": float(plo), "_phi": float(phi),
        })
    return pd.DataFrame(rows), float(point["prevalence"])


def _pick_first_present(df: pd.DataFrame, candidates: list[str]) -> str | None:
    for c in candidates:
        if c in df.columns:
            return c
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", default="batch1")
    ap.add_argument("--n-boot", type=int, default=400)
    a = ap.parse_args()

    ai = labels.load_ai(a.batch)
    human = labels.load_human(a.batch) if (labels.paths.HUMAN_LABELS / a.batch).exists() else pd.DataFrame()

    # Select canonical representative per model family (prefers locked untuned_baseline ladder)
    prod_col = _pick_first_present(ai, ["production__prod__run1"])
    g25_col = _pick_first_present(ai, [
        "gemini-2.5-flash__untuned_baseline__t1.0__run1",
        "gemini-2.5-flash__calibrated_gt__t1.0__run1",
    ])
    g35_col = _pick_first_present(ai, [
        "gemini-3.5-flash__untuned_baseline__t1.0_med__run1",
        "gemini-3.5-flash__calibrated_gt__t1.0_med__run1",
        "gemini-3.5-flash__conceptual__t1.0_med__run1",
    ])
    g4_col = _pick_first_present(ai, [
        "gemini-4-neon__untuned_baseline__t1.0_low__run1",
        "gemini-4-neon__untuned_baseline__t1.0_high__run1",
        "gemini-4-neon__untuned_baseline__run1",
        "gemini-4-neon__calibrated_gt__t1.0_low__run1",
        "gemini-4-neon__calibrated_gt__t1.0_high__run1",
    ])
    haiku_col = _pick_first_present(ai, ["ext-haiku-4.5__n2_audit__run1"])
    gpt_col = _pick_first_present(ai, ["ext-gpt-5-nano__n2_audit__run1"])

    ai_panel_cols = [c for c in [prod_col, g25_col, g35_col, g4_col, haiku_col, gpt_col] if c]
    all_frames = []

    if len(ai_panel_cols) >= 3:
        df_ai = ai[ai_panel_cols].dropna(how="all")
        res_ai, prev_ai = _fit_panel_with_ci("label_free_ai", df_ai, n_boot=a.n_boot)
        all_frames.append(res_ai)

        # Sensitivity check dropping one family if >4 AI graders (checks conditional-independence fragility)
        if len(ai_panel_cols) >= 4 and g25_col in ai_panel_cols:
            sub_cols = [c for c in ai_panel_cols if c != g25_col]
            res_sub, _ = _fit_panel_with_ci("label_free_no_2.5", ai[sub_cols].dropna(how="all"), n_boot=a.n_boot)
            all_frames.append(res_sub)

    if not human.empty and human.shape[1] >= 2 and len(ai_panel_cols) >= 2:
        combined_cols = list(human.columns) + [c for c in [prod_col, g25_col, g35_col, g4_col, haiku_col] if c]
        df_h = pd.concat([human, ai], axis=1)[combined_cols].dropna(how="all")
        res_h, prev_h = _fit_panel_with_ci("human_plus_ai", df_h, n_boot=a.n_boot)
        all_frames.append(res_h)

    if not all_frames:
        raise SystemExit(f"Insufficient panels to fit Dawid-Skene for {a.batch}")

    full = pd.concat(all_frames, ignore_index=True)
    disp = full.drop(columns=["_sens", "_slo", "_shi", "_spec", "_plo", "_phi"])
    print(f"=== RQ0c Dawid-Skene Latent-Class Estimates ({a.batch}) ===")
    print(disp.to_string(index=False))

    save_table(
        disp,
        f"dawid_skene_{a.batch}",
        f"Dawid-Skene Latent Sensitivity and Specificity ({a.batch})",
        "EM estimates with Jeffreys (0.5) Laplace smoothing and 400 bootstrap resamples. Label-free AI panel violates conditional independence where prompts/models overlap; compare directly against human_plus_ai on batch1.",
        label=f"tab:ds_{a.batch}",
    )

    # Plot sensitivity vs specificity when grounded panel (or label-free panel) exists
    from matplotlib.lines import Line2D

    plot_panel = "human_plus_ai" if "human_plus_ai" in full["panel"].values else "label_free_ai"
    sub = full[full["panel"] == plot_panel].copy()
    w, h_fig = setup_ieee_plot(two_col=False, height=2.65)
    fig, ax = plt.subplots(figsize=(w, h_fig))

    display_names = {
        "production__prod__run1": "Production",
        "gemini-2.5-flash__untuned_baseline__t1.0__run1": "Gemini 2.5 Flash",
        "gemini-3.5-flash__untuned_baseline__t1.0_med__run1": "Gemini 3.5 Flash",
        "gemini-4-neon__untuned_baseline__t1.0_low__run1": "Gemini 4 Neon",
        "gemini-4-neon__untuned_baseline__t1.0_high__run1": "Gemini 4 Neon (High)",
        "gemini-3.5-flash__calibrated_gt__t1.0_med__run1": "Gemini 3.5 Flash Cal.",
        "gemini-4-neon__calibrated_gt__t1.0_low__run1": "Gemini 4 Neon Cal.",
        "ext-haiku-4.5__n2_audit__run1": "Haiku 4.5",
        "r1": "Rater 1",
        "r2": "Rater 2",
        "r3": "Rater 3",
    }

    pts = []
    has_humans = False
    has_ext = False
    for _, r in sub.reset_index(drop=True).iterrows():
        is_human = r["rater"] in ("r1", "r2", "r3")
        is_prod = "production" in r["rater"]
        is_ext = r["rater"].startswith("ext-")
        has_humans = has_humans or is_human
        has_ext = has_ext or is_ext
        col = PALETTE[2] if is_human else (PALETTE[1] if is_prod else (PALETTE[3] if is_ext else PALETTE[0]))
        marker = "^" if is_human else ("s" if is_prod else ("D" if is_ext else "o"))
        x_val = float(1.0 - r["_spec"])
        y_val = float(r["_sens"])
        ax.errorbar(
            x_val, y_val,
            xerr=[[max(0.0, x_val - (1.0 - r["_phi"]))], [max(0.0, (1.0 - r["_plo"]) - x_val)]],
            yerr=[[max(0.0, y_val - r["_slo"])], [max(0.0, r["_shi"] - y_val)]],
            fmt="none", ecolor=col, alpha=0.42, capsize=2.2, elinewidth=0.85, zorder=2,
        )
        ax.plot(
            x_val, y_val, marker=marker, color=col, markersize=6.0,
            markeredgecolor="white", markeredgewidth=0.6, linestyle="none", zorder=4,
        )
        short = display_names.get(r["rater"], r["rater"].replace("__run1", "").replace("gemini-", "Gemini "))
        pts.append({"name": short, "x": x_val, "y": y_val})

    # Merge exact/near-identical coordinates so tied models share one clean callout
    merged = []
    for p in pts:
        match = next(
            (g for g in merged if abs(g["x"] - p["x"]) < 1e-3 and abs(g["y"] - p["y"]) < 1e-3),
            None,
        )
        if match is not None:
            match["names"].append(p["name"])
        else:
            merged.append({"x": p["x"], "y": p["y"], "names": [p["name"]]})

    if a.batch == "batch100":
        ax.set_xlim(-0.02, 0.45)
        ax.set_ylim(0.64, 1.09)
        data_pos = {
            "Gemini 3.5 Flash &\nGemini 4 Neon (tied)": (-0.012, 1.045),
            "Production": (0.172, 1.045),
            "Rater 1": (0.320, 1.035),
            "Gemini 2.5 Flash": (-0.008, 0.715),
            "Rater 2": (0.340, 0.905),
            "Rater 3": (0.180, 0.700),
        }
    elif a.batch == "batch_all":
        ax.set_xlim(-0.01, 0.28)
        ax.set_ylim(0.74, 1.04)
        data_pos = {
            "Gemini 3.5 Flash": (0.100, 0.995),
            "Gemini 4 Neon": (0.110, 0.945),
            "Gemini 2.5 Flash": (0.120, 0.890),
            "Production": (0.035, 0.820),
        }
    elif a.batch == "batch1":
        ax.set_xlim(-0.02, 0.56)
        ax.set_ylim(0.42, 1.11)
        data_pos = {
            "Gemini 3.5 Flash": (-0.014, 1.065),
            "Gemini 4 Neon": (0.145, 1.065),
            "Gemini 2.5 Flash": (0.175, 0.995),
            "Rater 1": (0.375, 1.048),
            "Rater 2": (0.310, 0.835),
            "Production": (0.185, 0.755),
            "Haiku 4.5": (0.095, 0.690),
            "Rater 3": (0.115, 0.560),
        }
    else:
        max_x = max([max(g["x"], 1.0 - float(sub.loc[sub.index[i], "_plo"])) for i, g in enumerate(merged[:len(sub)])], default=0.45)
        min_y = min([min(g["y"], float(sub.loc[sub.index[i], "_slo"])) for i, g in enumerate(merged[:len(sub)])], default=0.55)
        ax.set_xlim(-0.02, min(0.56, max(0.45, max_x + 0.04)))
        ax.set_ylim(max(0.40, min_y - 0.04), 1.09)
        data_pos = {}

    offset_fallback = {
        "Gemini 3.5 Flash": (-18, 18),
        "Gemini 4 Neon": (-22, -26),
        "Gemini 2.5 Flash": (18, -16),
        "Production": (18, 8),
        "Rater 1": (16, 8),
        "Rater 2": (16, 6),
        "Rater 3": (18, -14),
        "Haiku 4.5": (18, -14),
    }

    pill_bbox = {"boxstyle": "round,pad=0.16", "facecolor": "white", "edgecolor": "#cccccc", "lw": 0.45, "alpha": 0.90}
    arrow_kw = {"arrowstyle": "->", "color": "#333333", "lw": 0.80, "shrinkA": 1, "shrinkB": 4.5}

    for g in merged:
        if len(g["names"]) == 2 and set(g["names"]) == {"Gemini 3.5 Flash", "Gemini 4 Neon"}:
            lbl = "Gemini 3.5 Flash &\nGemini 4 Neon (tied)"
        else:
            lbl = "\n".join(g["names"])
        if lbl in data_pos:
            tx, ty = data_pos[lbl]
            ha = "center" if (a.batch == "batch100" and lbl == "Rater 3") else "left"
            ax.annotate(
                lbl, (g["x"], g["y"]), xytext=(tx, ty), textcoords="data",
                ha=ha, va="center", fontsize=5.8, bbox=pill_bbox, arrowprops=arrow_kw, zorder=5,
            )
        else:
            dx, dy = offset_fallback.get(g["names"][0], (14, -8))
            ax.annotate(
                lbl, (g["x"], g["y"]), xytext=(dx, dy), textcoords="offset points",
                ha="left", va="center", fontsize=5.8, bbox=pill_bbox, arrowprops=arrow_kw, zorder=5,
            )

    legend_handles = []
    if has_humans:
        legend_handles.append(Line2D([0], [0], marker="^", color="w", markerfacecolor=PALETTE[2], markersize=5.5, label="Human raters"))
    legend_handles.append(Line2D([0], [0], marker="s", color="w", markerfacecolor=PALETTE[1], markersize=5.5, label="Production"))
    legend_handles.append(Line2D([0], [0], marker="o", color="w", markerfacecolor=PALETTE[0], markersize=5.5, label="Gemini (meaning-first)"))
    if has_ext:
        legend_handles.append(Line2D([0], [0], marker="D", color="w", markerfacecolor=PALETTE[3], markersize=5.0, label="External (Haiku 4.5)"))
    ax.legend(handles=legend_handles, loc="lower right", fontsize=5.6, frameon=True)

    ax.set_xlabel("False Positive Rate (1 $-$ Latent Specificity)")
    ax.set_ylabel("True Positive Rate (Latent Sensitivity)")
    if a.batch == "batch100":
        ax.set_title("Dawid-Skene Latent ROC (n=100, Human + AI)")
    elif a.batch == "batch_all":
        ax.set_title("Dawid-Skene Latent ROC (N=2,089, Label-Free AI)")
    elif a.batch == "batch1":
        ax.set_title("Dawid-Skene Latent ROC (n=50 dev, Human + AI)")
    else:
        ax.set_title(f"Dawid-Skene Latent ROC ({a.batch}: {plot_panel.replace('_', ' ')})")
    save_figure(fig, f"fig_dawid_skene_{a.batch}")


if __name__ == "__main__":
    main()
