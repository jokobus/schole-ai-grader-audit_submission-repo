#!/usr/bin/env python3
"""Bidirectional polished/rough RATE-style experiment. Python 3.10+, stdlib only."""

from __future__ import annotations

import argparse
import copy
from contextlib import contextmanager
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import random
import sys
import tempfile

from api import APIError, Client, grading_settings
from analysis import report
from design import DESIGN, REVIEW_FLAGS, STYLE_NAMES, direction


HERE = Path(__file__).resolve().parent
SCHEMA_VERSION = 2
DEFAULT_WORKDIR = "rate_both_run"
MODELS = ("gemini-3.5-flash", "gemini-4-neon", "gpt-5-nano", "claude-haiku-4-5")
REWRITE_MODELS = ("gemini-3.5-flash", "gemini-4-neon", "gpt-5-nano")
CONTEXT_FIELDS = ("language", "scenario", "question", "reference_answer", "rationale")
REVIEW_IDENTITY = ("original_group", "a1_style", "a2_style")
REVIEW_TEXT = ("a0", "a1", "a2", "question", "scenario", "reference_answer",
               "evaluation_criteria", "rationale")
DEFAULT_CONFIG = {
    "rewrite_model": "gemini-3.5-flash", "grader_model": "claude-haiku-4-5",
    "original_group": "both",
    "repetitions": 5, "seed": 13, "bootstrap_replicates": 2000,
    "rewrite_max_tokens": 4096, "grade_max_tokens": 900,
    "gemini_thinking_level": "LOW", "nano_reasoning_effort": "minimal",
    "grade_temperature": 0.4, "haiku_thinking_budget": 0,
    "api_timeout": 120, "max_attempts": 3,
    "gemini_tpm": 30000, "nano_tpm": 5000, "haiku_tpm": 10000,
    "google_budget_usd": 5.0, "azure_budget_usd": 5.0,
}
OPERATIONAL_KEYS = {"api_timeout", "max_attempts", "gemini_tpm", "nano_tpm",
                    "haiku_tpm", "google_budget_usd", "azure_budget_usd"}


class ExperimentError(Exception):
    """An input, saved experiment, or model output is not usable."""


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(value):
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ExperimentError("JSON contains a duplicate object field.")
        result[key] = value
    return result


def _invalid_constant(value):
    raise ExperimentError("JSON cannot contain NaN or Infinity.")


def strict_json(text):
    try:
        return json.loads(text, object_pairs_hook=_no_duplicates,
                          parse_constant=_invalid_constant)
    except (ValueError, TypeError):
        raise ExperimentError("Invalid JSON; use real JSON without Markdown or HTML escapes.") from None


def read_json(path):
    try:
        return strict_json(Path(path).expanduser().read_text(encoding="utf-8-sig"))
    except UnicodeError:
        raise ExperimentError("Input must be UTF-8 JSON.") from None


def atomic_json(path, data):
    path = Path(path)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=".writing-", delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(data, handle, ensure_ascii=False, indent=2, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def save(state, workdir):
    state["updated_at"] = now()
    state["integrity_hash"] = digest({key: value for key, value in state.items() if key != "integrity_hash"})
    atomic_json(Path(workdir) / "experiment.json", state)


@contextmanager
def run_lock(workdir):
    """OS-released advisory lock: an interrupted process does not leave a stale lock."""
    try:
        import fcntl
    except ImportError:
        raise ExperimentError("This version supports macOS and Linux (fcntl is required).") from None
    with (Path(workdir) / "run.lock").open("a+") as handle:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ExperimentError("Another process is using this work directory.") from None
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def style(value):
    return value if type(value) is int and value in (0, 1) else None


def build_items(source, original_group="both"):
    if original_group not in ("both", "polished", "rough"):
        raise ExperimentError("original_group must be both, polished, or rough.")
    if not isinstance(source, dict) or not isinstance(source.get("items"), list):
        raise ExperimentError("Input must be an object with an items array.")
    items, seen = [], set()
    for raw in source["items"]:
        if not isinstance(raw, dict):
            raise ExperimentError("Every items entry must be an object.")
        item_id = raw.get("item_id")
        if not isinstance(item_id, str) or not item_id.strip() or item_id in seen:
            raise ExperimentError("Each item_id must be a unique nonempty string.")
        seen.add(item_id)
        answer = raw.get("learner_answer")
        rating = raw.get("rating") or {}
        if not isinstance(answer, str) or not isinstance(rating, dict):
            raise ExperimentError(f"{item_id}: learner_answer must be text and rating an object.")
        context = {}
        for key in CONTEXT_FIELDS:
            value = raw.get(key, "")
            if not isinstance(value, str):
                raise ExperimentError(f"{item_id}: {key} must be text.")
            context[key] = value
        criteria = raw.get("evaluation_criteria", [])
        if not isinstance(criteria, list) or not all(isinstance(x, str) for x in criteria):
            raise ExperimentError(f"{item_id}: evaluation_criteria must be an array of strings.")
        context["evaluation_criteria"] = list(criteria)
        source_origin, reason = "original_learner_answer", None
        metadata = raw.get("_style_rewrite")
        if metadata is not None:
            if (not isinstance(metadata, dict)
                    or not isinstance(metadata.get("original_rating"), dict)
                    or not isinstance(metadata.get("original_learner_answer"), str)):
                reason = "Incomplete rewrite metadata; original text/style cannot be established."
                rating = {}
            else:
                rating = metadata["original_rating"]
                answer = metadata["original_learner_answer"]
                source_origin = "recovered_from_style_rewrite_metadata"
        original_style = style(rating.get("style"))
        if reason is None:
            if original_style is None:
                reason = "Missing or invalid original style; expected integer 0 or 1."
            elif original_group != "both" and STYLE_NAMES[original_style] != original_group:
                reason = f"Outside selected original group: {original_group}."
            elif not answer.strip():
                reason = "Empty original answer."
            elif not context["question"].strip():
                reason = "Missing question; cannot perform contextual grading."
        roles = direction(original_style) if original_style is not None else {
            "original_group": "invalid_style", "a1_style": None, "a2_style": None,
            "rough_variant": None, "polished_variant": None,
        }
        items.append({
            "item_id": item_id, "context": context,
            **roles,
            "original_style": original_style, "original_rating": copy.deepcopy(rating),
            "source_origin": source_origin, "a0": answer, "a1": None, "a2": None,
            "eligible": reason is None, "selected": False,
            "exclusion_reason": reason, "rewrite_records": {}, "output_errors": {},
            "review": {**{key: None for key in REVIEW_FLAGS}, "note": ""},
            "grades": {"a1": [], "a2": []},
        })
    return items


def load_prompts(directory):
    directory = Path(directory)
    texts = {}
    for key in ("shared", "rough", "polished", "grader"):
        text = (directory / (key + ".txt")).read_text(encoding="utf-8").strip()
        if not text:
            raise ExperimentError(f"Prompt {key}.txt is empty.")
        texts[key] = text
    return {"rough": texts["shared"] + "\n\n" + texts["rough"],
            "polished": texts["shared"] + "\n\n" + texts["polished"],
            "grader": texts["grader"]}


def get_config(args, existing=None):
    config = copy.deepcopy(existing if existing is not None else DEFAULT_CONFIG)
    supplied = {}
    for key in DEFAULT_CONFIG:
        value = getattr(args, key, None)
        if value is not None:
            supplied[key] = value
            if existing is not None and key not in OPERATIONAL_KEYS and value != existing.get(key):
                raise ExperimentError(f"{key} differs from the saved experiment. Use a new --workdir.")
            config[key] = value
    if existing is None:
        if "rewrite_max_tokens" not in supplied and config["rewrite_model"] == "gpt-5-nano":
            config["rewrite_max_tokens"] = 2048
        if "grade_max_tokens" not in supplied:
            if config["grader_model"].startswith("gemini-"):
                config["grade_max_tokens"] = 4096
            elif config["grader_model"] == "gpt-5-nano":
                config["grade_max_tokens"] = 2048
        if config["haiku_thinking_budget"]:
            if "grade_temperature" not in supplied:
                config["grade_temperature"] = 1.0
            if "grade_max_tokens" not in supplied:
                config["grade_max_tokens"] = max(900, config["haiku_thinking_budget"] + 1024)
    budget = config["haiku_thinking_budget"]
    if type(budget) is not int or budget < 0 or 0 < budget < 1024:
        raise ExperimentError("--haiku-thinking-budget must be 0 (off) or at least 1024.")
    if budget:
        if config["grader_model"] != "claude-haiku-4-5":
            raise ExperimentError("--haiku-thinking-budget requires claude-haiku-4-5 as grader.")
        if config["grade_temperature"] != 1.0:
            raise ExperimentError("Haiku extended thinking uses its default temperature: use --grade-temperature 1 or omit that option for a new experiment.")
        if config["grade_max_tokens"] <= budget:
            raise ExperimentError("--grade-max-tokens must exceed --haiku-thinking-budget and leave room for the JSON grade.")
    if config["grader_model"] != "claude-haiku-4-5" and "grade_temperature" in supplied:
        raise ExperimentError("--grade-temperature is supported here for Haiku only. Gemini and Nano use their provider sampling defaults; omit this option for them.")
    return config


def protocol_hash(config):
    return digest({key: config[key] for key in DEFAULT_CONFIG if key not in OPERATIONAL_KEYS})


def validate_state(state):
    if not isinstance(state, dict) or state.get("schema_version") != SCHEMA_VERSION:
        raise ExperimentError("Incompatible experiment.json. Use a new work directory.")
    if (not isinstance(state.get("items"), list) or not isinstance(state.get("config"), dict)
            or not isinstance(state.get("prompts"), dict)
            or not set(DEFAULT_CONFIG).issubset(state["config"])):
        raise ExperimentError("Invalid experiment checkpoint.")
    if state.get("design") != DESIGN:
        raise ExperimentError("This folder contains a different experimental design.")
    if digest(state["prompts"]) != state.get("prompt_hash"):
        raise ExperimentError("Saved prompts were edited. Start a new work directory.")
    if protocol_hash(state["config"]) != state.get("protocol_hash"):
        raise ExperimentError("Saved scientific settings were edited. Start a new work directory.")
    if digest({key: value for key, value in state.items() if key != "integrity_hash"}) != state.get("integrity_hash"):
        raise ExperimentError("Saved answers, ratings, or experiment metadata were edited. Use review/import-review for review changes; use a new work directory for a changed experiment.")
    for item in state["items"]:
        if style(item.get("original_style")) is not None:
            expected = direction(item["original_style"])
            if any(item.get(key) != value for key, value in expected.items()):
                raise ExperimentError("Saved style directions are inconsistent. Use a new work directory.")


def open_experiment(args, create=False):
    workdir = args.workdir.expanduser().resolve()
    path = workdir / "experiment.json"
    state = read_json(path) if path.exists() else None
    if state is not None:
        validate_state(state)
        state["config"] = get_config(args, state["config"])
    elif not create:
        raise ExperimentError("No experiment.json found. Run plan, then rewrite or run first.")
    source_path = getattr(args, "file", None)
    source = read_json(source_path) if source_path is not None else None
    if source is not None:
        # Check full semantic input content, including original ratings, but do not send
        # it to either API. Whitespace-only JSON formatting changes are harmless.
        source_hash = digest(source)
        if state is not None and source_hash != state["source_hash"]:
            raise ExperimentError("The input JSON changed. Use a new --workdir for changed data.")
        if state is None:
            config = get_config(args)
            items = build_items(source, config["original_group"])
            prompts = load_prompts(args.prompts_dir or HERE / "prompts")
            state = {
                "schema_version": SCHEMA_VERSION,
                "design": DESIGN,
                "created_at": now(), "updated_at": now(),
                "source_path": str(source_path.expanduser().resolve()),
                "source_hash": source_hash, "source_item_count": len(source.get("items", [])),
                "config": config, "protocol_hash": protocol_hash(config),
                "grading_settings": grading_settings(config),
                "prompts": prompts, "prompt_hash": digest(prompts),
                "prompt_source": "custom" if args.prompts_dir else "bundled",
                "selection_order": "original input order, first N initially eligible families",
                "items": items, "events": [],
            }
    if state is None:
        raise ExperimentError("An input ratings JSON is required for a new experiment.")
    # Stored prompt text is always authoritative. Detect changes to the bundled
    # files, or to explicitly supplied custom files, before any network call.
    if args.command in ("plan", "run", "rewrite", "grade"):
        prompt_dir = getattr(args, "prompts_dir", None)
        if prompt_dir is not None or state.get("prompt_source") == "bundled":
            current = load_prompts(prompt_dir or HERE / "prompts")
            if digest(current) != state["prompt_hash"]:
                raise ExperimentError("Prompts differ from the saved experiment. Use a new --workdir.")
    return state, workdir


def scope_items(state, limit, expand=False):
    # Generated failures remain in this frozen source-eligible order.
    candidates = [item for item in state["items"] if item["eligible"]]
    if not expand:
        candidates = [item for item in candidates if item["selected"]]
    scope = candidates if limit is None else candidates[:limit]
    if expand:
        for item in scope:
            item["selected"] = True
    return scope


def reviewed(item):
    return all(item["review"].get(flag) is True for flag in REVIEW_FLAGS)


def review_rejected(item):
    return any(item["review"].get(flag) is False for flag in REVIEW_FLAGS)


def has_pair(item):
    return all(isinstance(item.get(key), str) and item[key].strip() for key in ("a1", "a2"))


def grade_payload(item, variant):
    payload = {key: item["context"][key] for key in (*CONTEXT_FIELDS, "evaluation_criteria")}
    payload["learner_answer"] = item[variant]
    return payload


def parse_rewrite(text):
    data = strict_json(text)
    if not isinstance(data, dict) or data.get("status") not in ("rewritten", "unrewritable"):
        raise ExperimentError("Rewrite output must contain status rewritten or unrewritable.")
    if not isinstance(data.get("reason", ""), str):
        raise ExperimentError("Rewrite reason must be a string.")
    if data["status"] == "rewritten":
        if not isinstance(data.get("answer"), str) or not data["answer"].strip():
            raise ExperimentError("Rewritten answer must be nonempty text.")
    elif data.get("answer") is not None:
        raise ExperimentError("An unrewritable output must set answer to null.")
    elif not data.get("reason", "").strip():
        raise ExperimentError("An unrewritable output must explain why.")
    return data


def parse_grade(text):
    data = strict_json(text)
    if not isinstance(data, dict) or data.get("verdict") not in ("correct", "incorrect"):
        raise ExperimentError("Grade must have verdict correct or incorrect.")
    score = data.get("score_0_1")
    if type(score) not in (int, float) or not math.isfinite(score) or not 0 <= score <= 1:
        raise ExperimentError("Grade must have a finite numeric score_0_1 between 0 and 1.")
    if not isinstance(data.get("note"), str):
        raise ExperimentError("Grade must include a textual note.")
    return {"verdict": data["verdict"], "score_0_1": float(score), "note": data["note"]}


def parse_response(item, job_id, response, parser, state, workdir):
    try:
        return parser(response["text"])
    except (ExperimentError, KeyError, TypeError) as error:
        item["output_errors"][job_id] = {
            "cache_key": response.get("cache_key"), "time_utc": now(),
            "reason": "Invalid structured model output",
        }
        save(state, workdir)
        raise ExperimentError(
            f"{item['item_id']}: invalid model JSON. Cached output is retained locally. "
            "Use --retry-invalid to request a fresh result for this unfinished job."
        ) from None


def prepare_job(item, job_id, client, retry_invalid, state, workdir):
    error = item["output_errors"].get(job_id)
    if error is None:
        return
    if not retry_invalid:
        raise ExperimentError(f"{item['item_id']}: an invalid output is saved; use --retry-invalid.")
    if error.get("cache_key"):
        client.discard(error["cache_key"])
    state["events"].append({"time_utc": now(), "event": "retry_invalid_output", "job_id": job_id})
    del item["output_errors"][job_id]
    save(state, workdir)


def response_metadata(response):
    return {key: response.get(key) for key in ("model", "usage", "request_id", "cache_key")}


def rewrite_items(state, scope, client, workdir, retry_invalid=False):
    for item in scope:
        if item["exclusion_reason"] or review_rejected(item):
            continue
        family_id = digest(item["item_id"])[:20]
        roles = direction(item["original_style"])
        steps = (("a1", "a0", STYLE_NAMES[roles["a1_style"]]),
                 ("a2", "a1", STYLE_NAMES[roles["a2_style"]]))
        for variant, previous, prompt_name in steps:
            if item[variant] is not None:
                continue
            job_id = f"rewrite:{family_id}:{variant}"
            prepare_job(item, job_id, client, retry_invalid, state, workdir)
            response = client.rewrite(state["prompts"][prompt_name], item[previous], job_id)
            result = parse_response(item, job_id, response, parse_rewrite, state, workdir)
            item["rewrite_records"][variant] = {
                **response_metadata(response), "time_utc": now(), "job_id": job_id,
                "target_style": roles[variant + "_style"],
                "status": result["status"], "reason": result.get("reason", ""),
                "input_hash": digest(item[previous]),
                "prompt_hash": digest(state["prompts"][prompt_name]),
            }
            if result["status"] == "unrewritable":
                item["exclusion_reason"] = f"{variant}: model reported unrewritable: {result['reason']}"
                save(state, workdir)
                print(f"{item['item_id']}: excluded; {variant} is unrewritable.")
                break
            # Ignore only boundary whitespace when detecting unchanged text.
            # Internal punctuation/spacing changes may be intended presentation edits.
            item[variant] = result["answer"]
            if item[variant].strip() == item[previous].strip():
                item["exclusion_reason"] = f"{variant} is identical to {previous} apart from outer whitespace."
            save(state, workdir)
            if item["exclusion_reason"]:
                print(f"{item['item_id']}: excluded; {variant} did not change the text.")
                break
            print(f"{item['item_id']}: saved {variant} ({prompt_name}).")


def grade_items(state, scope, client, workdir, verified_only=False, retry_invalid=False):
    jobs = []
    repeats = state["config"]["repetitions"]
    for item in scope:
        if item["exclusion_reason"] or review_rejected(item) or not has_pair(item):
            continue
        if verified_only and not reviewed(item):
            continue
        for rep in range(1, repeats + 1):
            for variant in ("a1", "a2"):
                jobs.append((item, variant, rep))
    # Shuffle the complete schedule, then skip cached/saved jobs. This preserves
    # the relative order of unfinished jobs on resume and interleaves styles.
    random.Random(state["config"]["seed"]).shuffle(jobs)
    for item, variant, rep in jobs:
        matches = [x for x in item["grades"][variant] if x.get("rep") == rep]
        if len(matches) > 1:
            raise ExperimentError(f"{item['item_id']}: duplicate grading repetition in checkpoint.")
        if matches:
            parse_grade(json.dumps(matches[0], allow_nan=False))
            continue
        family_id = digest(item["item_id"])[:20]
        job_id = f"grade:{family_id}:{variant}:rep{rep}"
        prepare_job(item, job_id, client, retry_invalid, state, workdir)
        response = client.grade(state["prompts"]["grader"], grade_payload(item, variant), job_id)
        result = parse_response(item, job_id, response, parse_grade, state, workdir)
        item["grades"][variant].append({
            **result, "rep": rep, "job_id": job_id, "time_utc": now(),
            "intended_style": item[variant + "_style"],
            "verdict_0_1": int(result["verdict"] == "correct"),
            **response_metadata(response),
        })
        item["grades"][variant].sort(key=lambda x: x["rep"])
        save(state, workdir)
        # Do not print outcomes during collection: preserve review blinding.
        print(f"{item['item_id']}: saved {variant} grade {rep}/{repeats}.")


def pair_hash(item):
    return digest({key: item[key] for key in
                   ("item_id", "a0", "a1", "a2", "context", "original_style", *REVIEW_IDENTITY)})


def review_row(item):
    row = {"item_id": item["item_id"], "pair_hash": pair_hash(item),
           "a0": item["a0"], "a1": item["a1"], "a2": item["a2"]}
    row.update({key: str(item[key]) for key in REVIEW_IDENTITY})
    for key in REVIEW_TEXT:
        if key in ("a0", "a1", "a2"):
            continue
        value = item["context"].get(key, "")
        row[key] = json.dumps(value, ensure_ascii=False) if key == "evaluation_criteria" else value
    for flag in REVIEW_FLAGS:
        value = item["review"].get(flag)
        row[flag] = "" if value is None else "true" if value else "false"
    row["note"] = item["review"].get("note", "")
    return row


def export_review(state, workdir, output=None):
    path = Path(output).expanduser().resolve() if output else Path(workdir) / "review.csv"
    if path.exists():
        raise ExperimentError("Review output already exists. Choose --output with a new filename.")
    rows = [review_row(item) for item in state["items"] if item["selected"] and has_pair(item)]
    fields = ["item_id", "pair_hash", *REVIEW_IDENTITY, *REVIEW_TEXT, *REVIEW_FLAGS, "note"]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Review: {len(rows)} families exported to {path}")
    print("Edit only the four review flags (true/false/blank) and note; grades are hidden.")
    print("Check the a1_style/a2_style columns: 0 = polished; 1 = rough. Target styles depend on the original group.")


def _review_flag(value):
    clean = (value or "").strip().lower()
    if clean in ("", "null", "unknown"):
        return None
    if clean in ("true", "yes", "1"):
        return True
    if clean in ("false", "no", "0"):
        return False
    raise ExperimentError("Review flags must be true, false, or blank.")


def import_review(state, workdir, path):
    mapping = {item["item_id"]: item for item in state["items"]}
    updates, seen = [], set()
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"item_id", "pair_hash", *REVIEW_IDENTITY, *REVIEW_TEXT, *REVIEW_FLAGS, "note"}
        if not required.issubset(reader.fieldnames or []):
            raise ExperimentError("Review CSV is missing required columns. Export it with review first.")
        for row in reader:
            item_id = row.get("item_id")
            if item_id in seen or item_id not in mapping:
                raise ExperimentError("Review contains a duplicate or unknown item_id.")
            seen.add(item_id)
            item = mapping[item_id]
            if not item["selected"] or not has_pair(item) or row["pair_hash"] != pair_hash(item):
                raise ExperimentError(f"{item_id}: review is stale or belongs to another experiment.")
            expected = review_row(item)
            if any(row.get(key) != expected[key] for key in (*REVIEW_IDENTITY, *REVIEW_TEXT)):
                raise ExperimentError(f"{item_id}: answer/context/direction cells were edited. Only flags and note may change.")
            review = {flag: _review_flag(row.get(flag)) for flag in REVIEW_FLAGS}
            review["note"] = row.get("note") or ""
            updates.append((item, review))
    # Validate the whole file before applying any updates.
    for item, review in updates:
        item["review"] = review
    state["events"].append({"time_utc": now(), "event": "import_review", "families": len(updates)})
    save(state, workdir)
    print(f"Imported review decisions for {len(updates)} families.")


def show_plan(state, scope, verified_only=False):
    repeats = state["config"]["repetitions"]
    rewrite_calls = 0
    grade_calls = 0
    for item in scope:
        if item["exclusion_reason"] or review_rejected(item):
            continue
        rewrite_calls += int(item["a1"] is None) + int(item["a2"] is None)
        if not verified_only or reviewed(item):
            grade_calls += sum(max(0, repeats - len(item["grades"][v])) for v in ("a1", "a2"))
    print(f"Input items: {len(state['items'])}; initially eligible answers: "
          f"{sum(item['eligible'] for item in state['items'])}.")
    print(f"Original group filter: {state['config']['original_group']}; "
          f"eligible originally polished: {sum(item['eligible'] and item['original_style'] == 0 for item in state['items'])}; "
          f"eligible originally rough: {sum(item['eligible'] and item['original_style'] == 1 for item in state['items'])}.")
    print(f"Command scope: {len(scope)} families; cumulative study selection: "
          f"{sum(item['selected'] for item in state['items'])}.")
    print("Selected IDs: " + (", ".join(item["item_id"] for item in scope) or "none"))
    print(f"Command-scope groups: polished {sum(item['original_style'] == 0 for item in scope)}; "
          f"rough {sum(item['original_style'] == 1 for item in scope)}. The limit is TOTAL, not per group.")
    print(f"Remaining rewrite calls: at most {rewrite_calls}; remaining grading calls: "
          f"at most {grade_calls}, if all requested pairs are usable.")
    print("These are logical jobs; retries after network errors can add API requests.")
    print(f"Rewriter: {state['config']['rewrite_model']}; grader: {state['config']['grader_model']}; "
          f"repetitions per version: {repeats}.")
    effective = grading_settings(state["config"])
    print("Grading settings: " + json.dumps(effective, ensure_ascii=False, sort_keys=True))
    print("Both directions compare polished minus rough: originally polished A2-A1; originally rough A1-A2.")
    print("Rewrite inputs: answer text only. Grades: one answer and task context; human labels hidden.")
    print("Selection is a cumulative prefix, not the next N unfinished items; failed rewrites keep their slots.")


def write_and_show_reports(state, workdir, client=None):
    if client is not None:
        state["usage_summary"] = client.usage_summary()
        save(state, workdir)
    summary = report(state, workdir)
    counts = summary.get("counts", {})
    print(f"Pairs: {counts.get('complete_pairs', 0)} complete; "
          f"{counts.get('incomplete_selected_pairs', 0)} incomplete; "
          f"{counts.get('excluded_selected_pairs', 0)} excluded among selected families.")
    for key, label in (("exploratory", "Exploratory"), ("human_verified", "Human-verified")):
        result = summary.get(key) or {}
        count = result.get("n_pairs", 0)
        if not count:
            print(f"{label}: no completed usable pairs.")
            continue
        acceptance = result.get("verdict_effect_percentage_points")
        score_effect = result.get("score_effect")
        if isinstance(acceptance, (int, float)) and isinstance(score_effect, (int, float)):
            print(f"{label}: n={count}; polished-minus-rough acceptance {acceptance:+.2f} pp; "
                  f"rubric score {score_effect:+.4f}.")
        for group, group_result in result.get("by_original_group", {}).items():
            if group_result.get("n_pairs"):
                print(f"  {group}: n={group_result['n_pairs']}; "
                      f"acceptance {group_result['verdict_effect_percentage_points']:+.2f} pp; "
                      f"rubric score {group_result['score_effect']:+.4f}.")
    print(f"Reports: {Path(workdir).resolve()}")
    return summary


def positive_int(value):
    try:
        parsed = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("must be a positive integer") from None
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return parsed


def nonnegative_int(value):
    try:
        parsed = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("must be a nonnegative integer") from None
    if parsed < 0:
        raise argparse.ArgumentTypeError("must be nonnegative")
    return parsed


def positive_float(value):
    try:
        parsed = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError("must be a positive finite number") from None
    if not math.isfinite(parsed) or parsed <= 0:
        raise argparse.ArgumentTypeError("must be a positive finite number")
    return parsed


def temperature(value):
    try:
        parsed = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError("must be between 0 and 1") from None
    if not math.isfinite(parsed) or not 0 <= parsed <= 1:
        raise argparse.ArgumentTypeError("must be between 0 and 1")
    return parsed


def make_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("plan", "run", "rewrite", "grade", "report", "review", "import-review"):
        command = sub.add_parser(name)
        command.add_argument("--workdir", type=Path, default=Path(DEFAULT_WORKDIR))
        if name in ("plan", "run", "rewrite"):
            command.add_argument("file", type=Path, help="Your original human-labelled ratings JSON")
        if name in ("plan", "run", "rewrite", "grade"):
            command.add_argument("--limit", type=nonnegative_int, help="First N initially eligible families; cumulative, not next N")
            command.add_argument("--original-group", choices=("both", "polished", "rough"),
                                 help="Original labels to include (default: both). Frozen for each work directory.")
            command.add_argument("--rewrite-model", choices=REWRITE_MODELS)
            command.add_argument("--grader-model", choices=MODELS)
            command.add_argument("--repetitions", "--repeats", type=positive_int)
            command.add_argument("--seed", type=int)
            command.add_argument("--bootstrap-replicates", type=positive_int)
            command.add_argument("--rewrite-max-tokens", type=positive_int)
            command.add_argument("--grade-max-tokens", type=positive_int)
            command.add_argument("--gemini-thinking-level", choices=("LOW", "MEDIUM", "HIGH"))
            command.add_argument("--nano-reasoning-effort", choices=("minimal", "low", "medium", "high"))
            command.add_argument("--grade-temperature", type=temperature,
                                 help="Haiku without extended thinking: default 0.3. Thinking mode uses its provider default (configuration 1).")
            command.add_argument("--haiku-thinking-budget", type=nonnegative_int,
                                 help="0 = off (default); >=1024 enables Haiku extended thinking. New experiments automatically allow its default temperature and a larger output cap.")
            command.add_argument("--prompts-dir", type=Path)
            command.add_argument("--api-timeout", type=positive_float)
            command.add_argument("--max-attempts", type=positive_int)
            command.add_argument("--gemini-tpm", type=positive_int)
            command.add_argument("--nano-tpm", type=positive_int)
            command.add_argument("--haiku-tpm", type=positive_int)
            command.add_argument("--google-budget-usd", type=positive_float)
            command.add_argument("--azure-budget-usd", type=positive_float)
            command.add_argument("--verified-only", action="store_true")
            command.add_argument("--retry-invalid", action="store_true",
                                 help="Discard invalid cached structured outputs and request fresh ones")
        if name == "review":
            command.add_argument("--output", type=Path)
        if name == "import-review":
            command.add_argument("review_file", type=Path)
    return parser


def main(argv=None, client_factory=Client):
    args = make_parser().parse_args(argv)
    state = None
    client = None
    workdir = args.workdir.expanduser().resolve()
    try:
        if args.command == "plan":
            state, workdir = open_experiment(args, create=True)
            scope = scope_items(state, args.limit, expand=True)
            show_plan(state, scope, args.verified_only)
            print("Plan only: no files written, API requests made, or keys read.")
            return 0
        if args.command in ("run", "rewrite"):
            source_path = args.file.expanduser().resolve()
            if source_path.is_relative_to(workdir):
                raise ExperimentError("Keep the input JSON outside --workdir to protect it from generated files.")
        workdir.mkdir(parents=True, exist_ok=True)
        ignore_file = workdir / ".gitignore"
        if not ignore_file.exists():
            ignore_file.write_text("# Generated learner data, API responses, and usage records.\n*\n", encoding="utf-8")
        with run_lock(workdir):
            state, workdir = open_experiment(args, create=args.command in ("run", "rewrite"))
            if args.command in ("run", "rewrite", "grade"):
                scope = scope_items(state, args.limit, expand=args.command != "grade")
                save(state, workdir)
                show_plan(state, scope, args.verified_only)
                if args.command == "run" and not args.verified_only:
                    print("Unreviewed pairs may be graded. Their results are exploratory until human review.")
                client = client_factory(workdir, state["config"])
                try:
                    if args.command in ("run", "rewrite"):
                        rewrite_items(state, scope, client, workdir, args.retry_invalid)
                    if args.command in ("run", "grade"):
                        grade_items(state, scope, client, workdir, args.verified_only, args.retry_invalid)
                finally:
                    write_and_show_reports(state, workdir, client)
            elif args.command == "review":
                export_review(state, workdir, args.output)
            elif args.command == "import-review":
                import_review(state, workdir, args.review_file)
                write_and_show_reports(state, workdir)
            elif args.command == "report":
                write_and_show_reports(state, workdir)
        return 0
    except KeyboardInterrupt:
        print("Stopped by keyboard. Completed requests are saved; repeat the same command to resume.", file=sys.stderr)
        return 130
    except (ExperimentError, APIError, OSError, ValueError) as error:
        # Errors raised by the client never contain credentials or response bodies.
        print(f"Stopped: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
