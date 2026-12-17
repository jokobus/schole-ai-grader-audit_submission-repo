"""API-ready rewrite generator for RATE (Reber et al. 2025) and K-step iterative drift chains.

Examples:
  # Dry run first (0 API calls)
  uv run python scripts/generate_rewrites.py --mode rate --batch batch1 --attr polish --dry-run
  uv run python scripts/generate_rewrites.py --mode chain --batch batch1 --direction enhance_style --context answer_question --steps 8 --dry-run

  # Execute once Vertex Gemini API keys work:
  uv run python scripts/generate_rewrites.py --mode rate --batch batch1 --attr polish
  uv run python scripts/generate_rewrites.py --mode chain --batch batch1 --direction enhance_style --context answer_question --steps 8

Privacy: rewritten answers stay in ../private/samples/ and ../private/variants/.
Only safe length/edit metadata lands in data/samples/.
"""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from grader_audit import llm, paths

RATE_ATTRS = {
    "polish": ("polish", "unpolish"),
    "verbosity": ("verbose", "concise"),
    "contradiction": ("inject_contradiction", "remove_contradiction"),
}

CHAIN_DIRECTIONS = {
    "enhance_style": "chain_enhance_style",
    "degrade_style": "chain_degrade_style",
    "degrade_concept": "chain_degrade_concept",
}


def _context_block(item: dict, context_mode: str) -> str:
    if context_mode == "answer_only":
        return ""
    if context_mode == "answer_question":
        return f"QUESTION:\n{item.get('question', '')}\n\n"
    if context_mode == "answer_question_ref":
        return (
            f"QUESTION:\n{item.get('question', '')}\n"
            f"REFERENCE ANSWER:\n{item.get('reference_answer', '')}\n\n"
        )
    raise ValueError(f"Unknown context_mode: {context_mode}")


def _load_rewrite_template(name: str) -> str:
    return (paths.PROMPTS / "rewrites" / f"{name}.txt").read_text(encoding="utf-8").strip()


def _parse_rewrite(raw: str, fallback: str) -> str:
    cleaned = llm._strip_fences(raw)
    try:
        d = json.loads(cleaned)
        txt = str(d.get("rewritten_answer", "")).strip()
        return txt if txt else fallback
    except Exception:
        return fallback


def _rewrite_batch(items: list[dict], prompt_name: str, context_mode: str,
                   model: str, key: str, gen_cfg: dict, workers: int) -> list[dict]:
    tpl = _load_rewrite_template(prompt_name)
    prompts = [
        tpl.format(context_block=_context_block(it, context_mode), user_answer=it.get("learner_answer", ""))
        for it in items
    ]
    with ThreadPoolExecutor(workers) as ex:
        raws = list(ex.map(lambda t: llm._call(model, key, t, gen_cfg, timeout=90), prompts))
    out = []
    for it, raw in zip(items, raws):
        it2 = dict(it)
        it2["learner_answer"] = _parse_rewrite(raw, it.get("learner_answer", ""))
        it2["rating"] = {}
        out.append(it2)
    return out


def _save_private_and_meta(out_name: str, items: list[dict], orig_items: list[dict], meta_extra: dict):
    paths.SAMPLES_PRIVATE.mkdir(parents=True, exist_ok=True)
    payload = dict(meta_extra, n=len(items), items=items)
    (paths.SAMPLES_PRIVATE / f"{out_name}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    rows = []
    for orig, new in zip(orig_items, items):
        oa = orig.get("learner_answer", "")
        na = new.get("learner_answer", "")
        rows.append({
            "item_id": orig["item_id"],
            "changed": na != oa,
            "word_count_orig": len(oa.split()),
            "word_count_new": len(na.split()),
            "char_count_orig": len(oa),
            "char_count_new": len(na),
        })
    paths.SAMPLES_PUBLIC.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(paths.SAMPLES_PUBLIC / f"{out_name}_items.csv", index=False)


def main():
    paths.assert_private_outside_repo()
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["rate", "chain"], required=True)
    ap.add_argument("--batch", default="batch1")
    ap.add_argument("--attr", choices=list(RATE_ATTRS), default="polish")
    ap.add_argument("--direction", choices=list(CHAIN_DIRECTIONS), default="enhance_style")
    ap.add_argument("--context", choices=["answer_only", "answer_question", "answer_question_ref"], default="answer_question")
    ap.add_argument("--steps", type=int, default=8)
    ap.add_argument("--model", default="gemini-3.5-flash")
    ap.add_argument("--temperature", type=float, default=1.0)
    ap.add_argument("--workers", type=int, default=20)
    ap.add_argument("--key-row", type=int, default=1)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    src_data = json.loads((paths.SAMPLES_PRIVATE / f"{args.batch}.json").read_text(encoding="utf-8"))
    orig_items = src_data["items"]
    gen_cfg = {"responseMimeType": "application/json", "temperature": args.temperature}

    if args.mode == "rate":
        p1, p2 = RATE_ATTRS[args.attr]
        name1 = f"{args.batch}__rate_{args.attr}_rw1"
        name2 = f"{args.batch}__rate_{args.attr}_rw2"
        if args.dry_run:
            print(f"[DRY RUN] RATE attr={args.attr} on {args.batch} (n={len(orig_items)}) using {args.model} T={args.temperature}")
            print(f"  step 1 ({p1}) -> {name1} ({len(orig_items)} API calls)")
            print(f"  step 2 ({p2}) -> {name2} ({len(orig_items)} API calls)")
            print(f"  Total API calls: {2 * len(orig_items)}")
            return
        key = llm.load_key(args.key_row)
        p1_file = paths.SAMPLES_PRIVATE / f"{name1}.json"
        if args.resume and p1_file.exists():
            rw1_items = json.loads(p1_file.read_text(encoding="utf-8"))["items"]
        else:
            rw1_items = _rewrite_batch(orig_items, p1, args.context, args.model, key, gen_cfg, args.workers)
            _save_private_and_meta(name1, rw1_items, orig_items, {"parent_batch": args.batch, "rate_attr": args.attr, "stage": "rw1"})
        p2_file = paths.SAMPLES_PRIVATE / f"{name2}.json"
        if not (args.resume and p2_file.exists()):
            rw2_items = _rewrite_batch(rw1_items, p2, args.context, args.model, key, gen_cfg, args.workers)
            _save_private_and_meta(name2, rw2_items, orig_items, {"parent_batch": args.batch, "rate_attr": args.attr, "stage": "rw2"})
        print(f"Done RATE generation: {name1}, {name2}")

    else:
        tpl_name = CHAIN_DIRECTIONS[args.direction]
        if args.dry_run:
            print(f"[DRY RUN] Chain direction={args.direction}, context={args.context}, steps={args.steps} on {args.batch} (n={len(orig_items)})")
            print(f"  Model: {args.model}, T={args.temperature}, Total API calls: {args.steps * len(orig_items)}")
            return
        key = llm.load_key(args.key_row)
        cur_items = orig_items
        for k in range(1, args.steps + 1):
            out_name = f"{args.batch}__chain_{args.direction}_{args.context}_step{k}"
            out_file = paths.SAMPLES_PRIVATE / f"{out_name}.json"
            if args.resume and out_file.exists():
                cur_items = json.loads(out_file.read_text(encoding="utf-8"))["items"]
                print(f"  skipped existing {out_name}")
                continue
            cur_items = _rewrite_batch(cur_items, tpl_name, args.context, args.model, key, gen_cfg, args.workers)
            _save_private_and_meta(out_name, cur_items, orig_items, {
                "parent_batch": args.batch, "direction": args.direction, "context": args.context, "step": k,
            })
            print(f"  wrote {out_name}")


if __name__ == "__main__":
    main()
