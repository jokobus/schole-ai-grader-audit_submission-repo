"""RQ3 (Detectable Failure Cases): Flagging production errors from score margins and disagreements.

  uv run python analysis/rq3_failure_cases.py --batch batch1
  uv run python analysis/rq3_failure_cases.py --batch batch2 --human-ref unanimous
  uv run python analysis/rq3_failure_cases.py --batch batch_all --reference-run gemini-3.5-flash__untuned_baseline__t1.0_med__run1

Tests precision, recall, F1, flag rate, and enrichment over base error rate when using:
  - Cross-grader disagreement (prod != 2.5-flash, prod != 3.5-flash, 2.5-flash != 3.5-flash)
  - Continuous uncertainty margin (|score - 0.5| < tau on 3.5-flash / 4-neon)
  - Structural risk heuristic (question_type == 'explain' and 11-25 words)
"""
import argparse
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from common import PALETTE, place_annotations_clean, pretty_batch_title, reference, save_figure, save_table, setup_ieee_plot  # noqa: E402
from grader_audit import labels, metrics  # noqa: E402


def _clean_flag_label(sig: str) -> str:
    if sig.startswith("disagree(") and sig.endswith(")"):
        inner = sig[len("disagree("):-1]
        return {
            "prod != 2.5-flash": "Prod != 2.5 Flash",
            "prod != 3.5-flash": "Prod != 3.5 Flash",
            "2.5 != 3.5-flash": "2.5 != 3.5 Flash",
        }.get(inner, inner)
    if sig.startswith("margin(") and sig.endswith(")"):
        inner = sig[len("margin("):-1]
        if ", |s-0.5|" in inner:
            tag, cond = inner.split(", |s-0.5|", 1)
            m = {"2.5-flash": "2.5", "3.5-flash": "3.5", "4-neon": "4 Neon"}.get(tag, tag)
            return f"Margin {m} ({cond})"
        return inner
    return {
        "explain_and_11-25w": "Explain & 11-25w",
        "non_attempt_or_2.5_fail": "Non-attempt / 2.5 fail",
    }.get(sig, sig)


def _flag_category(sig: str) -> str:
    if sig.startswith("disagree("):
        return "Disagreement"
    if sig.startswith("margin("):
        return "Score margin"
    return "Heuristic"


def _eval_flag(name: str, flagged: pd.Series, is_err: pd.Series) -> dict:
    d = pd.concat([flagged.rename("f"), is_err.rename("e")], axis=1, join="inner").dropna()
    f = d["f"].astype(bool).values
    e = d["e"].astype(bool).values
    n = len(d)
    tp = int((f & e).sum())
    fp = int((f & ~e).sum())
    fn = int((~f & e).sum())
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
    base = float(e.mean()) if n else 0.0
    lift = prec / base if base > 0 else float("nan")
    return {
        "flag_signal": name,
        "n": n,
        "base_err": f"{base:.1%}",
        "flag_rate": f"{f.mean():.1%}",
        "precision": f"{prec:.1%}",
        "recall": f"{rec:.1%}",
        "f1": f"{f1:.2f}",
        "lift": f"{lift:.2f}x" if lift == lift else "-",
        "_prec": prec,
        "_rec": rec,
    }


def _pick(df: pd.DataFrame, candidates: list[str]) -> str | None:
    for c in candidates:
        if c in df.columns:
            return c
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", default="batch1")
    ap.add_argument("--reference-run", default=None)
    ap.add_argument("--human-ref", default="auto")
    a = ap.parse_args()

    ref, desc = reference(a.batch, reference_run=a.reference_run, human_mode=a.human_ref)
    ai = labels.load_ai(a.batch)
    scores = labels.load_ai_scores(a.batch)
    meta = labels.load_sample_meta(a.batch)

    prod_col = "production__prod__run1"
    if prod_col not in ai.columns:
        raise SystemExit(f"Missing {prod_col} for {a.batch}")

    common_idx = ref.index.intersection(ai.index)
    is_err = (ai.loc[common_idx, prod_col] != ref.loc[common_idx]).rename("prod_err")

    g25 = _pick(ai, [
        "gemini-2.5-flash__untuned_baseline__t1.0__run1",
        "gemini-2.5-flash__calibrated_gt__t1.0__run1",
        "gemini-2.5-flash__conceptual__t1.0__run1",
    ])
    g35 = _pick(ai, [
        "gemini-3.5-flash__untuned_baseline__t1.0_med__run1",
        "gemini-3.5-flash__calibrated_gt__t1.0_med__run1",
        "gemini-3.5-flash__conceptual__run1",
    ])
    g4 = _pick(ai, [
        "gemini-4-neon__untuned_baseline__t1.0_low__run1",
        "gemini-4-neon__calibrated_gt__t1.0_low__run1",
        "gemini-4-neon__untuned_baseline__t1.0_high__run1",
        "gemini-4-neon__calibrated_gt__t1.0_high__run1",
    ])

    rows = []
    # Skip exact self-reference comparison on batch_all if a signal uses a.reference_run itself
    if g25 and g25 != a.reference_run:
        rows.append(_eval_flag("disagree(prod != 2.5-flash)", ai[prod_col] != ai[g25], is_err))
    if g35 and g35 != a.reference_run:
        rows.append(_eval_flag("disagree(prod != 3.5-flash)", ai[prod_col] != ai[g35], is_err))
    if g25 and g35 and a.reference_run not in (g25, g35):
        rows.append(_eval_flag("disagree(2.5 != 3.5-flash)", ai[g25] != ai[g35], is_err))

    for tag, col in [("2.5-flash", g25), ("3.5-flash", g35), ("4-neon", g4)]:
        if col and col in scores.columns:
            sc = scores[col]
            auc = metrics.roc_auc(is_err.reindex(sc.index).dropna().values, -(sc.reindex(is_err.index) - 0.5).abs().dropna().values) if col != a.reference_run else float("nan")
            for tau in (0.15, 0.25, 0.35):
                r = _eval_flag(f"margin({tag}, |s-0.5|<{tau})", (sc - 0.5).abs() < tau, is_err)
                r["auc"] = "-" if auc != auc else f"{auc:.3f}"
                rows.append(r)

    if not meta.empty and {"question_type", "word_count"}.issubset(meta.columns):
        m_al = meta.reindex(is_err.index)
        rows.append(_eval_flag("explain_and_11-25w", (m_al["question_type"] == "explain") & (m_al["word_count"].between(11, 25)), is_err))
        if g25:
            rows.append(_eval_flag("non_attempt_or_2.5_fail", m_al["is_non_attempt"].astype(bool) | (ai.reindex(is_err.index)[g25] == 0), is_err))

    df = pd.DataFrame(rows)
    if "auc" not in df.columns:
        df["auc"] = "-"
    df["auc"] = df["auc"].fillna("-")
    disp = df.drop(columns=["_prec", "_rec"])
    print(f"\n=== RQ3 Detectable Failure Flags for Production Errors ({a.batch}) | ref: {desc} ===")
    print(disp.to_string(index=False))

    save_table(
        disp,
        f"failure_flags_{a.batch}",
        f"Detectable Failure Flags for Production Errors ({a.batch})",
        f"Target: production != reference ({desc}). Evaluates precision, recall, and error lift.",
        label=f"tab:flags_{a.batch}",
    )

    if not df.empty:
        setup_ieee_plot(two_col=False, height=2.75)
        fig, ax = plt.subplots(figsize=(4.85, 2.75))
        df["cat"] = df["flag_signal"].map(_flag_category)

        # Plot each model's margin thresholds (tau=0.15, 0.25, 0.35) as connected curves
        margin_styles = [
            ("2.5-flash", PALETTE[5], "o", "Margin: 2.5 Flash (0.15-0.35)"),
            ("3.5-flash", PALETTE[0], "v", "Margin: 3.5 Flash (0.15-0.35)"),
            ("4-neon", PALETTE[3], "D", "Margin: 4 Neon (0.15-0.35)"),
        ]
        for tag, col, mkr, lbl in margin_styles:
            sub_m = df[df["flag_signal"].str.startswith(f"margin({tag},")].copy()
            if not sub_m.empty:
                sub_m["_tau"] = sub_m["flag_signal"].str.extract(r"<([0-9.]+)\)$")[0].astype(float)
                sub_m = sub_m.sort_values("_tau")
                ax.plot(
                    sub_m["_rec"], sub_m["_prec"],
                    color=col, marker=mkr, label=lbl,
                    linewidth=1.1, alpha=0.85, markersize=4.8,
                    markeredgecolor="white", markeredgewidth=0.5, zorder=3,
                )

        sub_d = df[df["cat"] == "Disagreement"]
        if not sub_d.empty:
            ax.scatter(
                sub_d["_rec"], sub_d["_prec"], color=PALETTE[1], marker="s", s=48,
                edgecolors="white", linewidths=0.5, label="Disagreement", zorder=4,
            )

        sub_h = df[df["cat"] == "Heuristic"]
        if not sub_h.empty:
            ax.scatter(
                sub_h["_rec"], sub_h["_prec"], color=PALETTE[2], marker="^", s=50,
                edgecolors="white", linewidths=0.5, label="Heuristic", zorder=4,
            )

        # Annotate every Disagreement and Heuristic point, merging near-identical coordinates
        merged_anns: list[dict] = []
        for _, r in df[df["cat"].isin(["Disagreement", "Heuristic"])].iterrows():
            px, py = float(r["_rec"]), float(r["_prec"])
            lbl = _clean_flag_label(r["flag_signal"])
            hit = next(
                (m for m in merged_anns if abs(m["x"] - px) < 1e-3 and abs(m["y"] - py) < 1e-3),
                None,
            )
            if hit is not None:
                hit["labels"].append(lbl)
            else:
                merged_anns.append({"x": px, "y": py, "labels": [lbl]})
        ann_items = [(m["x"], m["y"], "\n".join(m["labels"])) for m in merged_anns]

        xlim = (-0.05, 1.08)
        ymax = 0.88 if df["_prec"].max() < 0.72 else 1.06
        ylim = (0.0, ymax)
        ax.set_xlim(*xlim)
        ax.set_ylim(*ylim)
        ax.set_xlabel("Recall on production disagreements")
        ax.set_ylabel("Precision on production disagreements")
        ax.set_title(f"Catching Production Disagreements ({pretty_batch_title(a.batch)})")
        ax.legend(fontsize=5.7, frameon=True, loc="center left", bbox_to_anchor=(1.02, 0.5))
        all_pts = list(zip(df["_rec"].astype(float), df["_prec"].astype(float)))
        place_annotations_clean(ax, ann_items, all_pts, xlim, ylim, fontsize=5.6)
        save_figure(fig, f"fig_failure_flags_{a.batch}", tight=False)


if __name__ == "__main__":
    main()
