"""Grade the 300-item seed-13 sample with Gemini and the experimental prompts.

Run with `python3 scripts/run_grader_experiments.py`.
"""
import argparse
import csv
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from grader_audit import llm, paths  # noqa: E402


BATCH = "human_random_300_seed13"
SAMPLE_SIZE = 300
VERDICTS = {"correct", "incorrect"}


def load_sample_items(sample_path: Path, start: int, end: int) -> list[dict]:
    sample = json.loads(sample_path.read_text(encoding="utf-8"))
    if not isinstance(sample, dict) or not isinstance(sample.get("items"), list):
        raise ValueError("Expected a JSON object with an items list.")

    expected_ids = [f"H{i:03d}" for i in range(start, end + 1)]
    expected = set(expected_ids)
    by_id = {}
    for item in sample["items"]:
        if not isinstance(item, dict) or not isinstance(item.get("item_id"), str):
            raise ValueError("Every sample item must have an item_id.")
        item_id = item["item_id"]
        if item_id not in expected:
            continue
        if item_id in by_id:
            raise ValueError(f"Duplicate sample item {item_id}.")
        if not isinstance(item.get("question"), str) or not isinstance(item.get("learner_answer"), str):
            raise ValueError(f"Sample item {item_id} needs a question and learner answer.")
        by_id[item_id] = item

    missing = [item_id for item_id in expected_ids if item_id not in by_id]
    if missing:
        raise ValueError(f"Missing sample items: {', '.join(missing)}.")
    return [by_id[item_id] for item_id in expected_ids]


def report_human_agreement(verdict_path: Path, matched_ids: set[str]) -> None:
    with verdict_path.open(encoding="utf-8", newline="") as handle:
        model = {
            row["item_id"]: row["verdict"] for row in csv.DictReader(handle)
            if row["item_id"] in matched_ids and row["verdict"] in VERDICTS
        }

    print("\nAgreement with human graders")
    for rater in ("r1", "r2", "r3"):
        human_paths = paths.human_rating_files(rater)
        if not human_paths:
            print(f"  {rater}: No rating files found.")
            continue
        human = {}
        for human_path in human_paths:
            with human_path.open(encoding="utf-8-sig", newline="") as handle:
                human.update({
                    row["item_id"]: row["verdict"] for row in csv.DictReader(handle)
                    if row["rater"] == rater and row["item_id"] in matched_ids and row["verdict"] in VERDICTS
                })
        if rater == "r1":
            # The rest of the consolidated r1 CSV comes from the seed-42 sample.
            human = {item_id: verdict for item_id, verdict in human.items() if item_id <= "H050"}

        shared = model.keys() & human.keys()
        if not shared:
            print(f"  {rater}: 0 comparable verdicts ({len(human)} rated items in this run).")
            continue
        matches = sum(model[item_id] == human[item_id] for item_id in shared)
        model_only_passes = sum(model[item_id] == "correct" and human[item_id] == "incorrect" for item_id in shared)
        human_only_passes = len(shared) - matches - model_only_passes
        print(
            f"  {rater}: {matches}/{len(shared)} agree ({matches / len(shared):.1%}) | "
            f"model-only passes {model_only_passes} | human-only passes {human_only_passes} | "
            f"missing model verdicts {len(human) - len(shared)}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sample", type=Path, help="Override the path to the private sample JSON")
    parser.add_argument("--start", type=int, default=1, help="First item number, inclusive (default 1)")
    parser.add_argument("--end", type=int, default=10, help="Last item number, inclusive (default 10)")
    parser.add_argument("--temperature", type=float, default=1.0, help="Gemini sampling temperature (default 1.0)")
    parser.add_argument(
        "--prompt-dir",
        help=f"Directory under prompts/{paths.GRADER_EXPERIMENT_PROMPTS}, or version 1–4",
    )
    parser.add_argument("--adjudicator-timeout", type=int, default=300, help="Adjudicator socket timeout in seconds (default 300)")
    review_mode = parser.add_mutually_exclusive_group()
    review_mode.add_argument("--review", action="store_true", help="Review each audit and adjudicate rejected audits")
    review_mode.add_argument("--independent", action="store_true", help="Grade independently twice and adjudicate disagreements")
    parser.add_argument("--dry-run", action="store_true", help="Validate the sample without calling Vertex AI")
    args = parser.parse_args()
    if args.adjudicator_timeout < 1:
        parser.error("--adjudicator-timeout must be positive.")
    if not 1 <= args.start <= SAMPLE_SIZE:
        parser.error(f"--start must be between 1 and {SAMPLE_SIZE}.")
    if not args.start <= args.end <= SAMPLE_SIZE:
        parser.error(f"--end must be between --start ({args.start}) and {SAMPLE_SIZE}.")
    requested_dir = args.prompt_dir if args.prompt_dir is not None else ("3" if args.independent else "1")
    directory = paths.AUDIT_PROMPT_DIRS.get(requested_dir, requested_dir)
    prompt_dir = f"{paths.GRADER_EXPERIMENT_PROMPTS}/{directory}"
    if Path(directory).name != directory or directory in ("", ".", "..") or not (paths.PROMPTS / prompt_dir).is_dir():
        available = ", ".join(paths.AUDIT_PROMPT_DIRS.values())
        parser.error(f"Unknown audit prompt directory {requested_dir!r}. Choose {available}.")
    try:
        if args.independent and any(
            not any(field in llm.load_prompt(f"{prompt_dir}/{stage}_system")
                    for field in ("needs_supporting_materials", "needs_context"))
            for stage in ("audit", "review")
        ):
            parser.error("Independent grading needs both prompts to request needs_supporting_materials or needs_context.")
        if args.review and "{grader_output}" not in llm.load_prompt(f"{prompt_dir}/review_user"):
            parser.error("The review prompt must receive the audit output. Use --independent for blind grading.")
    except OSError as exc:
        parser.error(f"Could not load prompts from prompts/{prompt_dir}. {exc}")

    reference_path = paths.REPO.parent / "grader-audit" / "analysis" / "data" / BATCH / "human_rating_sample.json"
    sample_path = args.sample or reference_path
    try:
        items = load_sample_items(sample_path, args.start, args.end)
    except (OSError, ValueError) as exc:
        parser.error(f"Cannot load {sample_path}. {exc} Use --sample to select a private sample JSON.")

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    model = "gemini-4-neon"
    run_type = "audit"
    if args.independent:
        run_type = "independent_audit"
    elif args.review:
        run_type = "reviewed_audit"
    config = llm.RunConfig(
        batch=BATCH,
        model=model,
        prompt=f"{prompt_dir}/audit_user",
        system_prompt=f"{prompt_dir}/audit_system",
        run_name=f"{model}__{run_type}__run{timestamp}",
        temperature=args.temperature,
        thinking_level="HIGH",
        include_rationale=True,
        independent=args.independent,
    )
    if args.review or args.independent or directory == "reviewed-relaxed":
        config.review = llm.ReviewStage(
            "gemini-4-hydrogen", f"{prompt_dir}/review_user", f"{prompt_dir}/review_system", "HIGH"
        )
        config.adjudicator = llm.ReviewStage(
            "gemini-4-carbon", f"{prompt_dir}/adjudicator_user", f"{prompt_dir}/adjudicator_system", "HIGH",
            timeout=args.adjudicator_timeout, retries=2, stream=True,
        )
    labels_dir = paths.REPO / "data" / "labels" / "grader_experiments"
    print(
        f"{config.model} | temperature {config.temperature} | prompts/{prompt_dir} | "
        f"{len(items)} items, {items[0]['item_id']}–{items[-1]['item_id']} | {sample_path}",
        flush=True,
    )
    if config.review and config.adjudicator:
        second_role = "Independent grader B" if config.independent else "Review"
        trigger = "on disagreement or support request" if config.independent else "on rejection"
        print(
            f"{second_role} {config.review.model} ({config.review.thinking_level}) | "
            f"Adjudication {config.adjudicator.model} ({config.adjudicator.thinking_level}) {trigger} "
            f"| streaming, {config.adjudicator.timeout}s timeout",
            flush=True,
        )
    if args.dry_run:
        llm.load_prompt(config.system_prompt)
        template = llm.load_prompt(config.prompt)
        for item in items:
            llm.render_prompt(template, item, config.include_rationale, include_support=not config.independent)
        if config.review and config.adjudicator:
            llm.load_prompt(config.review.system_prompt)
            review_template = llm.load_prompt(config.review.prompt)
            llm.load_prompt(config.adjudicator.system_prompt)
            adjudicator_template = llm.load_prompt(config.adjudicator.prompt)
            for item in items:
                if config.independent:
                    llm.render_prompt(review_template, item, include_support=False)
                else:
                    llm.render_prompt(review_template, item, grader_output="{}")
                llm.render_prompt(adjudicator_template, item, grader_output="{}", reviewer_output="{}")
        return 0

    if not os.environ.get("GEMINI_KEY", "").strip():
        parser.error("Set GEMINI_KEY in the environment or the repo's .env file.")

    matched_ids = {item["item_id"] for item in items}
    if sample_path.resolve() != reference_path.resolve():
        try:
            reference_items = load_sample_items(reference_path, args.start, args.end)
        except (OSError, ValueError):
            matched_ids.clear()
        else:
            grading_fields = ("question", "scenario", "learner_answer", "reference_answer", "evaluation_criteria", "rationale")
            matched_ids = {
                item["item_id"] for item, reference in zip(items, reference_items)
                if all(item.get(field) == reference.get(field) for field in grading_fields)
            }

    name, failed = llm.run_from_config(config, items=items, labels_dir=labels_dir, progress_every=1)
    verdict_path = labels_dir / f"{name}.csv"
    print(f"Verdicts: {verdict_path}")
    print(f"Private responses: {paths.AI_RAW / config.batch / (name + '.json')}")
    print(f"Parsed {len(items) - failed}/{len(items)} verdicts.")
    if len(matched_ids) < len(items):
        print(f"Matched {len(matched_ids)}/{len(items)} items to the seed-13 sample for human comparison.")
    report_human_agreement(verdict_path, matched_ids)
    return int(failed > 0)


if __name__ == "__main__":
    raise SystemExit(main())
