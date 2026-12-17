"""Generate deterministic, meaning-preserving surface perturbations offline (0 API calls).

  uv run python scripts/generate_perturbations.py --batch batch1 --seed 42
  uv run python scripts/generate_perturbations.py --batch batch2 --seed 42

Perturbations applied ONLY to learner_answer:
  1. uk_us          : bidirectional US <-> UK spelling toggle
  2. typos_low      : ~5% word-level adjacent-char swap / single-char drop (len >= 4)
  3. typos_high     : ~15% word-level typo injection
  4. no_punct_lower : strip punctuation and lowercase
  5. grammar_noise  : drop ~50% of English articles (a/an/the) + mild inflection tweaks

Writes perturbed items to ../private/samples/<batch>__perturb_<kind>.json
and safe metadata (ZERO student text) to data/samples/<batch>__perturb_<kind>_items.csv.
"""
import argparse
import json
import random
import re
import sys
from pathlib import Path

import pandas as pd

from grader_audit import paths

US_UK_PAIRS = [
    ("color", "colour"), ("colors", "colours"), ("colored", "coloured"),
    ("behavior", "behaviour"), ("behaviors", "behaviours"), ("behavioral", "behavioural"),
    ("analyze", "analyse"), ("analyzed", "analysed"), ("analyzes", "analyses"), ("analyzing", "analysing"),
    ("organize", "organise"), ("organized", "organised"), ("organizing", "organising"), ("organization", "organisation"),
    ("optimize", "optimise"), ("optimized", "optimised"), ("optimizing", "optimising"), ("optimization", "optimisation"),
    ("generalize", "generalise"), ("generalized", "generalised"), ("generalization", "generalisation"),
    ("recognize", "recognise"), ("recognized", "recognised"), ("recognizing", "recognising"),
    ("summarize", "summarise"), ("summarized", "summarised"), ("summarizing", "summarising"),
    ("categorize", "categorise"), ("categorized", "categorised"),
    ("minimize", "minimise"), ("maximize", "maximise"), ("utilize", "utilise"),
    ("center", "centre"), ("centers", "centres"), ("centered", "centred"),
    ("modeling", "modelling"), ("modeled", "modelled"),
    ("labeling", "labelling"), ("labeled", "labelled"),
    ("favor", "favour"), ("favors", "favours"), ("favorite", "favourite"),
    ("gray", "grey"), ("defense", "defence"), ("offense", "offence"),
    ("program", "programme"), ("programs", "programmes"),
    ("practice", "practise"), ("biasing", "biassing"),
    ("neighbor", "neighbour"), ("neighbors", "neighbours"), ("neighborhood", "neighbourhood"),
    ("artifact", "artefact"), ("artifacts", "artefacts"),
    ("skillful", "skilful"), ("fulfill", "fulfil"), ("fulfillment", "fulfilment"),
    ("judgment", "judgement"), ("acknowledgment", "acknowledgement"),
]
_SWAP_MAP = {}
for us, uk in US_UK_PAIRS:
    _SWAP_MAP[us] = uk
    _SWAP_MAP[uk] = us


def _preserve_case(orig: str, repl: str) -> str:
    if orig.isupper():
        return repl.upper()
    if orig[:1].isupper():
        return repl.capitalize()
    return repl


def perturb_uk_us(text: str, rng: random.Random) -> str:
    def _sub(m):
        w = m.group(0)
        low = w.lower()
        return _preserve_case(w, _SWAP_MAP[low]) if low in _SWAP_MAP else w

    return re.sub(r"\b[A-Za-z]+\b", _sub, text or "")


def _inject_typos(text: str, rate: float, rng: random.Random) -> str:
    tokens = re.findall(r"[A-Za-z0-9]+|\W+", text or "")
    out = []
    for tok in tokens:
        if tok.isalpha() and len(tok) >= 4 and rng.random() < rate:
            idx = rng.randint(1, len(tok) - 2)
            if rng.random() < 0.65:
                # adjacent transposition
                chars = list(tok)
                chars[idx], chars[idx + 1] = chars[idx + 1], chars[idx]
                tok = "".join(chars)
            else:
                # single character drop
                tok = tok[:idx] + tok[idx + 1:]
        out.append(tok)
    return "".join(out)


def perturb_no_punct_lower(text: str, rng: random.Random) -> str:
    s = re.sub(r"[^\w\s]", " ", (text or "").lower())
    return re.sub(r"\s+", " ", s).strip()


def perturb_grammar_noise(text: str, rng: random.Random) -> str:
    # Drop ~50% of standalone English articles and occasionally drop trailing 's' on >=5-char plural nouns
    tokens = re.findall(r"\S+|\s+", text or "")
    out = []
    for tok in tokens:
        low = tok.lower().strip(".,!?;:")
        if low in ("a", "an", "the") and rng.random() < 0.5:
            continue
        if re.match(r"^[a-z]{5,}s$", tok) and not tok.endswith(("ss", "is", "us")) and rng.random() < 0.25:
            tok = tok[:-1]
        out.append(tok)
    return re.sub(r" {2,}", " ", "".join(out)).strip()


PERTURBATIONS = {
    "uk_us": perturb_uk_us,
    "typos_low": lambda t, r: _inject_typos(t, 0.05, r),
    "typos_high": lambda t, r: _inject_typos(t, 0.15, r),
    "no_punct_lower": perturb_no_punct_lower,
    "grammar_noise": perturb_grammar_noise,
}


def apply_perturbation(items: list[dict], kind: str, seed: int = 42) -> tuple[list[dict], pd.DataFrame]:
    fn = PERTURBATIONS[kind]
    new_items = []
    meta_rows = []
    for idx, it in enumerate(items):
        rng = random.Random(f"{seed}:{kind}:{it['item_id']}:{idx}")
        orig = it.get("learner_answer", "")
        new_ans = fn(orig, rng)
        # Never turn a non-empty answer into an empty string
        if orig.strip() and not new_ans.strip():
            new_ans = orig
        it2 = dict(it)
        it2["learner_answer"] = new_ans
        it2["rating"] = {}
        new_items.append(it2)
        meta_rows.append({
            "item_id": it["item_id"],
            "perturbation": kind,
            "changed": new_ans != orig,
            "char_diff": abs(len(new_ans) - len(orig)),
            "word_count_orig": len(orig.split()),
            "word_count_new": len(new_ans.split()),
        })
    return new_items, pd.DataFrame(meta_rows)


def main():
    paths.assert_private_outside_repo()
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", default="batch1")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    src = paths.SAMPLES_PRIVATE / f"{args.batch}.json"
    sample = json.loads(src.read_text(encoding="utf-8"))
    items = sample["items"]

    summary = []
    for kind in PERTURBATIONS:
        new_items, meta_df = apply_perturbation(items, kind, seed=args.seed)
        out_name = f"{args.batch}__perturb_{kind}"
        out_priv = {
            "instructions": sample.get("instructions", ""),
            "parent_batch": args.batch,
            "perturbation": kind,
            "seed": args.seed,
            "n": len(new_items),
            "items": new_items,
        }
        (paths.SAMPLES_PRIVATE / f"{out_name}.json").write_text(
            json.dumps(out_priv, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        meta_df.to_csv(paths.SAMPLES_PUBLIC / f"{out_name}_items.csv", index=False)
        summary.append({
            "batch": out_name,
            "n_items": len(meta_df),
            "n_changed": int(meta_df["changed"].sum()),
            "pct_changed": f"{meta_df['changed'].mean():.1%}",
        })

    print(pd.DataFrame(summary).to_string(index=False))


if __name__ == "__main__":
    main()
