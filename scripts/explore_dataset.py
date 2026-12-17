"""Structure overview of the restricted dataset. Prints counts and column names only,
NEVER learner text.

  uv run python scripts/explore_dataset.py
"""
import collections
import json

from grader_audit import paths

root = next(paths.RAW_DATASET.glob("levelB*"))
print("dataset root:", root.name)
for sub in sorted(p for p in root.iterdir() if p.is_dir()):
    files = [p for p in sub.rglob("*") if p.is_file()]
    print(f"  {sub.name}/  {len(files)} files")

print("\nprod/activities.jsonl = one row per delivered activity")
mods, n_plays, langs = collections.Counter(), 0, collections.Counter()
first_play_graded = 0
for line in open(root / "prod" / "activities.jsonl", encoding="utf-8"):
    r = json.loads(line)
    mods[r["modality"]] += 1
    if (r["modality"] or "").startswith("open-answer"):
        for e in r["engagement"]:
            me = e.get("modality_engagement") or {}
            if "answer" in me:
                n_plays += 1
                if e.get("play_number") == 1 and isinstance(me.get("llm_feedback"), dict):
                    first_play_graded += 1
print("  modalities (top 8):", mods.most_common(8))
print("  open-answer plays with an answer:", n_plays)
print("  first plays with a production verdict:", first_play_graded)
print("\nopen-answer chunk fields: scenario, question_text, expected_answer, evaluation_criteria, "
      "correct_answer_rationale")
print("play fields: answer, llm_feedback{feedback,is_correct} (the production grade)")
