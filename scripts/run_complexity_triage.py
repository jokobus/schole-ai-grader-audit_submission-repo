"""API-ready small-model complexity triage classifier (Erfan's RQ3 routing stage).

  uv run python scripts/run_complexity_triage.py --batch batch1 --model gemini-2.5-flash --dry-run
  uv run python scripts/run_complexity_triage.py --batch batch1 --model gemini-2.5-flash

Privacy: reads ../private/samples/<batch>.json, writes raw JSON to ../private/ai_raw/<batch>/,
and commits ONLY item_id, complexity, difficulty, confidence to data/labels/triage/<batch>/.
"""
import argparse
import csv
import json
from concurrent.futures import ThreadPoolExecutor

from grader_audit import llm, paths


def _format_triage(template: str, item: dict) -> str:
    scenario = (item.get("scenario") or "").strip()
    criteria = item.get("evaluation_criteria") or []
    if isinstance(criteria, str):
        criteria = [criteria]
    criteria_text = "\n".join(f"- {c}" for c in criteria) if criteria else "- (none provided)"
    return template.format(
        scenario_line=f"Scenario: {scenario}\n" if scenario else "",
        question_text=item.get("question", ""),
        expected_answer=item.get("reference_answer", ""),
        criteria_text=criteria_text,
    )


def _parse_triage(raw: str) -> dict:
    cleaned = llm._strip_fences(raw)
    try:
        d = json.loads(cleaned)
        comp = str(d.get("complexity", "")).strip().lower()
        diff = str(d.get("difficulty", "")).strip().lower()
        conf = d.get("confidence")
        try:
            conf = float(conf) if conf is not None else ""
        except (TypeError, ValueError):
            conf = ""
        return {
            "complexity": comp if comp in ("recall", "conceptual", "produce") else "",
            "difficulty": diff if diff in ("easy", "medium", "hard") else "",
            "confidence": conf,
            "reason": str(d.get("reason", "")),
        }
    except Exception:
        return {"complexity": "", "difficulty": "", "confidence": "", "reason": ""}


def main():
    paths.assert_private_outside_repo()
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", default="batch1")
    ap.add_argument("--model", default="gemini-2.5-flash")
    ap.add_argument("--temperature", type=float, default=0.2)
    ap.add_argument("--workers", type=int, default=20)
    ap.add_argument("--key-row", type=int, default=1)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    sample = json.loads((paths.SAMPLES_PRIVATE / f"{args.batch}.json").read_text(encoding="utf-8"))
    items = sample["items"]
    if args.dry_run:
        print(f"[DRY RUN] Complexity triage on {args.batch} (n={len(items)}) with {args.model}, T={args.temperature}")
        print(f"  Output CSV: data/labels/triage/{args.batch}/{args.model}__triage.csv")
        return

    tpl = llm.load_prompt("triage_complexity")
    key = llm.load_key(args.key_row)
    texts = [_format_triage(tpl, it) for it in items]
    gen_cfg = {"responseMimeType": "application/json", "temperature": args.temperature}
    with ThreadPoolExecutor(args.workers) as ex:
        raws = list(ex.map(lambda t: llm._call(args.model, key, t, gen_cfg, timeout=60), texts))

    raw_out, rows = [], []
    n_failed = 0
    for it, raw in zip(items, raws):
        p = _parse_triage(raw)
        if not p["complexity"] or not p["difficulty"]:
            n_failed += 1
        raw_out.append({"item_id": it["item_id"], **p, "raw": raw})
        rows.append({
            "item_id": it["item_id"],
            "complexity": p["complexity"],
            "difficulty": p["difficulty"],
            "confidence": p["confidence"],
        })

    raw_dir = paths.AI_RAW / args.batch
    raw_dir.mkdir(parents=True, exist_ok=True)
    (raw_dir / f"{args.model}__triage.json").write_text(json.dumps(raw_out, indent=1, ensure_ascii=False), encoding="utf-8")

    out_dir = paths.TRIAGE_LABELS / args.batch
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / f"{args.model}__triage.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["item_id", "complexity", "difficulty", "confidence"])
        w.writeheader()
        w.writerows(rows)
    print(f"done triage: {args.model} on {args.batch}; failed parses: {n_failed}/{len(items)}")


if __name__ == "__main__":
    main()
