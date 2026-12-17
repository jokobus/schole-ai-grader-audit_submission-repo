"""Load committed label files, sample metadata, run configs, and triage outputs.

Human labels: data/labels/human/<batch>/<rater>.csv   (item_id, rater, verdict, score)
AI labels:    data/labels/ai/<batch>/<model>__<prompt>[__runN].csv (item_id, verdict, [score])
Verdicts are 'correct' / 'incorrect'; internally mapped to 1 / 0.
"""
import json
import pandas as pd

from . import paths


def _bin(s):
    return s.map({"correct": 1, "incorrect": 0})


def load_human(batch):
    """Wide table: index item_id, one column per rater (1/0/NaN)."""
    frames = []
    for f in sorted((paths.HUMAN_LABELS / batch).glob("*.csv")):
        d = pd.read_csv(f)
        d = d[d["verdict"].isin(["correct", "incorrect"])]
        frames.append(d.set_index("item_id")["verdict"].pipe(_bin).rename(f.stem))
    return pd.concat(frames, axis=1) if frames else pd.DataFrame()


def load_ai(batch):
    """Wide table: index item_id, one column per run name (model__prompt[__runN])."""
    frames = []
    for f in sorted((paths.AI_LABELS / batch).glob("*.csv")):
        d = pd.read_csv(f)
        frames.append(d.set_index("item_id")["verdict"].pipe(_bin).rename(f.stem))
    return pd.concat(frames, axis=1) if frames else pd.DataFrame()


def load_ai_scores(batch):
    """Wide table of numeric scores for AI CSVs that include a 'score' column."""
    frames = []
    for f in sorted((paths.AI_LABELS / batch).glob("*.csv")):
        d = pd.read_csv(f)
        if "score" in d.columns:
            s = pd.to_numeric(d.set_index("item_id")["score"], errors="coerce")
            if s.notna().any():
                frames.append(s.rename(f.stem))
    return pd.concat(frames, axis=1) if frames else pd.DataFrame()


def load_sample_meta(batch):
    """Load data/samples/<batch>_items.csv indexed by item_id."""
    p = paths.SAMPLES_PUBLIC / f"{batch}_items.csv"
    if not p.exists():
        return pd.DataFrame()
    return pd.read_csv(p).set_index("item_id")


def load_run_configs(batch):
    """Load all configs/<batch>/*.json into {run_name: dict}."""
    out = {}
    d = paths.CONFIGS / batch
    if not d.exists():
        return out
    for f in sorted(d.glob("*.json")):
        out[f.stem] = json.loads(f.read_text(encoding="utf-8"))
    return out


def load_triage(batch):
    """Load data/labels/triage/<batch>/*.csv into {stem: DataFrame indexed by item_id}."""
    out = {}
    d = paths.TRIAGE_LABELS / batch
    if not d.exists():
        return out
    for f in sorted(d.glob("*.csv")):
        out[f.stem] = pd.read_csv(f).set_index("item_id")
    return out


def human_majority(human):
    """Majority vote over raters (needs >=3 raters per item; ties -> NaN)."""
    n = human.notna().sum(axis=1)
    s = human.sum(axis=1)
    out = (s / n).where(n >= 3)
    return out.map(lambda x: float("nan") if x != x or x == 0.5 else float(x > 0.5))
