"""Extend the three H001--H050 independent runs with H051--H100."""

import csv
import json
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from grader_audit import llm, paths  # noqa: E402
from run_grader_experiments import load_sample_items  # noqa: E402


BATCH = "human_random_300_seed13"
RUN_NAMES = (
    "gemini-4-neon__independent_audit__run20261216T210140151981Z",
    "gemini-4-neon__independent_audit__run20261216T211654642816Z",
    "gemini-4-neon__independent_audit__run20261216T213056256833Z",
)
VALID = {"correct", "incorrect"}


def read_csv(path):
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        return reader.fieldnames, list(reader)


def combine(run_name, items, scratch):
    labels_dir = paths.REPO / "data" / "labels" / "grader_experiments"
    config_path = paths.CONFIGS / BATCH / f"{run_name}.json"
    raw_path = paths.AI_RAW / BATCH / f"{run_name}.json"
    labels_path = labels_dir / f"{run_name}.csv"
    saved_raw = json.loads(raw_path.read_text(encoding="utf-8"))
    if len(saved_raw) == 100 and json.loads(config_path.read_text(encoding="utf-8")).get("n_items") == 100:
        print(f"Skipping {run_name}; it already covers 100 items.", flush=True)
        return
    cfg = llm.load_config(config_path)
    if cfg.resolved_name() != run_name or cfg.batch != BATCH or not cfg.independent:
        raise ValueError(f"Unexpected run configuration for {run_name}")

    existing_raw = saved_raw
    old_ids = {entry["item_id"] for entry in existing_raw}
    if old_ids != {f"H{i:03d}" for i in range(1, 51)}:
        raise ValueError(f"{run_name}: saved raw data is not exactly H001--H050")
    old_fields, old_rows = read_csv(labels_path)
    if len(old_rows) != 50:
        raise ValueError(f"{run_name}: expected 50 existing CSV rows")

    # Keep the temporary chunk outside the private archive; only the merged
    # 100-item result is written to the configured private path.
    chunk_root = scratch / run_name
    chunk_labels = chunk_root / "labels"
    if cfg.adjudicator is not None:
        cfg.adjudicator.timeout = 180
    original_ai_raw = paths.AI_RAW
    paths.AI_RAW = chunk_root / "ai_raw"
    try:
        print(f"\nRunning {run_name} on H051--H100", flush=True)
        name, failed = llm.run_from_config(
            cfg, save_resolved_config=False, items=items,
            labels_dir=chunk_labels, progress_every=1,
        )
    finally:
        paths.AI_RAW = original_ai_raw

    chunk_raw = json.loads((chunk_root / "ai_raw" / BATCH / f"{name}.json").read_text(encoding="utf-8"))
    new_fields, new_rows = read_csv(chunk_labels / f"{name}.csv")
    new_ids = {entry["item_id"] for entry in chunk_raw}
    if new_ids != {f"H{i:03d}" for i in range(51, 101)} or len(new_rows) != 50:
        raise ValueError(f"{run_name}: new chunk is incomplete")
    if old_fields != new_fields:
        raise ValueError(f"{run_name}: CSV columns changed between halves")

    merged_raw = sorted(existing_raw + chunk_raw, key=lambda entry: entry["item_id"])
    merged_rows = sorted(old_rows + new_rows, key=lambda row: row["item_id"])
    if len({entry["item_id"] for entry in merged_raw}) != 100:
        raise ValueError(f"{run_name}: duplicate item IDs after merge")
    merged_failed = sum(str(entry.get("verdict", "")).strip().lower() not in VALID for entry in merged_raw)

    config = json.loads(config_path.read_text(encoding="utf-8"))
    old_mean = config.get("mean_latency_s")
    new_mean = cfg.mean_latency_s
    if old_mean is not None and new_mean is not None:
        config["mean_latency_s"] = round((float(old_mean) * 50 + float(new_mean) * 50) / 100, 2)
    config["n_items"] = 100
    config["n_failed"] = merged_failed
    config["p95_latency_s"] = None  # Per-item timings were not stored for the original half.
    config["executed_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    note = "Extended with H051-H100; extension adjudicator timeout was 180s; mean latency combines both halves; combined p95 is unavailable."
    config["notes"] = "; ".join(filter(None, (config.get("notes", "").strip(), note)))

    raw_path.parent.mkdir(parents=True, exist_ok=True)
    staged_raw = raw_path.with_suffix(".json.tmp")
    staged_csv = labels_path.with_suffix(".csv.tmp")
    staged_config = config_path.with_suffix(".json.tmp")
    staged_raw.write_text(json.dumps(merged_raw, ensure_ascii=False, indent=1), encoding="utf-8")
    with staged_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=old_fields)
        writer.writeheader()
        writer.writerows(merged_rows)
    staged_config.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    staged_raw.replace(raw_path)
    staged_csv.replace(labels_path)
    staged_config.replace(config_path)
    print(f"Appended H051--H100 to {run_name}; {merged_failed} missing verdicts in 100 items.", flush=True)


def main():
    sample_path = paths.REPO.parent / "grader-audit" / "analysis" / "data" / BATCH / "human_rating_sample.json"
    items = load_sample_items(sample_path, 51, 100)
    paths.assert_private_outside_repo()
    with tempfile.TemporaryDirectory(prefix="extend_parallel_runs_") as tmp:
        scratch = Path(tmp)
        for run_name in RUN_NAMES:
            combine(run_name, items, scratch)
    print("All three runs now cover H001--H100.", flush=True)


if __name__ == "__main__":
    main()
