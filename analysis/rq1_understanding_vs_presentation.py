"""RQ2: Understanding vs. presentation (perturbations, RATE causal ATE, K-step chains).

  uv run python analysis/rq1_understanding_vs_presentation.py --batch batch1

Automatically analyzes whichever of the following exist:
  1. Deterministic surface perturbations: data/labels/ai/<batch>__perturb_<kind>/
  2. RATE double-rewrites (Reber et al. 2025): data/labels/ai/<batch>__rate_<attr>_{rw1,rw2}/
  3. K-step iterative chains: data/labels/ai/<batch>__chain_<dir>_<ctx>_step<k>/
If API labels for these variants are not yet present, prints status of staged offline samples
and exact commands to run once the API returns.
"""
import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from common import PALETTE, fmt_ci, pretty_batch_title, pretty_run_name, reference, save_figure, save_table, setup_ieee_plot  # noqa: E402
from grader_audit import labels, metrics, paths  # noqa: E402


def _analyze_perturbations(batch: str):
    base_ai = labels.load_ai(batch)
    if base_ai.empty:
        return False
    p_dirs = sorted(paths.AI_LABELS.glob(f"{batch}__perturb_*"))
    if not p_dirs:
        return False

    rows = []
    for pdir in p_dirs:
        kind = pdir.name.split("__perturb_")[-1]
        pai = labels.load_ai(pdir.name)
        meta = labels.load_sample_meta(pdir.name)
        changed_ids = meta.index[meta["changed"].astype(bool)] if (not meta.empty and "changed" in meta.columns) else None
        for col in pai.columns:
            if col not in base_ai.columns:
                continue
            d = pd.concat([base_ai[col].rename("orig"), pai[col].rename("pert")], axis=1, join="inner").dropna()
            if d.empty:
                continue
            flips = (d["orig"] != d["pert"]).sum()
            c_to_i = ((d["orig"] == 1) & (d["pert"] == 0)).sum()
            i_to_c = ((d["orig"] == 0) & (d["pert"] == 1)).sum()
            lo, hi = metrics.wilson_ci(int(flips), len(d))
            ch_flip = float("nan")
            if changed_ids is not None:
                dc = d.loc[d.index.intersection(changed_ids)]
                if not dc.empty:
                    ch_flip = (dc["orig"] != dc["pert"]).mean()
            rows.append({
                "perturbation": kind,
                "grader": col.replace("__run1", ""),
                "n": len(d),
                "flip_rate": f"{flips / len(d):.1%}",
                "flip_95ci": fmt_ci(lo, hi),
                "changed_only_flip": "-" if ch_flip != ch_flip else f"{ch_flip:.1%}",
                "C->I": int(c_to_i),
                "I->C": int(i_to_c),
                "delta_pass": f"{(d['pert'].mean() - d['orig'].mean()):+.1%}",
                "_flip_num": flips / len(d),
            })
    if not rows:
        return False
    df = pd.DataFrame(rows)
    print("\n=== Perturbation Flip Rates ===")
    print(df.drop(columns=["_flip_num"]).to_string(index=False))
    save_table(df.drop(columns=["_flip_num"]), f"perturbations_{batch}",
               f"Surface Perturbation Sensitivity ({batch})",
               "Flip rate between original and perturbed answer under identical model+prompt.",
               label=f"tab:perturb_{batch}")

    cfgs = labels.load_run_configs(batch)
    w, h_fig = setup_ieee_plot(two_col=False, height=2.55)
    fig, ax = plt.subplots(figsize=(w, h_fig))
    piv = df.pivot(index="perturbation", columns="grader", values="_flip_num").fillna(0)
    pert_map = {
        "grammar_noise": "Grammar noise",
        "no_punct_lower": "No punct. / lower",
        "typos_high": "High typos",
        "typos_low": "Low typos",
        "uk_us": "UK/US spelling",
    }
    piv.index = [pert_map.get(str(idx), str(idx)) for idx in piv.index]
    piv.columns = [pretty_run_name(f"{c}__run1", cfgs.get(f"{c}__run1"), short=False) for c in piv.columns]
    piv.plot(kind="bar", ax=ax, color=PALETTE[:piv.shape[1]])
    max_y = max(0.05, float(piv.max().max()))
    ax.set_ylim(0.0, max_y * 1.48)
    ax.set_ylabel("Verdict flip rate")
    ax.set_xlabel("")
    b_lbl = "n=250" if batch == "batch2" else pretty_batch_title(batch)
    ax.set_title(f"Verdict Flips Under Surface Perturbations ({b_lbl})")
    plt.xticks(rotation=22, ha="right")
    ax.legend(fontsize=6.2, frameon=True, loc="upper right")
    save_figure(fig, f"fig_perturbations_{batch}")
    return True


def _analyze_rate(batch: str):
    base_ai = labels.load_ai(batch)
    human = labels.load_human(batch)
    rw1_dirs = sorted(paths.AI_LABELS.glob(f"{batch}__rate_*_rw1"))
    if not rw1_dirs or base_ai.empty:
        return False

    rows = []
    for d1 in rw1_dirs:
        attr = re.search(r"__rate_(.+)_rw1$", d1.name).group(1)
        d2_name = f"{batch}__rate_{attr}_rw2"
        if not (paths.AI_LABELS / d2_name).exists():
            continue
        ai1 = labels.load_ai(d1.name)
        ai2 = labels.load_ai(d2_name)
        # Heuristic original attribute W: for polish -> word_count >= median or clean; for contradiction -> 0 (not injected)
        meta = labels.load_sample_meta(batch)
        if attr == "contradiction":
            w_orig = pd.Series(0, index=base_ai.index)
        elif not meta.empty and "word_count" in meta.columns:
            w_orig = (meta["word_count"] >= meta["word_count"].median()).astype(int)
        else:
            w_orig = pd.Series(0, index=base_ai.index)

        for col in ai1.columns:
            if col not in base_ai.columns or col not in ai2.columns:
                continue
            df_j = pd.concat([base_ai[col].rename("y0"), ai1[col].rename("y1"),
                              ai2[col].rename("y2"), w_orig.rename("w")], axis=1, join="inner").dropna()
            if df_j.empty:
                continue
            est = metrics.rate_estimates(df_j["y0"], df_j["y1"], df_j["y2"], df_j["w"])
            for k_name in ("naive", "single_rewrite", "rate_att", "rate_atu", "rate_ate"):
                v = est[k_name]
                rows.append({
                    "attr": attr, "grader": col.replace("__run1", ""), "estimator": k_name,
                    "n": len(df_j), "estimate": f"{v['estimate']:+.3f}",
                    "ci_95": fmt_ci(v["ci_low"], v["ci_high"]),
                    "_est": v["estimate"], "_lo": v["ci_low"], "_hi": v["ci_high"],
                })
    if not rows:
        return False
    out_raw = pd.DataFrame(rows)
    out = out_raw.drop(columns=["_est", "_lo", "_hi"])
    print("\n=== RATE Causal Attribute Sensitivity (Reber et al. 2025) ===")
    print(out.to_string(index=False))
    save_table(out, f"rate_{batch}", f"RATE Causal Estimates ({batch})",
               "Double-rewrite ATE/ATT/ATU vs. naive and single-rewrite baselines.",
               label=f"tab:rate_{batch}")

    # Plot Naive vs Single-Rewrite vs RATE ATE across attr x grader
    sub_p = out_raw[out_raw["estimator"].isin(["naive", "single_rewrite", "rate_ate"])].copy()
    if not sub_p.empty:
        def _clean_lbl(r):
            a_lbl = {"contradiction": "Contrad.", "polish": "Polish", "verbosity": "Verbosity"}.get(
                str(r["attr"]).lower(), str(r["attr"]).capitalize()
            )
            g = str(r["grader"])
            m_lbl = "3.5 Flash" if "3.5-flash" in g else ("4 Neon" if "4-neon" in g else g.split("__")[0])
            return f"{a_lbl}\n{m_lbl}"

        sub_p["label"] = sub_p.apply(_clean_lbl, axis=1)
        labels_u = list(dict.fromkeys(sub_p["label"]))
        ests = ["naive", "single_rewrite", "rate_ate"]
        est_labels = {
            "naive": "Observational (naive)",
            "single_rewrite": "Single rewrite",
            "rate_ate": "RATE causal ATE",
        }
        w, h_fig = setup_ieee_plot(two_col=False, height=2.35)
        fig, ax = plt.subplots(figsize=(w, h_fig))
        x = np.arange(len(labels_u))
        width = 0.25
        for idx, est_name in enumerate(ests):
            s = sub_p[sub_p["estimator"] == est_name].set_index("label").reindex(labels_u)
            y = np.nan_to_num(s["_est"].values, nan=0.0)
            lo_vals = np.where(np.isnan(s["_lo"].values), y, s["_lo"].values)
            hi_vals = np.where(np.isnan(s["_hi"].values), y, s["_hi"].values)
            err_lo = np.maximum(0, y - lo_vals)
            err_hi = np.maximum(0, hi_vals - y)
            ax.bar(x + (idx - 1) * width, y, width=width, yerr=[err_lo, err_hi], capsize=2,
                   color=PALETTE[idx], label=est_labels[est_name], alpha=0.9)
        ax.axhline(0.0, color="black", linewidth=0.7, linestyle="--")
        ax.set_xticks(x)
        ax.set_xticklabels(labels_u, rotation=0, ha="center", fontsize=6.2)
        ax.set_ylabel("Estimated $\\Delta$ pass rate")
        title_str = (
            "RATE Causal vs. Naive Estimates (n=250)" if batch == "batch2"
            else ("RATE Causal vs. Naive Estimates (n=50)" if batch == "batch1"
                  else f"RATE Causal vs. Naive Estimates ({batch})")
        )
        ax.set_title(title_str)
        ymin, ymax = ax.get_ylim()
        ax.set_ylim(ymin - 0.04, ymax + 0.04)
        ax.legend(fontsize=6.2, frameon=True, loc="lower right")
        save_figure(fig, f"fig_rate_{batch}")
    return True


def _analyze_chains(batch: str):
    base_ai = labels.load_ai(batch)
    c_dirs = sorted(paths.AI_LABELS.glob(f"{batch}__chain_*_step*"))
    if not c_dirs or base_ai.empty:
        return False

    try:
        ref, _ = reference(batch)
    except SystemExit:
        ref = None

    grouped = defaultdict(dict)
    for d in c_dirs:
        m = re.match(rf"^{re.escape(batch)}__chain_(.+)_step(\d+)$", d.name)
        if m:
            grouped[m.group(1)][int(m.group(2))] = labels.load_ai(d.name)

    rows = []
    agree_rows = []
    for chain_key, step_map in sorted(grouped.items()):
        steps = sorted(step_map)
        common_cols = [c for c in base_ai.columns if all(c in step_map[s].columns for s in steps)]
        if not common_cols:
            continue
        # Per-step inter-grader agreement
        for s in [0] + steps:
            mat_df = base_ai[common_cols] if s == 0 else step_map[s][common_cols]
            mat_clean = mat_df.dropna()
            if len(common_cols) >= 2 and not mat_clean.empty:
                fk = metrics.fleiss_kappa(mat_clean.values)
                ka = metrics.krippendorff_alpha_nominal(mat_clean.T.values)
            else:
                fk, ka = float("nan"), float("nan")
            agree_rows.append({"chain": chain_key, "step": s, "fleiss_kappa": fk, "krippendorff_alpha": ka})

        for col in common_cols:
            # step 0 = original
            acc0 = float((base_ai[col].reindex(ref.index) == ref).mean()) if ref is not None else float("nan")
            rows.append({
                "chain": chain_key, "grader": col.replace("__run1", ""), "step": 0,
                "pass_rate": float(base_ai[col].mean()), "flip_from_0": 0.0, "acc_vs_human": acc0,
            })
            for s in steps:
                joined = pd.concat([base_ai[col].rename("s0"), step_map[s][col].rename("sk")], axis=1, join="inner").dropna()
                acck = float((step_map[s][col].reindex(ref.index) == ref).mean()) if ref is not None else float("nan")
                rows.append({
                    "chain": chain_key, "grader": col.replace("__run1", ""), "step": s,
                    "pass_rate": float(joined["sk"].mean()),
                    "flip_from_0": float((joined["s0"] != joined["sk"]).mean()),
                    "acc_vs_human": acck,
                })
    if not rows:
        return False
    df = pd.DataFrame(rows)
    adf = pd.DataFrame(agree_rows)
    print("\n=== K-Step Iterative Rewrite Trajectories ===")
    print(df.to_string(index=False))
    if not adf.empty:
        print("\n=== Inter-Grader Agreement Across Rewrite Steps ===")
        print(adf.to_string(index=False))
    save_table(df, f"chain_trajectories_{batch}", f"Iterative Rewrite Trajectories ({batch})",
               "Pass rate, cumulative flip rate from step 0, and accuracy vs human reference.",
               label=f"tab:chain_{batch}")

    from matplotlib.lines import Line2D

    chain_labels = {
        "degrade_concept_answer_question_ref": "Degrade concept (A+Q+Ref)",
        "degrade_style_answer_only": "Degrade style (A only)",
        "enhance_style_answer_only": "Enhance style (A only)",
        "enhance_style_answer_question_ref": "Enhance style (A+Q+Ref)",
    }
    prompt_styles = {
        "untuned_baseline": ("-", "Meaning-first"),
        "conceptual": ("--", "Conceptual"),
        "standard": (":", "Standard rubric"),
    }
    chain_keys = sorted(df["chain"].unique())
    chain_colors = {ch: PALETTE[i % len(PALETTE)] for i, ch in enumerate(chain_keys)}

    w, h_fig = setup_ieee_plot(two_col=True, height=3.0)
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(w, h_fig))
    fig.subplots_adjust(wspace=0.36, top=0.90, bottom=0.32, left=0.08, right=0.98)
    for (ch, gr), sub in df.groupby(["chain", "grader"]):
        sub = sub.sort_values("step")
        prm_key = gr.split("__")[1] if "__" in gr else gr
        ls, _ = prompt_styles.get(prm_key, ("-.", prm_key))
        c = chain_colors[ch]
        ax1.plot(sub["step"], sub["pass_rate"], linestyle=ls, marker="o", markersize=2.6, linewidth=1.3, color=c)
        ax2.plot(sub["step"], sub["flip_from_0"], linestyle=ls, marker="s", markersize=2.6, linewidth=1.3, color=c)
    for ch, sub in adf.groupby("chain"):
        sub = sub.sort_values("step")
        ax3.plot(sub["step"], sub["krippendorff_alpha"], marker="^", markersize=3.2, linewidth=1.4, color=chain_colors[ch])
    ax1.set_xlabel("Rewrite step $k$")
    ax1.set_ylabel("Pass rate")
    ax1.set_title("Pass-Rate Drift")
    ax2.set_xlabel("Rewrite step $k$")
    ax2.set_ylabel("Flip rate vs. step 0")
    ax2.set_title("Cumulative Flips")
    ax3.set_xlabel("Rewrite step $k$")
    ax3.set_ylabel("Krippendorff's $\\alpha$")
    ax3.set_title("Inter-Grader Agreement")

    legend_handles = [
        Line2D([0], [0], color=chain_colors[ch], lw=1.6, marker="o", markersize=3, label=chain_labels.get(ch, ch))
        for ch in chain_keys
    ] + [
        Line2D([0], [0], color="#333333", lw=1.3, linestyle=ls, label=f"Prompt: {plbl}")
        for ls, plbl in prompt_styles.values()
    ]
    fig.legend(handles=legend_handles, loc="lower center", bbox_to_anchor=(0.53, 0.01),
               ncol=4, fontsize=6.4, frameon=True)
    save_figure(fig, f"fig_chain_trajectories_{batch}", tight=False)
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", default="batch1")
    a = ap.parse_args()

    got_p = _analyze_perturbations(a.batch)
    got_r = _analyze_rate(a.batch)
    got_c = _analyze_chains(a.batch)

    if not (got_p or got_r or got_c):
        staged = sorted(p.name.replace("_items.csv", "") for p in paths.SAMPLES_PUBLIC.glob(f"{a.batch}__*_items.csv"))
        print(f"No API-graded perturbation, RATE, or chain labels found yet for '{a.batch}'.")
        print(f"Offline staged variant samples ready to grade ({len(staged)}):")
        for s in staged:
            print(f"  - {s}")
        print("\nOnce the Vertex Gemini API works, run:")
        print(f"  uv run python scripts/run_experiment_grid.py --suite perturbations --batch {a.batch}")
        print(f"  uv run python scripts/generate_rewrites.py --mode rate --batch {a.batch} --attr polish")
        print(f"  uv run python scripts/run_experiment_grid.py --suite rate --batch {a.batch} --attr polish")


if __name__ == "__main__":
    main()
