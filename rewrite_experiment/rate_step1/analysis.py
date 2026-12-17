from __future__ import annotations

from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import random
import statistics
import tempfile

from design import DESIGN, REVIEW_FLAGS, STYLE_NAMES, direction


EPSILON = 1e-12
REVIEW_FIELDS = REVIEW_FLAGS
ORIGINAL_GROUPS = ("originally_polished", "originally_rough")
PAIR_FIELDS = [
    "item_id", "original_style", "original_group", "selected", "eligible", "analysis_status",
    "validation_status", "exclusion_reason", "validation_note", "language",
    "question", "scenario", "cluster_id", "human_verdict", "human_score_0_1",
    "original_answer", "a1_answer", "a2_answer", "a1_style", "a2_style",
    "rough_variant", "polished_variant", "rough_answer", "polished_answer",
    *REVIEW_FIELDS,
    "target_repetitions", "rough_valid_repetitions", "polished_valid_repetitions",
    "grade_validation_errors", "rough_verdicts", "polished_verdicts",
    "rough_scores", "polished_scores", "rough_notes", "polished_notes",
    "rough_mean_verdict", "polished_mean_verdict", "verdict_difference",
    "verdict_difference_percentage_points", "rough_mean_score",
    "polished_mean_score", "score_difference", "absolute_score_difference",
    "rough_score_std", "polished_score_std", "rough_correct_count",
    "polished_correct_count", "rough_majority_verdict", "polished_majority_verdict",
    "rough_verdict_unanimous", "polished_verdict_unanimous",
    "rough_pairwise_repeat_disagreement", "polished_pairwise_repeat_disagreement",
    "cross_style_verdict_disagreement", "mean_verdict_changed", "mean_score_changed",
]
GRADE_FIELDS = [
    "item_id", "original_style", "original_group", "variant", "intended_style",
    "rep", "verdict", "score_0_1",
    "note", "model", "request_id", "cache_key", "included_in_target",
    "validation_error",
]
CONSISTENCY_FIELDS = [
    "item_id", "original_style", "original_group", "variant", "intended_style", "analysis_status",
    "validation_status", "target_repetitions", "valid_repetitions",
    "correct_count", "incorrect_count", "mean_verdict", "majority_verdict",
    "verdict_unanimous", "pairwise_repeat_disagreement", "mean_score", "score_std",
]


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def _mean(values):
    return math.fsum(values) / len(values) if values else None


def _json_cell(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _safe_value(value):
    """Keep diagnostics serializable without silently accepting nonfinite scores."""
    if type(value) is float and not math.isfinite(value):
        return str(value)
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def _atomic_write(path, writer, encoding="utf-8", newline=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding=encoding, newline=newline, dir=path.parent,
            prefix=".report-", delete=False
        ) as stream:
            temporary = Path(stream.name)
            writer(stream)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _write_csv(path, fields, rows):
    def write(stream):
        output = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        output.writeheader()
        for row in rows:
            output.writerow({key: _safe_value(row.get(key)) for key in fields})
    _atomic_write(path, write, encoding="utf-8-sig", newline="")


def _grade_error(grade):
    if not isinstance(grade, dict):
        return "Grade is not an object."
    if type(grade.get("rep")) is not int or grade["rep"] < 1:
        return "Repetition ID must be a positive integer."
    if grade.get("verdict") not in ("correct", "incorrect"):
        return "Missing or invalid verdict."
    if not _number(grade.get("score_0_1")) or not 0 <= grade["score_0_1"] <= 1:
        return "Score must be a finite number from 0 to 1."
    if not isinstance(grade.get("note", ""), str):
        return "Grade note must be text."
    return None


def _grades(item, variant, repetitions, mapping):
    group = item.get("grades") or {}
    values = group.get(variant, []) if isinstance(group, dict) else []
    if not isinstance(values, list):
        return {"complete": False, "ordered": [], "errors": [f"{variant}: grades must be a list."], "rows": []}
    seen = Counter(g.get("rep") for g in values if isinstance(g, dict) and type(g.get("rep")) is int)
    mapped, errors, rows = {}, [], []
    for grade in values:
        error = _grade_error(grade)
        value = grade if isinstance(grade, dict) else {}
        rep = value.get("rep")
        target = type(rep) is int and 1 <= rep <= repetitions
        if type(rep) is int and seen[rep] > 1:
            error = "Duplicate repetition ID."
        if error and (target or type(rep) is not int or rep < 1):
            errors.append(f"{variant} repetition {rep!r}: {error}")
        if not error and target:
            mapped[rep] = value
        row = {key: value.get(key) for key in GRADE_FIELDS}
        row.update(item_id=item.get("item_id", ""), variant=variant,
                   original_style=item.get("original_style"),
                   original_group=mapping["original_group"],
                   intended_style=mapping[f"{variant}_style"],
                   included_in_target=bool(target and not error), validation_error=error or "")
        rows.append(row)
    ordered = [mapped[rep] for rep in range(1, repetitions + 1) if rep in mapped]
    return {"complete": not errors and len(ordered) == repetitions,
            "ordered": ordered, "errors": errors, "rows": rows}


def _variant_statistics(grades, repetitions):
    if not grades["complete"]:
        return None
    ordered = grades["ordered"]
    scores = [float(g["score_0_1"]) for g in ordered]
    verdicts = [g["verdict"] for g in ordered]
    correct = sum(v == "correct" for v in verdicts)
    majority = "correct" if correct * 2 > repetitions else "incorrect" if correct * 2 < repetitions else "tie"
    disagreement = 2 * correct * (repetitions - correct) / (repetitions * (repetitions - 1)) if repetitions > 1 else None
    return {"scores": scores, "verdicts": verdicts,
            "notes": [g.get("note", "") for g in ordered],
            "mean_score": _mean(scores), "mean_verdict": correct / repetitions,
            "score_std": statistics.stdev(scores) if repetitions > 1 else None,
            "correct_count": correct, "incorrect_count": repetitions - correct,
            "majority_verdict": majority,
            "verdict_unanimous": correct in (0, repetitions) if repetitions > 1 else None,
            "pairwise_repeat_disagreement": disagreement}


def _cluster_id(item):
    context = item.get("context") or {}
    question = context.get("question", "") if isinstance(context, dict) else ""
    scenario = context.get("scenario", "") if isinstance(context, dict) else ""
    if isinstance(question, str) and question.strip():
        raw = _json_cell([question, scenario if isinstance(scenario, str) else ""])
        return "question_" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:20]
    return "item_" + str(item.get("item_id", ""))


def _record(item, repetitions, threshold, original_group="both"):
    try:
        mapping = direction(item.get("original_style"))
    except ValueError:
        mapping = {"original_group": "invalid_style", "a1_style": None,
                   "a2_style": None, "rough_variant": None, "polished_variant": None}
    valid_style = mapping["original_group"] != "invalid_style"
    in_requested_group = original_group == "both" or mapping["original_group"] == "originally_" + original_group
    context = item.get("context") or {}
    if not isinstance(context, dict):
        context = {}
    original = item.get("original_rating") or {}
    if not isinstance(original, dict):
        original = {}
    review = item.get("review") or {}
    if not isinstance(review, dict):
        review = {}
    reviewed = [review.get(field) for field in REVIEW_FIELDS]
    verified = all(value is True for value in reviewed)
    failed = [field for field in REVIEW_FIELDS if review.get(field) is False]
    validation_status = "human_verified" if verified else "human_rejected" if failed else "partially_reviewed" if any(v is True for v in reviewed) else "unreviewed"
    eligible = item.get("eligible") is True and valid_style and in_requested_group
    selected = item.get("selected") is True
    reason = item.get("exclusion_reason") or None
    if failed:
        human_reason = "Human review rejected: " + ", ".join(failed) + "."
        reason = (str(reason) + " " + human_reason) if reason else human_reason
    if not valid_style:
        reason = reason or "Original style must be integer 0 (polished) or 1 (rough)."
    elif not in_requested_group:
        reason = reason or f"Original style is outside the requested {original_group} group."
    elif not isinstance(item.get("a0"), str) or not item["a0"].strip():
        reason = reason or "Original answer is empty or invalid."
    a0, a1, a2 = (item.get(version) for version in ("a0", "a1", "a2"))
    if isinstance(a0, str) and isinstance(a1, str) and a0.strip() == a1.strip():
        reason = reason or "First rewrite is unchanged; the requested style intervention was not demonstrated."
    if isinstance(a1, str) and isinstance(a2, str) and a1.strip() == a2.strip():
        reason = reason or "Reverse rewrite is unchanged; the requested style intervention was not demonstrated."
    # A2 == A0 is allowed. A true reverse rewrite may restore the original wording.
    have_rewrites = all(isinstance(value, str) and value.strip() for value in (a1, a2))
    parsed = {version: _grades(item, version, repetitions, mapping) for version in ("a1", "a2")}
    stats = {version: _variant_statistics(parsed[version], repetitions) for version in parsed}
    complete = bool(have_rewrites and all(stats.values()))
    if not selected:
        status = "not_selected" if eligible else "ineligible"
    elif not eligible or reason:
        status = "excluded"
    elif not have_rewrites:
        status = "awaiting_rewrite"
    elif not complete:
        status = "awaiting_grades"
    else:
        status = "complete_verified" if verified else "complete_unreviewed"
    analyzed = status.startswith("complete_")
    rough, polished = stats.get(mapping["rough_variant"]), stats.get(mapping["polished_variant"])
    verdict_difference = polished["mean_verdict"] - rough["mean_verdict"] if analyzed else None
    score_difference = polished["mean_score"] - rough["mean_score"] if analyzed else None
    cross_disagreement = (polished["mean_verdict"] * (1 - rough["mean_verdict"]) +
                          rough["mean_verdict"] * (1 - polished["mean_verdict"])) if analyzed else None
    row = {
        "item_id": item.get("item_id", ""), "original_style": item.get("original_style"),
        **mapping,
        "selected": selected, "eligible": eligible, "analysis_status": status,
        "validation_status": validation_status, "exclusion_reason": reason or "",
        "validation_note": review.get("note", ""), "language": context.get("language", ""),
        "question": context.get("question", ""), "scenario": context.get("scenario", ""),
        "cluster_id": _cluster_id(item), "human_verdict": original.get("verdict"),
        "human_score_0_1": original.get("score_0_1"), "original_answer": a0,
        "a1_answer": a1, "a2_answer": a2,
        "rough_answer": item.get(mapping["rough_variant"]),
        "polished_answer": item.get(mapping["polished_variant"]),
        "target_repetitions": repetitions,
        "rough_valid_repetitions": len(parsed[mapping["rough_variant"]]["ordered"]) if valid_style else None,
        "polished_valid_repetitions": len(parsed[mapping["polished_variant"]]["ordered"]) if valid_style else None,
        "grade_validation_errors": _json_cell(parsed["a1"]["errors"] + parsed["a2"]["errors"]),
        "verdict_difference": verdict_difference,
        "verdict_difference_percentage_points": 100 * verdict_difference if analyzed else None,
        "score_difference": score_difference,
        "absolute_score_difference": abs(score_difference) if analyzed else None,
        "cross_style_verdict_disagreement": cross_disagreement,
        "mean_verdict_changed": abs(verdict_difference) > EPSILON if analyzed else None,
        "mean_score_changed": abs(score_difference) > threshold + EPSILON if analyzed else None,
    }
    row.update({field: review.get(field) for field in REVIEW_FIELDS})
    for name, values in (("rough", rough), ("polished", polished)):
        for key in ("verdicts", "scores", "notes"):
            row[f"{name}_{key}"] = _json_cell(values[key]) if values else "[]"
        for key in ("mean_verdict", "mean_score", "score_std", "correct_count",
                    "majority_verdict", "verdict_unanimous", "pairwise_repeat_disagreement"):
            row[f"{name}_{key}"] = values[key] if values else None
    return {"item": item, "row": row, "selected": selected, "eligible": eligible,
            "analyzed": analyzed, "verified": verified, "parsed": parsed, "stats": stats,
            "mapping": mapping}


def _quantile(values, probability):
    ordered = sorted(values)
    position = (len(ordered) - 1) * probability
    lower, upper = math.floor(position), math.ceil(position)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def _interval(values, percentage_points=False):
    if not values:
        return None
    lower, upper = _quantile(values, 0.025), _quantile(values, 0.975)
    result = {"lower": lower, "upper": upper,
              "degenerate": abs(upper - lower) <= EPSILON}
    if percentage_points:
        result.update(lower_percentage_points=100 * lower, upper_percentage_points=100 * upper)
    return result


def _bootstrap(records, repetitions, seed):
    groups = defaultdict(list)
    for record in records:
        groups[record["row"]["cluster_id"]].append(record["row"])
    clusters = list(groups.values())
    if len(clusters) < 2:
        return None, None, len(clusters)
    rng = random.Random(seed)
    verdicts, scores = [], []
    for _ in range(repetitions):
        chosen = [row for _ in clusters for row in rng.choice(clusters)]
        verdicts.append(_mean([row["verdict_difference"] for row in chosen]))
        scores.append(_mean([row["score_difference"] for row in chosen]))
    return _interval(verdicts, True), _interval(scores), len(clusters)


def _descriptive(records):
    rows = [record["row"] for record in records]
    result = {"n_pairs": len(rows)}
    for name in ("rough", "polished"):
        result[f"{name}_mean_verdict"] = _mean([row[f"{name}_mean_verdict"] for row in rows])
        result[f"{name}_mean_score"] = _mean([row[f"{name}_mean_score"] for row in rows])
    result["verdict_effect"] = _mean([row["verdict_difference"] for row in rows])
    result["verdict_effect_percentage_points"] = 100 * result["verdict_effect"] if rows else None
    result["score_effect"] = _mean([row["score_difference"] for row in rows])
    result["mean_absolute_score_difference"] = _mean([row["absolute_score_difference"] for row in rows])
    result["changed_mean_verdict_pairs"] = sum(row["mean_verdict_changed"] for row in rows)
    result["changed_mean_score_pairs"] = sum(row["mean_score_changed"] for row in rows)
    result["changed_score_with_unchanged_mean_verdict_pairs"] = sum(
        row["mean_score_changed"] and not row["mean_verdict_changed"] for row in rows)
    return result


def _summary(records, bootstrap_replicates, seed, include_groups=True):
    result = _descriptive(records)
    verdict_ci, score_ci, clusters = _bootstrap(records, bootstrap_replicates, seed)
    result.update(n_clusters=clusters, verdict_effect_ci_95=verdict_ci,
                  score_effect_ci_95=score_ci)
    result["consistency"] = {}
    for name in ("rough", "polished"):
        rows = [record["row"] for record in records]
        sds = [row[f"{name}_score_std"] for row in rows if row[f"{name}_score_std"] is not None]
        unanimity = [int(row[f"{name}_verdict_unanimous"]) for row in rows if row[f"{name}_verdict_unanimous"] is not None]
        repeat_disagreement = [row[f"{name}_pairwise_repeat_disagreement"] for row in rows if row[f"{name}_pairwise_repeat_disagreement"] is not None]
        result["consistency"][name] = {
            "mean_within_version_score_std": _mean(sds),
            "fraction_unanimous_verdicts": _mean(unanimity),
            "mean_pairwise_repeat_disagreement": _mean(repeat_disagreement),
            "majority_verdict_counts": dict(Counter(row[f"{name}_majority_verdict"] for row in rows)),
        }
    result["consistency"]["cross_style_verdict_disagreement"] = _mean(
        [record["row"]["cross_style_verdict_disagreement"] for record in records])
    result["by_language"] = {}
    result["by_human_verdict"] = {}
    by_language, by_verdict = defaultdict(list), defaultdict(list)
    for record in records:
        by_language[str(record["row"]["language"] or "unspecified")].append(record)
        value = record["row"]["human_verdict"]
        by_verdict[value if value in ("correct", "incorrect") else "unlabelled"].append(record)
    for label, values in sorted(by_language.items()):
        result["by_language"][label] = _descriptive(values)
    for label, values in sorted(by_verdict.items()):
        result["by_human_verdict"][label] = _descriptive(values)
    if include_groups:
        result["by_original_group"] = {
            group: _summary(
                [record for record in records if record["row"]["original_group"] == group],
                bootstrap_replicates, seed, include_groups=False)
            for group in ORIGINAL_GROUPS
        }
    result["limitations"] = []
    if clusters < 2:
        result["limitations"].append("Fewer than two question clusters; confidence intervals are not estimated.")
    if any(interval and interval["degenerate"] for interval in (verdict_ci, score_ci)):
        result["limitations"].append("A degenerate bootstrap interval reflects the observed data; it does not establish invariance or absence of rare grading differences.")
    if any(not record["verified"] for record in records):
        result["limitations"].append("Includes pairs without complete human validation of content preservation and both target styles.")
    return result


def _counts(records):
    selected = [record for record in records if record["selected"]]
    completed = [record for record in records if record["analyzed"]]
    return {
        "source_items": len(records),
        "initially_eligible": sum(record["eligible"] for record in records),
        "initially_ineligible": sum(not record["eligible"] for record in records),
        "selected_families": len(selected),
        "eligible_not_selected": sum(record["eligible"] and not record["selected"] for record in records),
        "complete_pairs": len(completed),
        "incomplete_selected_pairs": sum(record["row"]["analysis_status"] in ("awaiting_rewrite", "awaiting_grades") for record in selected),
        "excluded_selected_pairs": sum(record["row"]["analysis_status"] == "excluded" for record in selected),
        "human_verified_complete_pairs": sum(record["verified"] for record in completed),
    }


def _observed_model_versions(items):
    versions = {"rewrite": set(), "grade": set()}
    for item in items:
        rewrites = item.get("rewrite_records") or {}
        if isinstance(rewrites, dict):
            for variant in ("a1", "a2"):
                record = rewrites.get(variant)
                model = record.get("model") if isinstance(record, dict) else None
                if isinstance(model, str) and model.strip():
                    versions["rewrite"].add(model.strip())
        grades = item.get("grades") or {}
        if isinstance(grades, dict):
            for variant in ("a1", "a2"):
                values = grades.get(variant, [])
                if isinstance(values, list):
                    for record in values:
                        model = record.get("model") if isinstance(record, dict) else None
                        if isinstance(model, str) and model.strip():
                            versions["grade"].add(model.strip())
    return {role: sorted(values) for role, values in versions.items()}


def report(state, workdir):
    """Write reports atomically and return their JSON summary.

    Incomplete pairs never receive imputed grades. Every stored grade row is
    retained in grades.csv, including extra repetitions and unselected items,
    but only the requested IDs 1..R from complete eligible pairs enter estimates.
    """
    config = state.get("config", {})
    repetitions = config.get("repetitions", 5)
    bootstrap_replicates = config.get("bootstrap_replicates", 2000)
    seed = config.get("seed", 13)
    threshold = config.get("score_diff_threshold", 0.0)
    original_group = config.get("original_group", "both")
    if type(repetitions) is not int or repetitions < 1:
        raise ValueError("repetitions must be a positive integer.")
    if type(bootstrap_replicates) is not int or bootstrap_replicates < 1:
        raise ValueError("bootstrap_replicates must be a positive integer.")
    if type(seed) is not int:
        raise ValueError("seed must be an integer.")
    if not _number(threshold) or not 0 <= threshold <= 1:
        raise ValueError("score_diff_threshold must be a finite number from 0 to 1.")
    if original_group not in ("both", "polished", "rough"):
        raise ValueError("original_group must be both, polished, or rough.")
    items = state.get("items")
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        raise ValueError("State items must be a list of objects.")
    records = [_record(item, repetitions, threshold, original_group) for item in items]
    selected = [record for record in records if record["selected"]]
    completed = [record for record in records if record["analyzed"]]
    verified = [record for record in completed if record["verified"]]
    status_counts = Counter(record["row"]["analysis_status"] for record in records)
    observed_versions = _observed_model_versions(items)
    counts = _counts(records)
    counts["by_original_group"] = {
        group: _counts([record for record in records if record["row"]["original_group"] == group])
        for group in (*ORIGINAL_GROUPS, "invalid_style")
    }
    summary = {
        "schema_version": 2,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "design": DESIGN,
        "effect_direction": "polished_minus_rough",
        "style_labels": {str(label): name for label, name in STYLE_NAMES.items()},
        "original_group_filter": original_group,
        "rewrite_directions": {mapping["original_group"]: mapping for mapping in map(direction, STYLE_NAMES)},
        "estimand": "Mean within-family polished-minus-rough grading difference for the selected successful subset of originally polished and/or originally rough answer families with completed, unrejected rewrite pairs. This is conditional on selection, rewriting success, and the fixed grading protocol.",
        "aggregation": {
            "unit": "answer_family",
            "within_family": "Average the requested repeated grades separately for each version, then subtract rough from polished.",
            "overall": "Arithmetic mean of the per-family polished-minus-rough differences. Original groups are weighted by their numbers of completed families in the analysis subset.",
            "by_original_group": "Report each original group separately with the same polished-minus-rough orientation and question-cluster bootstrap.",
        },
        "score_semantics": "Partial substantive rubric credit on a 0-1 scale, not model confidence.",
        "repetitions_per_version": repetitions,
        "rewrite_model": config.get("rewrite_model"),
        "grader_model": config.get("grader_model"),
        "configuration": {
            "settings": dict(config),
            "prompt_hash": state.get("prompt_hash"),
            "protocol_hash": state.get("protocol_hash"),
            "selection_order": state.get("selection_order"),
        },
        "observed_model_versions": observed_versions,
        "limitations": [
            f"More than one returned {role} model identifier was observed: "
            + ", ".join(versions)
            + ". A provider alias may have changed its underlying model; inspect provenance before pooling results."
            for role, versions in observed_versions.items() if len(versions) > 1
        ],
        "score_difference_threshold": threshold,
        "threshold_note": "A descriptive CSV filter only; not a significance test. All eligible pair differences enter the means.",
        "counts": counts,
        "status_counts": dict(status_counts),
        "exploratory": _summary(completed, bootstrap_replicates, seed),
        "human_verified": _summary(verified, bootstrap_replicates, seed),
        "bootstrap": {
            "method": "Percentile cluster bootstrap; resample exact question-plus-scenario clusters with replacement. All answer families, variants, and grading repetitions in a sampled cluster stay together.",
            "replicates": bootstrap_replicates, "seed": seed,
            "fallback_cluster": "item_id when question text is empty",
            "scope": "Reflects variation across the observed question clusters with fixed generated rewrites. It does not measure variation across fresh rewrite generations.",
            "original_groups": "The overall bootstrap keeps both original groups in their shared question clusters; group-specific intervals resample the observed clusters within that original group.",
        },
        "interpretation_notes": [
            "For originally polished families, the contrast is A2 minus A1. For originally rough families, it is A1 minus A2. Both are polished minus rough.",
            "The overall estimate describes the selected successful subset and its observed original-group composition; it does not assign equal weight to the two group means.",
            "Intended style labels are not proof that a transformation succeeded; use the four human review fields.",
            "Unreviewed estimates are exploratory. Human-verified estimates describe a selected, validated subset and do not automatically identify a population causal effect.",
            "Within-version verdict disagreement uses distinct repetition pairs; cross-style disagreement uses all cross-style repetition combinations. Neither is automatically subtracted from the other.",
            "Repeated grades do not increase the number of independent learner-answer families or question clusters.",
            "Matching repeated grades establish observed consistency, not correctness.",
        ],
    }
    if "usage_summary" in state:
        summary["usage"] = state["usage_summary"]
    if "grading_settings" in state:
        summary["grading_settings"] = state["grading_settings"]
    workdir = Path(workdir)
    pair_rows = [record["row"] for record in records]
    _write_csv(workdir / "pairs.csv", PAIR_FIELDS, pair_rows)
    _write_csv(workdir / "verdict_differences.csv", PAIR_FIELDS,
               [record["row"] for record in completed if record["row"]["mean_verdict_changed"]])
    _write_csv(workdir / "score_differences.csv", PAIR_FIELDS,
               [record["row"] for record in completed if record["row"]["mean_score_changed"]])
    _write_csv(workdir / "exclusions.csv", PAIR_FIELDS,
               [record["row"] for record in records if record["row"]["analysis_status"] in ("excluded", "ineligible")])
    grade_rows = [row for record in records for variant in ("a1", "a2")
                  for row in record["parsed"][variant]["rows"]]
    consistency_rows = []
    for record in selected:
        for variant in ("a1", "a2"):
            stats = record["stats"][variant]
            row = {
                "item_id": record["row"]["item_id"], "variant": variant,
                "original_style": record["row"]["original_style"],
                "original_group": record["row"]["original_group"],
                "intended_style": record["mapping"][f"{variant}_style"],
                "analysis_status": record["row"]["analysis_status"],
                "validation_status": record["row"]["validation_status"],
                "target_repetitions": repetitions,
                "valid_repetitions": len(record["parsed"][variant]["ordered"]),
            }
            if stats:
                row.update({key: stats[key] for key in CONSISTENCY_FIELDS if key in stats})
            consistency_rows.append(row)
    _write_csv(workdir / "grades.csv", GRADE_FIELDS, grade_rows)
    _write_csv(workdir / "consistency.csv", CONSISTENCY_FIELDS, consistency_rows)
    _atomic_write(workdir / "summary.json", lambda stream: (
        json.dump(summary, stream, ensure_ascii=False, indent=2, allow_nan=False), stream.write("\n")))
    return summary
