"""RQ3: Cost-Accuracy Pareto Frontier & Sequential / Hybrid Routing Architectures.

  uv run python analysis/rq3_routing_cascade.py --batch batch1
  uv run python analysis/rq3_routing_cascade.py --batch batch1 --strong-model gemini-4-neon__untuned_baseline__run1

Evaluates single models and hybrid cascades (disagreement cascade, cheap 3-vote majority,
score-margin routing, rule-based complexity triage, and LLM triage when available)
against the human reference, plotting relative cost vs. Cohen's kappa / accuracy.
"""
import argparse
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from common import PALETTE, fmt_ci, place_annotations_clean, pretty_batch_title, pretty_run_name, reference, save_figure, save_table, setup_ieee_plot  # noqa: E402
from grader_audit import labels, metrics, paths  # noqa: E402


def _clean_strategy_label(s: str, cfgs: dict) -> str:
    if "__" in s:
        return pretty_run_name(f"{s}__run1", cfgs.get(f"{s}__run1"), short=True)
    return (
        s.replace("gemini-4-neon__untuned_baseline__t1.0_low", "4 Neon (Low)")
        .replace("gemini-4-neon", "4 Neon")
        .replace("gemini-2.5-flash", "2.5")
        .replace("3vote_maj(prod+2.5+3.5)", "3-vote majority")
        .replace("llm_triage_2tier(2.5)", "LLM triage (2-tier)")
        .replace("llm_triage_3tier(2.5)", "LLM triage (3-tier)")
        .replace("disagree(2.5+3.5->4 Neon)", "2.5 != 3.5 -> 4 Neon")
        .replace("disagree(prod+3.5->4 Neon)", "Prod != 3.5 -> 4 Neon")
        .replace("margin(2.5(untu),t=0.25)", "Margin 2.5 (<0.25)")
        .replace("margin(2.5(cali),t=0.25)", "Margin 2.5 Cal. (<0.25)")
        .replace("margin(3.5-flash(untu),t=0.25)", "Margin 3.5 (<0.25)")
        .replace("rule_triage(explain|11-25w)", "Rule triage")
    )


def _load_costs() -> dict:
    p = paths.CONFIGS / "model_costs.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"models": {}, "thinking_multiplier": {}}


def _unit_cost(run_name: str, cfgs: dict, cost_tbl: dict) -> float:
    cfg = cfgs.get(run_name, {})
    mdl = cfg.get("model", run_name.split("__")[0])
    base = cost_tbl.get("models", {}).get(mdl, {}).get("relative_cost", 1.0)
    thk = cfg.get("thinking_level")
    mult = cost_tbl.get("thinking_multiplier", {}).get("null" if thk is None else str(thk).upper(), 1.0)
    return float(base) * float(mult)


def _eval_strategy(name: str, strategy_type: str, y_true: pd.Series, y_pred: pd.Series,
                   rel_cost: float, esc_rate: float) -> dict:
    d = pd.concat([y_true.rename("h"), y_pred.rename("p")], axis=1, join="inner").dropna()
    h, p = d["h"].values, d["p"].values
    prf = metrics.precision_recall_f1(h, p)
    k = metrics.cohen_kappa(h, p)
    lo, hi = metrics.bootstrap_ci(metrics.cohen_kappa, h, p)
    c = metrics.confusion(h, p)
    return {
        "strategy": name,
        "type": strategy_type,
        "n": len(d),
        "esc_rate": f"{esc_rate:.1%}",
        "rel_cost": round(rel_cost, 2),
        "accuracy": f"{prf['accuracy']:.1%}",
        "kappa": f"{k:.2f}",
        "kappa_95ci": fmt_ci(lo, hi),
        "FP": c["fp"],
        "FN": c["fn"],
        "_acc_num": prf["accuracy"],
        "_k_num": k,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", default="batch1")
    ap.add_argument("--strong-model", default=None)
    ap.add_argument("--clean-only", action="store_true")
    ap.add_argument("--reference-run", default=None)
    ap.add_argument("--human-ref", default="auto")
    a = ap.parse_args()

    ref, desc = reference(a.batch, reference_run=a.reference_run, human_mode=a.human_ref)
    ai = labels.load_ai(a.batch)
    scores = labels.load_ai_scores(a.batch)
    meta = labels.load_sample_meta(a.batch)
    cfgs = labels.load_run_configs(a.batch)
    triage_dict = labels.load_triage(a.batch)
    cost_tbl = _load_costs()

    if a.clean_only and not meta.empty and "is_non_attempt" in meta.columns:
        keep = meta.index[~meta["is_non_attempt"].astype(bool)]
        ref = ref.loc[ref.index.intersection(keep)]
        ai = ai.loc[ai.index.intersection(keep)]

    # Pick strong model
    preferred = [
        a.strong_model,
        "gemini-4-neon__calibrated_gt__t1.0_low__run1",
        "gemini-4-neon__calibrated_gt__t1.0_high__run1",
        "gemini-4-neon__untuned_baseline__t1.0_low__run1",
        "gemini-4-neon__untuned_baseline__t1.0_high__run1",
        "gemini-4-neon__untuned_baseline__run1",
        "ext-haiku-4.5__n2_audit__run1",
        "gemini-3.5-flash__untuned_baseline__t1.0_med__run1",
        "gemini-3.5-flash__conceptual__run1",
    ]
    strong = next((m for m in preferred if m and m in ai.columns), ai.columns[0])
    strong_is_proxy = "gemini-4-neon" not in strong
    strong_cost = _unit_cost(strong, cfgs, cost_tbl)

    print(f"=== RQ3 Routing & Cost-Accuracy Pareto ({a.batch}) ===")
    print(f"Reference: {desc} (n={len(ref)})")
    print(f"Strong escalation target: {strong} (rel_cost={strong_cost:.2f})"
          + (" [PROXY until gemini-4-neon runs finish]" if strong_is_proxy else ""))

    def _pick(cands):
        return next((c for c in cands if c in ai.columns and c != strong), None)

    c_35 = _pick([
        "gemini-3.5-flash__untuned_baseline__t1.0_med__run1",
        "gemini-3.5-flash__calibrated_gt__t1.0_med__run1",
        "gemini-3.5-flash__conceptual__t1.0_med__run1",
        "gemini-3.5-flash__conceptual__run1",
    ])
    c_25 = _pick([
        "gemini-2.5-flash__untuned_baseline__t1.0__run1",
        "gemini-2.5-flash__calibrated_gt__t1.0__run1",
        "gemini-2.5-flash__conceptual__t1.0__run1",
        "gemini-2.5-flash__standard__run1",
    ])
    c_prod = _pick(["production__prod__run1"])

    rows = []
    # 1. Single-model baselines (skip multi-agent partial runs with missing items in Pareto scatter)
    for col in ai.columns:
        if cfgs.get(col, {}).get("multi_agent"):
            continue
        c = _unit_cost(col, cfgs, cost_tbl)
        rows.append(_eval_strategy(col.replace("__run1", ""), "single", ref, ai[col], c, 0.0))

    # 2. Disagreement cascades
    if c_35 and c_25:
        agree = ai[c_35] == ai[c_25]
        esc = float((~agree).mean())
        pred_cascade = ai[c_35].where(agree, ai[strong])
        cost_cascade = _unit_cost(c_25, cfgs, cost_tbl) + _unit_cost(c_35, cfgs, cost_tbl) + esc * strong_cost
        rows.append(_eval_strategy(f"disagree(2.5+3.5->{strong.split('__')[0]})", "cascade", ref, pred_cascade, cost_cascade, esc))
    if c_prod and c_35:
        agree_p = ai[c_prod] == ai[c_35]
        esc_p = float((~agree_p).mean())
        pred_cp = ai[c_prod].where(agree_p, ai[strong])
        cost_cp = _unit_cost(c_prod, cfgs, cost_tbl) + _unit_cost(c_35, cfgs, cost_tbl) + esc_p * strong_cost
        rows.append(_eval_strategy(f"disagree(prod+3.5->{strong.split('__')[0]})", "cascade", ref, pred_cp, cost_cp, esc_p))

    cheap_fast = c_35 or c_25 or [c for c in ai.columns if c != strong][0]
    if c_35 and c_25 and c_prod:
        votes3 = ai[[c_25, c_35, c_prod]].sum(axis=1)
        maj3 = (votes3 >= 2).astype(int)
        cost3 = _unit_cost(c_25, cfgs, cost_tbl) + _unit_cost(c_35, cfgs, cost_tbl) + _unit_cost(c_prod, cfgs, cost_tbl)
        rows.append(_eval_strategy("3vote_maj(prod+2.5+3.5)", "cheap_vote", ref, maj3, cost3, 0.0))

    # 3. Score-margin cascades (only escalate FROM fast tier-1/2 models TO strong)
    for scol in scores.columns:
        if scol not in ai.columns or scol == strong or "gemini-4-neon" in scol or scol.startswith("ext-"):
            continue
        sc = scores[scol].reindex(ai.index)
        base_c = _unit_cost(scol, cfgs, cost_tbl)
        parts = scol.split("__")
        stag = f"{parts[0]}({parts[1][:4]})" if len(parts) > 1 else parts[0]
        for tau in (0.15, 0.25, 0.35):
            uncertain = (sc - 0.5).abs() < tau
            esc = float(uncertain.mean())
            pred_m = ai[scol].where(~uncertain, ai[strong])
            rows.append(_eval_strategy(
                f"margin({stag},t={tau})", "margin_cascade",
                ref, pred_m, base_c + esc * strong_cost, esc,
            ))

    # 4. Rule-based complexity triage
    if not meta.empty and {"question_type", "word_count"}.issubset(meta.columns):
        m_sub = meta.reindex(ai.index)
        hard_mask = (m_sub["question_type"] == "explain") | ((m_sub["word_count"] >= 11) & (m_sub["word_count"] <= 25))
        esc = float(hard_mask.mean())
        pred_rule = ai[cheap_fast].where(~hard_mask, ai[strong])
        cost_rule = (1.0 - esc) * _unit_cost(cheap_fast, cfgs, cost_tbl) + esc * strong_cost
        rows.append(_eval_strategy("rule_triage(explain|11-25w)", "triage_rule", ref, pred_rule, cost_rule, esc))

    # 5. Small-LLM complexity triage (2-tier and 3-tier sequential routing)
    for tname, tdf in triage_dict.items():
        t_aligned = tdf.reindex(ai.index)
        hard_mask = (t_aligned["difficulty"] == "hard") | (t_aligned["complexity"] == "conceptual")
        esc = float(hard_mask.mean())
        pred_t = ai[cheap_fast].where(~hard_mask, ai[strong])
        t_cost = cost_tbl.get("models", {}).get(tname.split("__")[0], {}).get("relative_cost", 1.0) * 0.4
        cost_t = t_cost + (1.0 - esc) * _unit_cost(cheap_fast, cfgs, cost_tbl) + esc * strong_cost
        rows.append(_eval_strategy(f"llm_triage_2tier({tname.split('__')[0]})", "triage_llm", ref, pred_t, cost_t, esc))

        if c_25 and c_35:
            easy_mask = (t_aligned["difficulty"] == "easy") & (t_aligned["complexity"] == "recall")
            pred_3tier = ai[c_35].where(~easy_mask, ai[c_25]).where(~hard_mask, ai[strong])
            w_easy = float((easy_mask & ~hard_mask).mean())
            w_hard = esc
            w_mid = 1.0 - w_easy - w_hard
            cost_3t = (
                t_cost
                + w_easy * _unit_cost(c_25, cfgs, cost_tbl)
                + w_mid * _unit_cost(c_35, cfgs, cost_tbl)
                + w_hard * strong_cost
            )
            rows.append(_eval_strategy(f"llm_triage_3tier({tname.split('__')[0]})", "triage_llm", ref, pred_3tier, cost_3t, w_hard))

    df = pd.DataFrame(rows).sort_values(["rel_cost", "_k_num"], ascending=[True, False])
    disp = df.drop(columns=["_acc_num", "_k_num"])
    print("\n" + disp.to_string(index=False))

    suffix = f"{a.batch}_clean" if a.clean_only else a.batch
    save_table(disp, f"routing_pareto_{suffix}", f"Cost-Accuracy Routing Pareto ({suffix})",
               f"Strong target: {strong}. Relative costs from configs/model_costs.json.",
               label=f"tab:pareto_{suffix}")

    # Plot Pareto frontier: Relative Cost vs Cohen's kappa
    setup_ieee_plot(two_col=False, height=2.75)
    fig, ax = plt.subplots(figsize=(4.65, 2.75))
    type_meta = {
        "single": (PALETTE[0], "Single model", "o"),
        "cascade": (PALETTE[1], "Disagreement cascade", "s"),
        "cheap_vote": (PALETTE[2], "3-vote majority", "^"),
        "margin_cascade": (PALETTE[3], "Margin cascade", "D"),
        "triage_rule": (PALETTE[4], "Rule triage", "P"),
        "triage_llm": (PALETTE[5], "LLM triage", "v"),
    }
    for stype, sub in df.groupby("type"):
        col, lbl, mkr = type_meta.get(stype, ("black", stype, "o"))
        ax.scatter(sub["rel_cost"], sub["_k_num"], label=lbl, color=col, marker=mkr,
                   s=36, alpha=0.92, edgecolors="white", linewidths=0.4, zorder=3)

    key_pts = []
    for st in ("single", "cascade", "triage_llm"):
        sub_s = df[df["type"] == st]
        if not sub_s.empty:
            key_pts.append(sub_s.loc[sub_s["_k_num"].idxmax()])
    sub_m = df[df["type"] == "margin_cascade"]
    if not sub_m.empty:
        mid = sub_m[sub_m["strategy"].str.contains("t=0.25")]
        key_pts.append((mid.iloc[0] if not mid.empty else sub_m.iloc[len(sub_m) // 2]))

    seen_s = set()
    ann_items = []
    for r in key_pts:
        if r["strategy"] in seen_s:
            continue
        seen_s.add(r["strategy"])
        ann_items.append((float(r["rel_cost"]), float(r["_k_num"]), _clean_strategy_label(r["strategy"], cfgs)))

    max_x = float(df["rel_cost"].max())
    min_k = float(df["_k_num"].min())
    max_k = float(df["_k_num"].max())
    k_span = max(0.15, max_k - min_k)
    xlim = (0.0, max_x * 1.12)
    ylim = (min_k - 0.08 * k_span, max_k + 0.22 * k_span)
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_xlabel("Relative cost per item (Gemini 2.5 Flash = 1.0)")
    ref_lbl = "silver ref" if a.reference_run else "human ref"
    ax.set_ylabel(f"Cohen's $\\kappa$ vs. {ref_lbl}")
    ax.set_title(f"Cost–Agreement Tradeoff ({pretty_batch_title(a.batch)})")
    ax.legend(fontsize=6.0, frameon=True, loc="center left", bbox_to_anchor=(1.02, 0.5))
    all_pts = list(zip(df["rel_cost"].astype(float), df["_k_num"].astype(float)))
    place_annotations_clean(ax, ann_items, all_pts, xlim, ylim, fontsize=5.5)
    save_figure(fig, f"fig_pareto_routing_{suffix}", tight=False)


if __name__ == "__main__":
    main()
