#!/usr/bin/env python3
from __future__ import annotations

import argparse
import copy
from pathlib import Path
import sys

import rate_experiment as exp
from api import APIError, Client, grading_settings


def selected_fingerprint(state):
    # Fingerprint the exact texts, context, intended styles and selected slots.
    # Review decisions and new grades may change, but the texts may not.
    return exp.digest([
        {
            "item_id": item["item_id"],
            "selected": item["selected"],
            "eligible": item["eligible"],
            "pair_hash": exp.pair_hash(item) if item["selected"] else None,
        }
        for item in state["items"]
    ])


def make_fork(source, source_dir, thinking_level, budget, grade_max_tokens):
    exp.validate_state(source)
    old_config = source["config"]
    if old_config["grader_model"] != "gemini-4-neon":
        raise exp.ExperimentError("The source must use gemini-4-neon as its grader.")

    state = copy.deepcopy(source)
    source_selected = [item for item in state["items"] if item["selected"]]
    if not source_selected:
        raise exp.ExperimentError("The source has no selected answer families.")
    usable = [item for item in source_selected if exp.has_pair(item)
              and not item["exclusion_reason"] and not exp.review_rejected(item)]
    if not usable:
        raise exp.ExperimentError("No usable saved rewrite pairs are available in the source.")

    # No previous grades, grading errors, or spending are inherited.
    # Rewrite texts, records, original ratings, and review decisions are preserved.
    incomplete = 0
    for item in state["items"]:
        item["grades"] = {"a1": [], "a2": []}
        item["output_errors"] = {
            key: value for key, value in item["output_errors"].items()
            if not key.startswith("grade:")
        }
        if item["selected"] and not item["exclusion_reason"] and not exp.has_pair(item):
            item["exclusion_reason"] = "No complete rewrite pair in source snapshot; regrading only."
            incomplete += 1

    config = state["config"]
    config["gemini_thinking_level"] = thinking_level
    config["google_budget_usd"] = (exp.DEFAULT_CONFIG["google_budget_usd"]
                                  if budget is None else budget)
    if grade_max_tokens is not None:
        config["grade_max_tokens"] = grade_max_tokens
    state["protocol_hash"] = exp.protocol_hash(config)
    state["grading_settings"] = grading_settings(config)
    state["created_at"] = exp.now()
    # Keep the exact source prompt, not the possibly edited local prompt files.
    state["prompt_source"] = "saved_source_snapshot"
    state["selection_order"] = "Frozen source selection in original input order; grade only."
    state.pop("usage_summary", None)
    state.pop("integrity_hash", None)
    state["regrade_source"] = {
        "source_workdir": str(source_dir),
        "source_integrity_hash": source["integrity_hash"],
        "source_protocol_hash": source["protocol_hash"],
        "source_prompt_hash": source["prompt_hash"],
        "source_config": copy.deepcopy(old_config),
        "source_rewrite_thinking_level": old_config["gemini_thinking_level"],
        "new_grading_thinking_level": thinking_level,
        "source_selected_families": len(source_selected),
        "usable_saved_pairs": len(usable),
        "missing_rewrite_pairs_excluded": incomplete,
        "fixed_pair_fingerprint": selected_fingerprint(state),
        "note": "The shared gemini_thinking_level in this NEW state applies only to grading; all rewrite texts were generated under the source configuration. No rewrites are requested by this script.",
    }
    state["events"] = [{"time_utc": exp.now(), "event": "fork_for_fixed_regrading",
                        "source_integrity_hash": source["integrity_hash"]}]
    return state


def show_reports(state, workdir, client=None):
    result = exp.write_and_show_reports(state, workdir, client)
    result["regrade_source"] = copy.deepcopy(state["regrade_source"])
    result["interpretation_notes"].append(
        "This run reuses frozen source rewrites. The current thinking level applies only to new grading calls.")
    exp.atomic_json(workdir / "summary.json", result)
    return result


def main(argv=None, client_factory=Client):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True,
                        help="Original RATE work directory containing experiment.json")
    parser.add_argument("--workdir", type=Path, required=True,
                        help="Separate destination directory for the new grades")
    parser.add_argument("--thinking-level", choices=("LOW", "MEDIUM", "HIGH"),
                        help="Default HIGH for a new fork; frozen after creation")
    parser.add_argument("--grader-prompt", type=Path,
                        help="Replacement grading prompt; frozen after creation")
    parser.add_argument("--limit", type=exp.nonnegative_int,
                        help="First N originally selected families; cumulative, including excluded slots")
    parser.add_argument("--google-budget-usd", type=exp.positive_float,
                        help="Cumulative estimated Google budget for this new run; default $5")
    parser.add_argument("--grade-max-tokens", type=exp.positive_int,
                        help="Optional output cap on a new fork; otherwise inherit the source cap")
    parser.add_argument("--api-timeout", type=exp.positive_float)
    parser.add_argument("--verified-only", action="store_true")
    parser.add_argument("--retry-invalid", action="store_true")
    parser.add_argument("--prepare-only", action="store_true",
                        help="Create/inspect the fork, without any API requests")
    args = parser.parse_args(argv)
    source_dir = args.source.expanduser().resolve()
    workdir = args.workdir.expanduser().resolve()

    try:
        if (source_dir == workdir or workdir.is_relative_to(source_dir)
                or source_dir.is_relative_to(workdir)):
            raise exp.ExperimentError("Use distinct, non-nested source and output directories.")
        workdir.mkdir(parents=True, exist_ok=True)
        with exp.run_lock(workdir):
            checkpoint = workdir / "experiment.json"
            if checkpoint.exists():
                state = exp.read_json(checkpoint)
                exp.validate_state(state)
                provenance = state.get("regrade_source")
                if not provenance or provenance["source_workdir"] != str(source_dir):
                    raise exp.ExperimentError("This work directory is not a regrading fork of the specified source.")
                if selected_fingerprint(state) != provenance["fixed_pair_fingerprint"]:
                    raise exp.ExperimentError("Frozen source texts or selection changed. Use a new fork.")
                if (state["config"]["gemini_thinking_level"] != provenance["new_grading_thinking_level"]
                        or state["config"]["grader_model"] != "gemini-4-neon"
                        or state["prompt_hash"] != provenance.get("new_prompt_hash", provenance["source_prompt_hash"])):
                    raise exp.ExperimentError("The saved grading configuration is inconsistent with the fork.")
                if args.grader_prompt is not None:
                    requested = args.grader_prompt.read_text(encoding="utf-8").strip()
                    if requested != state["prompts"]["grader"]:
                        raise exp.ExperimentError("Grader prompt is frozen. Use a new --workdir.")
                if args.thinking_level is not None and args.thinking_level != state["config"]["gemini_thinking_level"]:
                    raise exp.ExperimentError("Thinking level is frozen. Use a new --workdir.")
                if args.grade_max_tokens is not None:
                    old_cap = state["config"]["grade_max_tokens"]

                    if args.grade_max_tokens < old_cap:
                        raise exp.ExperimentError("Cannot decrease the token cap.")

                    if args.grade_max_tokens > old_cap:
                        state["config"]["grade_max_tokens"] = args.grade_max_tokens
                        state["protocol_hash"] = exp.protocol_hash(state["config"])

                        state["events"].append({
                            "time_utc": exp.now(),
                            "event": "increase_grade_token_cap",
                            "old_cap": old_cap,
                            "new_cap": args.grade_max_tokens
                        })
            else:
                if any(p.name not in ("run.lock", ".gitignore") for p in workdir.iterdir()):
                    raise exp.ExperimentError("Destination is not empty. Choose a new --workdir.")
                if not (source_dir / "experiment.json").is_file():
                    raise exp.ExperimentError("Source experiment.json was not found.")
                with exp.run_lock(source_dir):
                    source = exp.read_json(source_dir / "experiment.json")
                state = make_fork(source, source_dir, args.thinking_level or "HIGH",
                                  args.google_budget_usd, args.grade_max_tokens)
                if args.grader_prompt is not None:
                    new_prompt = args.grader_prompt.read_text(encoding="utf-8").strip()
                    if not new_prompt:
                        raise exp.ExperimentError("Grader prompt is empty.")
                    state["prompts"]["grader"] = new_prompt
                    state["prompt_hash"] = exp.digest(state["prompts"])
                    state["prompt_source"] = "custom_grader_prompt"
                    state["regrade_source"]["grader_prompt_path"] = str(args.grader_prompt.resolve())
                state["regrade_source"]["new_prompt_hash"] = state["prompt_hash"]
                state["regrade_source"]["grader_prompt_changed"] = (state["prompts"]["grader"] != source["prompts"]["grader"])

            if args.google_budget_usd is not None:
                state["config"]["google_budget_usd"] = args.google_budget_usd
            if args.api_timeout is not None:
                state["config"]["api_timeout"] = args.api_timeout
            ignore = workdir / ".gitignore"
            if not ignore.exists():
                ignore.write_text("# Generated learner data and model responses.\n*\n", encoding="utf-8")
            exp.save(state, workdir)
            exp.validate_state(state)
            exp.atomic_json(workdir / "regrade_provenance.json", state["regrade_source"])
            scope = exp.scope_items(state, args.limit, expand=False)
            print("Fixed rewrites: no rewriting calls will be made.")
            print("Source rewrite thinking level:", state["regrade_source"]["source_rewrite_thinking_level"])
            print("New grading thinking level:", state["config"]["gemini_thinking_level"])
            print("Grader prompt source:", state["prompt_source"])
            print("Grader prompt hash:", exp.digest(state["prompts"]["grader"]))
            exp.show_plan(state, scope, args.verified_only)
            if args.prepare_only:
                show_reports(state, workdir)
                print("Prepared only: no paid API requests were made.")
                return 0

            client = client_factory(workdir, state["config"])
            try:
                exp.grade_items(state, scope, client, workdir, args.verified_only, args.retry_invalid)
            finally:
                show_reports(state, workdir, client)
        return 0
    except KeyboardInterrupt:
        print("Stopped by keyboard. Completed grades are saved; repeat the command to resume.", file=sys.stderr)
        return 130
    except (exp.ExperimentError, APIError, OSError, ValueError, KeyError, TypeError) as error:
        print(f"Stopped: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
