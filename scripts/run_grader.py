"""Run an LLM grader on a batch (calls the Gemini API; uses keys.csv internally).

  uv run python scripts/run_grader.py --config configs/batch1/gemini-4-neon__untuned_baseline__run1.json
  uv run python scripts/run_grader.py --batch batch1 --model gemini-4-neon --prompt untuned_baseline --thinking-level XHIGH

Only item_id, verdict (and optional score) land in data/labels/ai/ (committable);
reasons stay in private/. Resolved run hyperparameters are saved to configs/<batch>/.
Tell Paola before launching large batch jobs (no spending cap on the keys).
"""
import argparse

from grader_audit import llm

ap = argparse.ArgumentParser()
ap.add_argument("--config", help="path to JSON run config (CLI flags override config values)")
ap.add_argument("--batch", default=None)
ap.add_argument("--model", default=None)
ap.add_argument("--prompt", default=None, help="file name in prompts/ without .txt")
ap.add_argument("--run", type=int, default=None, help="repeat index (stability tests)")
ap.add_argument("--run-name", default=None, help="optional explicit output stem")
ap.add_argument("--temperature", type=float, default=None, help="default 1.0 for Gemini 3.x/4")
ap.add_argument("--thinking-level", default=None, help="MINIMAL, LOW, MEDIUM, HIGH, XHIGH")
ap.add_argument("--seed", type=int, default=None)
ap.add_argument("--include-rationale", action=argparse.BooleanOptionalAction, default=None)
ap.add_argument("--workers", type=int, default=None)
ap.add_argument("--timeout", type=int, default=None)
ap.add_argument("--notes", default=None)
ap.add_argument("--key-row", type=int, default=1, help="row in keys.csv (1..3)")
ap.add_argument("--resume", action="store_true", help="skip items already present with valid verdicts")
a = ap.parse_args()

cfg = llm.load_config(a.config) if a.config else llm.RunConfig()
for field in ("batch", "model", "prompt", "run", "run_name", "temperature",
              "thinking_level", "seed", "include_rationale", "workers", "timeout", "notes"):
    val = getattr(a, field)
    if val is not None:
        setattr(cfg, field, val)

name, n_failed = llm.run_from_config(cfg, key_row=a.key_row, resume=a.resume)
print(f"done: {name}; items without parsable verdict: {n_failed}")
