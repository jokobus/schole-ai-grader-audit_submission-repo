"""RQ2 (Stability & Sampling): repeat-run consistency and Temperature=0 vs Temperature=1 comparison.

  uv run python analysis/rq2_stability.py --batch batch1

Groups repeated runs (...__run1, __run2, ...) by base configuration, computes item-level
verdict-flip rate (Wilson 95% CI), Fleiss' kappa, mean pairwise Cohen's kappa, and compares
temperature=0.0 vs temperature=1.0 configs when available.
"""
import argparse
import itertools
import re
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from common import fmt_ci, save_table  # noqa: E402
from grader_audit import labels, metrics  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", default="batch1")
    a = ap.parse_args()

    ai = labels.load_ai(a.batch)
    cfgs = labels.load_run_configs(a.batch)
    groups = defaultdict(list)
    for c in ai.columns:
        groups[re.sub(r"__run\d+$", "", c)].append(c)

    rows = []
    for g, cols in sorted(groups.items()):
        cfg = cfgs.get(cols[0], {})
        temp = cfg.get("temperature")
        thk = cfg.get("thinking_level")
        if len(cols) < 2:
            rows.append({
                "config_group": g, "runs": len(cols), "temp": temp, "thinking": thk,
                "n": int(ai[cols[0]].notna().sum()), "flip_rate": "n/a (1 run)",
                "flip_95ci": "-", "fleiss_kappa": "-", "mean_pairwise_kappa": "-",
            })
            continue
        d = ai[cols].dropna()
        flips = int((d.nunique(axis=1) > 1).sum())
        lo, hi = metrics.wilson_ci(flips, len(d))
        fk = metrics.fleiss_kappa(d.values)
        pks = [metrics.cohen_kappa(d[c1].values, d[c2].values) for c1, c2 in itertools.combinations(cols, 2)]
        rows.append({
            "config_group": g, "runs": len(cols), "temp": temp, "thinking": thk,
            "n": len(d), "flip_rate": f"{flips / len(d):.1%}",
            "flip_95ci": fmt_ci(lo, hi), "fleiss_kappa": f"{fk:.3f}",
            "mean_pairwise_kappa": f"{sum(pks) / len(pks):.3f}",
        })

    df = pd.DataFrame(rows)
    print(f"=== RQ2 Stability Analysis ({a.batch}) ===")
    print(df.to_string(index=False))
    save_table(df, f"stability_{a.batch}", f"Repeat-Run Stability ({a.batch})",
               "Verdict-flip rates with Wilson 95% CIs across repeated runs.", label=f"tab:stab_{a.batch}")


if __name__ == "__main__":
    main()
