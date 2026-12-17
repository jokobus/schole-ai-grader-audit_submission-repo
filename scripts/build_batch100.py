"""Assemble unified n=100 three-rater benchmark (`batch100`: H001..H100) from committed batches.

Combines:
  - batch1 (H001..H050) + batch2 restricted strictly to H051..H100 (dropping H101..H110)
  - All 3 human raters (r1, r2, r3) across all 100 items
  - All 19 shared AI grader runs + configs across H001..H100
  - Erfan's 3 multi-agent baseline runs from data/labels/grader_experiments/ (H001..H100)
  - 2.5-flash complexity triage across H001..H100
"""
import json
from pathlib import Path

import pandas as pd

from grader_audit import paths

TARGET_IDS = [f"H{i:03d}" for i in range(1, 101)]
B1_IDS = set(TARGET_IDS[:50])
B2_IDS = set(TARGET_IDS[50:])

MULTI_AGENT_MAP = {
    "gemini-4-neon__independent_audit__run20261216T010028824937Z": "gemini-4-neon__multi_agent_indep_optref__run1",
    "gemini-4-neon__independent_audit__run20261216T141805039292Z": "gemini-4-neon__multi_agent_indep_noref__run1",
    "gemini-4-neon__reviewed_audit__run20261215T235326196082Z": "gemini-4-neon__multi_agent_reviewed__run1",
}


def _restrict_sorted(df: pd.DataFrame, valid_ids: list[str] | set[str]) -> pd.DataFrame:
    sub = df[df["item_id"].isin(valid_ids)].copy()
    sub = sub.drop_duplicates(subset=["item_id"]).set_index("item_id").reindex(TARGET_IDS).dropna(how="all")
    return sub.reset_index()


def build_batch100() -> None:
    # 1. Sample metadata
    m1 = pd.read_csv(paths.SAMPLES_PUBLIC / "batch1_items.csv")
    m2 = pd.read_csv(paths.SAMPLES_PUBLIC / "batch2_items.csv")
    m_all = pd.concat([m1[m1["item_id"].isin(B1_IDS)], m2[m2["item_id"].isin(B2_IDS)]], ignore_index=True)
    m_all = m_all.set_index("item_id").reindex(TARGET_IDS).reset_index()
    assert len(m_all) == 100 and m_all["item_id"].tolist() == TARGET_IDS
    m_all.to_csv(paths.SAMPLES_PUBLIC / "batch100_items.csv", index=False)

    # 2. Human labels (r1, r2, r3 across H001..H100)
    out_h = paths.HUMAN_LABELS / "batch100"
    out_h.mkdir(parents=True, exist_ok=True)
    for rater in ("r1", "r2", "r3"):
        d1 = pd.read_csv(paths.HUMAN_LABELS / "batch1" / f"{rater}.csv")
        d2 = pd.read_csv(paths.HUMAN_LABELS / "batch2" / f"{rater}.csv")
        comb = pd.concat([d1[d1["item_id"].isin(B1_IDS)], d2[d2["item_id"].isin(B2_IDS)]], ignore_index=True)
        comb = comb.set_index("item_id").reindex(TARGET_IDS).reset_index()
        assert len(comb) == 100 and comb["verdict"].isin(["correct", "incorrect"]).all(), (rater, len(comb))
        comb.to_csv(out_h / f"{rater}.csv", index=False)

    # 3. Shared AI labels & merged configs
    b1_ai_dir = paths.AI_LABELS / "batch1"
    b2_ai_dir = paths.AI_LABELS / "batch2"
    out_ai = paths.AI_LABELS / "batch100"
    out_cfg = paths.CONFIGS / "batch100"
    out_ai.mkdir(parents=True, exist_ok=True)
    out_cfg.mkdir(parents=True, exist_ok=True)

    shared = sorted({p.stem for p in b1_ai_dir.glob("*.csv")} & {p.stem for p in b2_ai_dir.glob("*.csv")})
    for name in shared:
        a1 = pd.read_csv(b1_ai_dir / f"{name}.csv")
        a2 = pd.read_csv(b2_ai_dir / f"{name}.csv")
        comb = pd.concat([a1[a1["item_id"].isin(B1_IDS)], a2[a2["item_id"].isin(B2_IDS)]], ignore_index=True)
        comb = comb.set_index("item_id").reindex(TARGET_IDS).reset_index()
        assert len(comb) == 100, (name, len(comb))
        comb.to_csv(out_ai / f"{name}.csv", index=False)

        c1_p = paths.CONFIGS / "batch1" / f"{name}.json"
        c2_p = paths.CONFIGS / "batch2" / f"{name}.json"
        c1 = json.loads(c1_p.read_text(encoding="utf-8")) if c1_p.exists() else {}
        c2 = json.loads(c2_p.read_text(encoding="utf-8")) if c2_p.exists() else {}
        merged = dict(c1 or c2)
        merged["batch"] = "batch100"
        merged["run_name"] = name
        merged["n_items"] = 100
        merged["n_failed"] = int(comb["verdict"].isna().sum())
        if "mean_latency_s" in c1 and "mean_latency_s" in c2 and c1["mean_latency_s"] and c2["mean_latency_s"]:
            merged["mean_latency_s"] = round((c1["mean_latency_s"] * 50 + c2["mean_latency_s"] * 250) / 300, 2)
        if "p95_latency_s" in c1 and "p95_latency_s" in c2 and c1["p95_latency_s"] and c2["p95_latency_s"]:
            merged["p95_latency_s"] = max(c1["p95_latency_s"], c2["p95_latency_s"])
        merged["notes"] = "Combined H001..H050 (batch1) + H051..H100 (batch2)"
        (out_cfg / f"{name}.json").write_text(json.dumps(merged, indent=2) + "\n", encoding="utf-8")

    # 4. Erfan's multi-agent runs (from data/labels/grader_experiments/)
    ma_dir = paths.REPO / "data" / "labels" / "grader_experiments"
    ma_cfg_dir = paths.CONFIGS / "human_random_300_seed13"
    ma_count = 0
    if ma_dir.exists():
        for src_stem, dst_stem in MULTI_AGENT_MAP.items():
            src_csv = ma_dir / f"{src_stem}.csv"
            if not src_csv.exists():
                continue
            df_ma = _restrict_sorted(pd.read_csv(src_csv), set(TARGET_IDS))
            df_ma.to_csv(out_ai / f"{dst_stem}.csv", index=False)
            src_cfg = ma_cfg_dir / f"{src_stem}.json"
            if src_cfg.exists():
                cfg = json.loads(src_cfg.read_text(encoding="utf-8"))
                cfg["batch"] = "batch100"
                cfg["run_name"] = dst_stem
                cfg["multi_agent"] = True
                (out_cfg / f"{dst_stem}.json").write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
            ma_count += 1

    # 5. Triage
    t1 = pd.read_csv(paths.TRIAGE_LABELS / "batch1" / "gemini-2.5-flash__triage.csv")
    t2 = pd.read_csv(paths.TRIAGE_LABELS / "batch2" / "gemini-2.5-flash__triage.csv")
    t_all = pd.concat([t1[t1["item_id"].isin(B1_IDS)], t2[t2["item_id"].isin(B2_IDS)]], ignore_index=True)
    t_all = t_all.set_index("item_id").reindex(TARGET_IDS).reset_index()
    assert len(t_all) == 100
    out_t = paths.TRIAGE_LABELS / "batch100"
    out_t.mkdir(parents=True, exist_ok=True)
    t_all.to_csv(out_t / "gemini-2.5-flash__triage.csv", index=False)

    print(f"Built batch100: 100 items, 3 human raters, {len(shared)} shared AI runs + {ma_count} multi-agent runs, 1 triage file.")


if __name__ == "__main__":
    build_batch100()
