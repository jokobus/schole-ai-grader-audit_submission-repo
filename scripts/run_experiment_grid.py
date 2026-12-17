"""Master API experiment orchestrator with --dry-run and --resume.

  uv run python scripts/run_experiment_grid.py --suite baseline --dry-run
  uv run python scripts/run_experiment_grid.py --suite prompt_model_grid --batch batch1 --dry-run
  uv run python scripts/run_experiment_grid.py --suite temp_thinking_ablation --batch batch1 --dry-run
  uv run python scripts/run_experiment_grid.py --suite stability --batch batch1 --dry-run
  uv run python scripts/run_experiment_grid.py --suite perturbations --batch batch1 --dry-run

Tell Paola before running large batch suites (keys.csv has no hard spending cap).
"""
import argparse
import json

from grader_audit import llm, paths


def _batch_size(batch: str) -> int:
    p = paths.SAMPLES_PRIVATE / f"{batch}.json"
    if not p.exists():
        return 0
    return len(json.loads(p.read_text(encoding="utf-8")).get("items", []))


def _build_suite(suite: str, batch: str, attr: str, direction: str, context: str, steps: int) -> list[llm.RunConfig]:
    cfgs = []
    if suite == "baseline":
        for b in ("batch1", "batch2"):
            cfgs.append(llm.RunConfig(
                batch=b, model="gemini-4-neon", prompt="untuned_baseline", run=1,
                run_name="gemini-4-neon__untuned_baseline__run1",
                temperature=1.0, thinking_level="HIGH", seed=42, include_rationale=True,
                notes="Untuned strong reference baseline (T=1.0, HIGH thinking; XHIGH tested in temp_thinking_ablation due to >180s tail stalls).",
            ))
    elif suite == "prompt_model_grid":
        prompts = ("strict", "standard", "conceptual", "untuned_baseline")
        models = [
            ("gemini-2.5-flash", None, "t1.0"),
            ("gemini-3.5-flash", "MEDIUM", "t1.0_med"),
            ("gemini-4-neon", "HIGH", "t1.0_high"),
        ]
        for mdl, thk, tag in models:
            for pr in prompts:
                cfgs.append(llm.RunConfig(
                    batch=batch, model=mdl, prompt=pr, run=1,
                    run_name=f"{mdl}__{pr}__{tag}__run1",
                    temperature=1.0, thinking_level=thk, include_rationale=True,
                ))
    elif suite == "temp_thinking_ablation":
        # Tests supervisor's note: T=0.0 vs T=1.0 and thinking depth on reasoning models
        for temp in (0.0, 1.0):
            cfgs.append(llm.RunConfig(
                batch=batch, model="gemini-3.5-flash", prompt="untuned_baseline", run=1,
                run_name=f"gemini-3.5-flash__untuned_baseline__t{temp}__run1",
                temperature=temp, thinking_level="MEDIUM", include_rationale=True,
            ))
        for thk in ("LOW", "MEDIUM", "HIGH", "XHIGH"):
            for temp in (0.0, 1.0):
                if thk in ("LOW", "HIGH") and temp == 0.0:
                    continue  # focus T=0.0 test on MEDIUM and XHIGH to save quota
                cfgs.append(llm.RunConfig(
                    batch=batch, model="gemini-4-neon", prompt="untuned_baseline", run=1,
                    run_name=f"gemini-4-neon__untuned_baseline__t{temp}_{thk.lower()}__run1",
                    temperature=temp, thinking_level=thk, include_rationale=True,
                ))
    elif suite == "stability":
        for run_id in (1, 2, 3):
            cfgs.append(llm.RunConfig(
                batch=batch, model="gemini-3.5-flash", prompt="untuned_baseline", run=run_id,
                run_name=f"gemini-3.5-flash__untuned_baseline__t1.0_med__run{run_id}",
                temperature=1.0, thinking_level="MEDIUM", include_rationale=True,
            ))
            cfgs.append(llm.RunConfig(
                batch=batch, model="gemini-4-neon", prompt="untuned_baseline", run=run_id,
                run_name=f"gemini-4-neon__untuned_baseline__t1.0_high__run{run_id}",
                temperature=1.0, thinking_level="HIGH", include_rationale=True,
            ))
    elif suite == "perturbations":
        kinds = ("uk_us", "typos_low", "typos_high", "no_punct_lower", "grammar_noise")
        for kind in kinds:
            pb = f"{batch}__perturb_{kind}"
            cfgs.append(llm.RunConfig(
                batch=pb, model="gemini-3.5-flash", prompt="standard", run=1,
                run_name="gemini-3.5-flash__standard__t1.0_med__run1",
                temperature=1.0, thinking_level="MEDIUM", include_rationale=True,
            ))
            cfgs.append(llm.RunConfig(
                batch=pb, model="gemini-3.5-flash", prompt="untuned_baseline", run=1,
                run_name="gemini-3.5-flash__untuned_baseline__t1.0_med__run1",
                temperature=1.0, thinking_level="MEDIUM", include_rationale=True,
            ))
            cfgs.append(llm.RunConfig(
                batch=pb, model="gemini-4-neon", prompt="untuned_baseline", run=1,
                run_name="gemini-4-neon__untuned_baseline__t1.0_high__run1",
                temperature=1.0, thinking_level="HIGH", include_rationale=True,
            ))
    elif suite == "rate":
        for stage in ("rw1", "rw2"):
            rb = f"{batch}__rate_{attr}_{stage}"
            for mdl, thk, tag in [("gemini-3.5-flash", "MEDIUM", "t1.0_med"), ("gemini-4-neon", "HIGH", "t1.0_high")]:
                cfgs.append(llm.RunConfig(
                    batch=rb, model=mdl, prompt="untuned_baseline", run=1,
                    run_name=f"{mdl}__untuned_baseline__{tag}__run1",
                    temperature=1.0, thinking_level=thk, include_rationale=True,
                ))
    elif suite == "chain":
        for k in range(1, steps + 1):
            cb = f"{batch}__chain_{direction}_{context}_step{k}"
            for pr in ("standard", "conceptual", "untuned_baseline"):
                cfgs.append(llm.RunConfig(
                    batch=cb, model="gemini-3.5-flash", prompt=pr, run=1,
                    run_name=f"gemini-3.5-flash__{pr}__t1.0_med__run1",
                    temperature=1.0, thinking_level="MEDIUM", include_rationale=True,
                ))
    return cfgs


def main():
    paths.assert_private_outside_repo()
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", required=True,
                    choices=["baseline", "prompt_model_grid", "temp_thinking_ablation",
                             "stability", "perturbations", "rate", "chain"])
    ap.add_argument("--batch", default="batch1")
    ap.add_argument("--attr", default="polish")
    ap.add_argument("--direction", default="enhance_style")
    ap.add_argument("--context", default="answer_question")
    ap.add_argument("--steps", type=int, default=8)
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--key-row", type=int, default=1)
    ap.add_argument("--resume", action="store_true", default=True)
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    cfgs = _build_suite(args.suite, args.batch, args.attr, args.direction, args.context, args.steps)
    for c in cfgs:
        c.workers = args.workers
    total_calls = 0
    to_run = []
    for cfg in cfgs:
        out_csv = paths.AI_LABELS / cfg.batch / f"{cfg.resolved_name()}.csv"
        exists = out_csv.exists()
        n = _batch_size(cfg.batch)
        skip = (exists and not args.overwrite) or (n == 0)
        status = "SKIP(missing sample)" if n == 0 else ("SKIP(exists)" if (exists and not args.overwrite) else "RUN")
        print(f"  [{status:20s}] batch={cfg.batch:36s} run={cfg.resolved_name()} (n={n})")
        if not skip:
            to_run.append(cfg)
            total_calls += n

    print(f"\nSuite '{args.suite}': {len(to_run)}/{len(cfgs)} runs queued, {total_calls} total API calls.")
    if args.dry_run:
        print("[DRY RUN] No API calls made.")
        return

    for cfg in to_run:
        print(f"  starting {cfg.batch}/{cfg.resolved_name()}...", flush=True)
        name, n_failed = llm.run_from_config(cfg, key_row=args.key_row)
        print(f"  completed {cfg.batch}/{name}: failed={n_failed}", flush=True)


if __name__ == "__main__":
    main()
