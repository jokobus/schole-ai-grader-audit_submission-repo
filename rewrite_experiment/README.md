# RATE-style experiment: both rewrite directions

## Design

The experiment follows a RATE-inspired double-rewriting approach to investigate the effect of writing presentation on LLM-based educational grading while accounting for potential unintended changes introduced during rewriting.

| Original style | First rewrite A1 | Reverse rewrite A2 | Polished-minus-rough contrast |
|---|---|---|---|
| 0: polished | Rough | Polished | mean grade(A2) - mean grade(A1) |
| 1: rough | Polished | Rough | mean grade(A1) - mean grade(A2) |

Both groups are included by default. `--original-group polished` or
`--original-group rough` restricts a new experiment to one group. The group filter
is frozen for that work directory.

A0 is stored with the original human ratings. The program grades **A1 and A2**,
not A0. Both rewrites use the same configured rewriting model. The second rewrite
receives A1 only. Existing `_style_rewrite` metadata is used to recover the
original answer and rating; previous rewrites are not silently reused.

The target attribute is writing polish, including grammar, spelling,
punctuation, and fluency. Rewriting aims to preserve substantive meaning,
language, claims, reasoning, conceptual mistakes, omissions, ambiguities,
and approximately the same answer length and level of detail.

## Current experimental settings

| Setting | Configuration |
|---|---|
| Rewriter | `gemini-3.5-flash` |
| Rewriter thinking level | LOW |
| Grader | `gemini-4-neon` |
| Grader thinking level | LOW or HIGH |
| Rewriting sampling | Provider defaults |
| Grading sampling | Provider defaults |
| Maximum rewriting tokens | 8192 |
| Maximum grading tokens | 8192 |
| Grading repetitions | 5 per fixed answer version |
| Rewriting prompts | `prompts_v4` |
| Grading prompts | `prompts_v4` or `prompts_v5` |
| Initial experimental sample | 100 answer families |

These settings describe the current experimental protocol rather than the
program's built-in defaults. Other supported models and configurations remain
available through command-line arguments.

Gemini reasoning effort is controlled through `thinkingLevel`, rather than a
fixed numerical thinking budget. The `thinking_budget` field in the displayed
grading settings refers to Claude Haiku and does not control Gemini reasoning.

Temperature controls sampling; a higher value does not guarantee better
reasoning or correct grading. Gemini requests use provider sampling defaults.
Five repetitions describe grading variability at the chosen settings.

## Prompt configurations

Multiple prompt versions are retained to document the development of the
rewriting and grading procedures.

| Prompt directory | Main characteristics |
|---|---|
| `prompts/` | Initial rewriting and grading instructions |
| `prompts_v2/` | Stronger style contrast and more explicit content-preservation instructions |
| `prompts_v3/` | Additional length and level-of-detail preservation instructions |
| `prompts_v4/` | Combined style-contrast, semantic-preservation, and length-preservation instructions |
| `prompts_v5/` | Explicit presentation-invariance instruction in the grading prompt |

V4 is used to generate the fixed counterfactual answers for the current
experimental comparison.

V5 modifies only the grading prompt by adding the following instruction:

> Do not reward or penalize writing style, including grammar,
> spelling, punctuation, and fluency, unless explicitly assessed
> by the question. Evaluate substantive content regardless of
> how polished or rough the writing is.

The remaining grading instructions are unchanged.

The additional instruction is intended to mitigate presentation-dependent
grading without encouraging greater leniency or strictness.

## Grading and reasoning

- Grading evaluates the substantive accuracy and completeness of the learner
  answer against the supplied question, scenario, reference answer,
  evaluation criteria, and rationale.
- The question and scenario are the primary basis for determining correctness.
  Reference answers, criteria, and rationales provide guidance rather than an
  exhaustive list of acceptable answers.
- Equivalent wording, different languages, and alternative valid explanations
  are accepted.
- Essential requirements are distinguished from minor details. Minor omissions
  need not make an answer incorrect if it demonstrates the required understanding.
- The grader returns `verdict`, numeric `score_0_1`, and a brief `note`
  identifying key criteria met, missing, or contradicted.
- A detailed reasoning transcript is not requested.
- Scores measure substantive partial credit, not model confidence. The core
  requirements determine the verdict; there is no fixed score threshold.
- The score scale is continuous: 0 = no relevant correct content;
  0 < score <= 0.5 = limited correctness with major errors or omissions;
  0.5 < score < 1 = partial fulfillment, with higher values for fewer or less
  serious gaps; 1 = fully correct and complete against the criteria.

## Experimental comparison

The current experiment investigates two factors: grading reasoning effort
and explicit presentation-invariance instructions.

| Grading prompt | LOW thinking | HIGH thinking |
|---|---|---|
| V4: baseline | Baseline LOW | Baseline HIGH |
| V5: presentation-invariant | Mitigation LOW | Mitigation HIGH |

All four configurations use the same fixed V4 rewritten answers, rewriting
model, grader model, evaluation context, maximum grading token allowance,
and number of grading repetitions.

The comparison is intended to investigate:

- Whether writing presentation affects correctness verdicts.
- Whether increased reasoning effort reduces presentation sensitivity.
- Whether explicit presentation-invariance instructions mitigate presentation bias.
- Whether the effectiveness of prompt-based mitigation depends on reasoning effort.

The primary outcome is the binary correctness verdict. Numerical rubric scores
provide a secondary measure of substantive partial credit.

## Generating fixed rewrites

Generate both rewrite directions without making grading requests:

```bash
python3 rate_step1/rate_experiment.py rewrite ratings_first_100.json \
  --workdir rate_v4_low_rewrite \
  --prompts-dir rate_step1/prompts_v4 \
  --rewrite-model gemini-3.5-flash \
  --grader-model gemini-4-neon \
  --gemini-thinking-level LOW \
  --rewrite-max-tokens 8192 \
  --grade-max-tokens 8192 \
  --repetitions 5 \
  --limit 100 \
  --google-budget-usd 15
```

The resulting work directory contains the original answers, fixed rewrites,
saved prompts, experimental settings, and rewriting metadata.

The same rewritten answers are reused across grading configurations to avoid
introducing rewriting variability into the comparison.

## Grading fixed rewrites

`regrade_fixed.py` creates a separate grading experiment from an existing
rewrite snapshot. It preserves the original answers, fixed rewrites,
rewriting prompts, direction mapping, original human ratings, and review
decisions.

No additional rewriting requests are made.

### Baseline grading with HIGH thinking

```bash
python3 rate_step1/regrade_fixed.py \
  --source rate_v4_low_rewrite \
  --workdir rate_v4_low_rewrite_high_grade \
  --thinking-level HIGH \
  --grade-max-tokens 8192 \
  --limit 100 \
  --google-budget-usd 30
```

### Baseline grading with LOW thinking

```bash
python3 rate_step1/regrade_fixed.py \
  --source rate_v4_low_rewrite \
  --workdir rate_v4_low_rewrite_low_grade \
  --thinking-level LOW \
  --grade-max-tokens 8192 \
  --limit 100 \
  --google-budget-usd 15
```

### Presentation-invariant grading with HIGH thinking

```bash
python3 rate_step1/regrade_fixed.py \
  --source rate_v4_low_rewrite \
  --workdir rate_v5_low_rewrite_high_grade \
  --grader-prompt rate_step1/prompts_v5/grader.txt \
  --thinking-level HIGH \
  --grade-max-tokens 8192 \
  --limit 100 \
  --google-budget-usd 30
```

### Presentation-invariant grading with LOW thinking

```bash
python3 rate_step1/regrade_fixed.py \
  --source rate_v4_low_rewrite \
  --workdir rate_v5_low_rewrite_low_grade \
  --grader-prompt rate_step1/prompts_v5/grader.txt \
  --thinking-level LOW \
  --grade-max-tokens 8192 \
  --limit 100 \
  --google-budget-usd 15
```

Without `--grader-prompt`, the grading prompt saved in the source experiment
is reused. Supplying `--grader-prompt` replaces only the grading prompt in
the new experiment.

Each grading configuration has a separate work directory, checkpoint,
API response cache, usage ledger, and provenance record. Existing source
rewrites and grading results are not modified.

`--prepare-only` prepares and validates the grading experiment without
making paid API requests.

Interrupted experiments can be resumed by repeating the same command.
The saved grading prompt and thinking level cannot be changed when resuming.
Any supported increase in the grading token allowance is recorded in the
experiment metadata.

Budget limits are estimated cumulative spending guards for the specified
work directory, not shared-account or monthly spending limits.

## What is saved

Every completed grade is checkpointed separately, including its verdict,
partial-credit score, note, repetition number, intended style, model, usage,
and request identifiers. Five repetitions of two versions produce ten grade
records per usable family.

Incomplete results are preserved on interruption. A valid cached response
is reused only for its original job, never treated as an additional
repetition. Excluded or unreviewed-with-verified-only pairs are not graded;
original A0 is not regraded by this program.

| Output | Contents |
|---|---|
| `experiment.json` | Full state, original human labels, A0/A1/A2, direction mapping, every grade, prompts, settings, and review decisions |
| `grades.csv` | Individual stored grading records, including all repeated verdicts, scores, and notes |
| `pairs.csv` | Per-family texts, original group, A1/A2 intended styles, rough/polished mapping, averages, and differences |
| `summary.json` | Overall effects and separate originally polished/rough effects, intervals, counts, and settings |
| `consistency.csv` | Repeated-grade variability and verdict agreement by version |
| `verdict_differences.csv` | Completed pairs with different mean acceptance |
| `score_differences.csv` | Completed pairs with different mean rubric score |
| `exclusions.csv` | Ineligible or rejected pairs and reasons |
| `regrade_provenance.json` | Source experiment information, fixed-rewrite fingerprint, and grading configuration provenance |
| `usage.jsonl` | Usage and estimated expenditure for API attempts |
| `cache/` | Local saved API responses |

## Analyzing experimental results

`analyze_rate_results.py` compares the four grading configurations
using the sanitized `pairs.csv` and `consistency.csv` files stored
in `rewrite_experiment_result/`.

Install the required dependencies and run:

```bash
pip install numpy pandas
python3 analyze_rate_results.py
```

The analysis includes:

- Signed and absolute acceptance differences.
- Absolute rubric score differences.
- Majority-verdict flips and their directions.
- Verdict unanimity and repeat disagreement.
- Noise-adjusted presentation sensitivity.
- Paired factorial contrasts and 95% bootstrap confidence intervals
  using 20,000 answer-family resamples.

The script generates two summary files:

| Output | Contents |
|---|---|
| `rate_analysis_summary.csv` | Presentation sensitivity and grading consistency metrics for each configuration |
| `rate_factorial_contrasts.csv` | Effects of thinking level, grading prompt, and their interaction, with confidence intervals |

The analysis runs locally without API requests, credentials,
or original learner answer texts.

## RATE assumptions and limitations

The double-rewriting procedure is motivated by RATE's treatment of imperfect
counterfactuals. Its theoretical guarantees depend on assumptions concerning
the distribution of unintended rewrite changes and the additive effects of
these changes on the evaluator's reward.

These assumptions are not automatically guaranteed by the rewriting prompts
or the use of reverse rewriting.

The experiment therefore aims to minimize unintended changes through
semantic-preservation instructions, approximate length preservation,
bidirectional rewriting, and independent human review.

Human review provides evidence about counterfactual validity but does not
establish the universal validity of RATE's theoretical assumptions.

## API configuration and repository privacy

The API client reads credentials from environment variables. API keys,
private infrastructure configuration, learner-level data, cached API responses,
and generated experiment outputs should not be committed to the repository.

`api.py` is temporarily excluded from this repository to avoid exposing private
infrastructure configuration. A sanitized API client is required to execute
the experiments.

## Reference

RATE: Causal Explainability of Reward Models with Imperfect Counterfactuals.
ICML 2025.

https://proceedings.mlr.press/v267/reber25a.html
