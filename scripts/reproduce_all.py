"""Reproduce all offline tables and figures from committed labels (no API calls)."""
import subprocess
import sys

from grader_audit import paths

STEPS: list[list[str]] = [
    ["analysis/rq0_human_agreement.py", "--batch", "batch1"],
    ["analysis/rq0_human_agreement.py", "--batch", "batch2"],
    ["analysis/rq0_human_agreement.py", "--batch", "batch100"],
    ["analysis/rq0b_silver_validation.py", "--validate-batch2"],
    ["analysis/rq0c_dawid_skene.py", "--batch", "batch1"],
    ["analysis/rq0c_dawid_skene.py", "--batch", "batch100"],
    ["analysis/rq0c_dawid_skene.py", "--batch", "batch_all"],
    ["analysis/prompt_ablation.py", "--batch", "batch1"],
    ["analysis/prompt_ablation.py", "--batch", "batch2"],
    ["analysis/prompt_ablation.py", "--batch", "batch100"],
    ["analysis/rq1_understanding_vs_presentation.py", "--batch", "batch1"],
    ["analysis/rq1_understanding_vs_presentation.py", "--batch", "batch2"],
    ["analysis/rq2_stability.py", "--batch", "batch1"],
    [
        "analysis/rq3_routing_cascade.py",
        "--batch",
        "batch1",
        "--strong-model",
        "gemini-4-neon__untuned_baseline__t1.0_low__run1",
    ],
    [
        "analysis/rq3_routing_cascade.py",
        "--batch",
        "batch2",
        "--strong-model",
        "gemini-4-neon__untuned_baseline__t1.0_low__run1",
    ],
    [
        "analysis/rq3_routing_cascade.py",
        "--batch",
        "batch100",
        "--strong-model",
        "gemini-4-neon__untuned_baseline__t1.0_low__run1",
    ],
    [
        "analysis/rq3_routing_cascade.py",
        "--batch",
        "batch_all",
        "--reference-run",
        "gemini-4-neon__untuned_baseline__t1.0_low__run1",
        "--strong-model",
        "gemini-4-neon__untuned_baseline__t1.0_low__run1",
    ],
    ["analysis/rq3_failure_cases.py", "--batch", "batch1"],
    ["analysis/rq3_failure_cases.py", "--batch", "batch2"],
    ["analysis/rq3_failure_cases.py", "--batch", "batch100"],
    [
        "analysis/rq3_failure_cases.py",
        "--batch",
        "batch_all",
        "--reference-run",
        "gemini-3.5-flash__untuned_baseline__t1.0_med__run1",
    ],
    ["analysis/rq4_error_analysis.py", "--batch", "batch1"],
    ["analysis/rq4_error_analysis.py", "--batch", "batch2"],
    ["analysis/rq4_error_analysis.py", "--batch", "batch100"],
    [
        "analysis/rq4_error_analysis.py",
        "--batch",
        "batch_all",
        "--reference-run",
        "gemini-3.5-flash__untuned_baseline__t1.0_med__run1",
    ],
    [
        "analysis/rq5_behavioural_validity.py",
        "--silver",
        "gemini-3.5-flash__untuned_baseline__t1.0_med__run1",
    ],
    ["analysis/multi_agent_comparison.py"],
    ["rewrite_experiment/analyze_rate_results.py"],
]


def main() -> int:
    for i, args in enumerate(STEPS, 1):
        cmd = [sys.executable, *args]
        print(f"\n[{i}/{len(STEPS)}] Running {' '.join(args)}", flush=True)
        res = subprocess.run(cmd, cwd=paths.REPO)
        if res.returncode != 0:
            print(f"FAILED at step {i}: {' '.join(args)} (exit {res.returncode})", file=sys.stderr)
            return res.returncode
    print(f"\nCompleted {len(STEPS)}/{len(STEPS)} offline reproduction steps cleanly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
