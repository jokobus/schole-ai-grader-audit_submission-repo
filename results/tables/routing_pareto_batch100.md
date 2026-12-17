# Cost-Accuracy Routing Pareto (batch100)

Strong target: gemini-4-neon__untuned_baseline__t1.0_low__run1. Relative costs from configs/model_costs.json.

| strategy                                     | type           |   n | esc_rate   |   rel_cost | accuracy   |   kappa | kappa_95ci   |   FP |   FN |
|:---------------------------------------------|:---------------|----:|:-----------|-----------:|:-----------|--------:|:-------------|-----:|-----:|
| production__prod                             | single         | 100 | 0.0%       |       1    | 86.0%      |    0.72 | [0.58, 0.84] |    4 |   10 |
| gemini-2.5-flash__untuned_baseline__t1.0     | single         | 100 | 0.0%       |       1    | 84.0%      |    0.68 | [0.52, 0.80] |    4 |   12 |
| gemini-2.5-flash__calibrated_gt__t1.0        | single         | 100 | 0.0%       |       1    | 83.0%      |    0.66 | [0.51, 0.80] |    4 |   13 |
| gemini-2.5-flash__conceptual__t1.0           | single         | 100 | 0.0%       |       1    | 79.0%      |    0.59 | [0.44, 0.73] |    0 |   21 |
| gemini-2.5-flash__standard__t1.0             | single         | 100 | 0.0%       |       1    | 67.0%      |    0.36 | [0.23, 0.50] |    0 |   33 |
| gemini-2.5-flash__strict__t1.0               | single         | 100 | 0.0%       |       1    | 54.0%      |    0.13 | [0.05, 0.23] |    0 |   46 |
| margin(gemini-2.5-flash(untu),t=0.15)        | margin_cascade | 100 | 15.0%      |       2.44 | 85.0%      |    0.7  | [0.55, 0.82] |    4 |   11 |
| gemini-3.5-flash__untuned_baseline__t1.0_med | single         | 100 | 0.0%       |       3    | 87.0%      |    0.74 | [0.60, 0.86] |    2 |   11 |
| gemini-3.5-flash__calibrated_gt__t1.0_med    | single         | 100 | 0.0%       |       3    | 86.0%      |    0.72 | [0.57, 0.84] |    3 |   11 |
| gemini-3.5-flash__conceptual__t1.0_med       | single         | 100 | 0.0%       |       3    | 85.0%      |    0.7  | [0.56, 0.82] |    1 |   14 |
| gemini-3.5-flash__loose_maryam__t1.0_med     | single         | 100 | 0.0%       |       3    | 72.0%      |    0.46 | [0.32, 0.60] |    0 |   28 |
| gemini-3.5-flash__standard__t1.0_med         | single         | 100 | 0.0%       |       3    | 71.0%      |    0.44 | [0.29, 0.58] |    0 |   29 |
| gemini-3.5-flash__strict__t1.0_med           | single         | 100 | 0.0%       |       3    | 58.0%      |    0.2  | [0.10, 0.32] |    0 |   42 |
| margin(gemini-2.5-flash(untu),t=0.25)        | margin_cascade | 100 | 26.0%      |       3.5  | 85.0%      |    0.7  | [0.55, 0.82] |    4 |   11 |
| margin(gemini-2.5-flash(cali),t=0.15)        | margin_cascade | 100 | 27.0%      |       3.59 | 84.0%      |    0.68 | [0.52, 0.81] |    6 |   10 |
| margin(gemini-2.5-flash(cali),t=0.25)        | margin_cascade | 100 | 27.0%      |       3.59 | 84.0%      |    0.68 | [0.52, 0.81] |    6 |   10 |
| margin(gemini-2.5-flash(untu),t=0.35)        | margin_cascade | 100 | 34.0%      |       4.26 | 87.0%      |    0.74 | [0.60, 0.86] |    4 |    9 |
| margin(gemini-3.5-flash(untu),t=0.15)        | margin_cascade | 100 | 14.0%      |       4.34 | 87.0%      |    0.74 | [0.59, 0.86] |    3 |   10 |
| disagree(2.5+3.5->gemini-4-neon)             | cascade        | 100 | 9.0%       |       4.86 | 86.0%      |    0.72 | [0.58, 0.84] |    3 |   11 |
| margin(gemini-3.5-flash(cali),t=0.15)        | margin_cascade | 100 | 20.0%      |       4.92 | 86.0%      |    0.72 | [0.57, 0.84] |    4 |   10 |
| 3vote_maj(prod+2.5+3.5)                      | cheap_vote     | 100 | 0.0%       |       5    | 87.0%      |    0.74 | [0.60, 0.86] |    1 |   12 |
| margin(gemini-3.5-flash(cali),t=0.25)        | margin_cascade | 100 | 21.0%      |       5.02 | 86.0%      |    0.72 | [0.57, 0.84] |    4 |   10 |
| disagree(prod+3.5->gemini-4-neon)            | cascade        | 100 | 13.0%      |       5.25 | 86.0%      |    0.72 | [0.58, 0.84] |    1 |   13 |
| margin(gemini-3.5-flash(loos),t=0.15)        | margin_cascade | 100 | 24.0%      |       5.3  | 83.0%      |    0.66 | [0.52, 0.80] |    1 |   16 |
| margin(gemini-3.5-flash(untu),t=0.25)        | margin_cascade | 100 | 27.0%      |       5.59 | 87.0%      |    0.74 | [0.59, 0.86] |    3 |   10 |
| margin(gemini-2.5-flash(cali),t=0.35)        | margin_cascade | 100 | 48.0%      |       5.61 | 87.0%      |    0.74 | [0.59, 0.86] |    3 |   10 |
| margin(gemini-3.5-flash(untu),t=0.35)        | margin_cascade | 100 | 32.0%      |       6.07 | 87.0%      |    0.74 | [0.59, 0.86] |    3 |   10 |
| margin(gemini-3.5-flash(loos),t=0.25)        | margin_cascade | 100 | 36.0%      |       6.46 | 83.0%      |    0.66 | [0.51, 0.80] |    2 |   15 |
| llm_triage_3tier(gemini-2.5-flash)           | triage_llm     | 100 | 62.0%      |       7.17 | 87.0%      |    0.74 | [0.60, 0.86] |    2 |   11 |
| llm_triage_2tier(gemini-2.5-flash)           | triage_llm     | 100 | 62.0%      |       7.49 | 86.0%      |    0.72 | [0.57, 0.84] |    3 |   11 |
| rule_triage(explain|11-25w)                  | triage_rule    | 100 | 71.0%      |       7.69 | 87.0%      |    0.74 | [0.60, 0.86] |    2 |   11 |
| margin(gemini-3.5-flash(cali),t=0.35)        | margin_cascade | 100 | 49.0%      |       7.7  | 87.0%      |    0.74 | [0.60, 0.86] |    2 |   11 |
| margin(gemini-3.5-flash(loos),t=0.35)        | margin_cascade | 100 | 52.0%      |       7.99 | 86.0%      |    0.72 | [0.57, 0.84] |    2 |   12 |
| gemini-4-neon__untuned_baseline__t1.0_low    | single         | 100 | 0.0%       |       9.6  | 87.0%      |    0.74 | [0.60, 0.86] |    2 |   11 |
| gemini-4-neon__calibrated_gt__t1.0_low       | single         | 100 | 0.0%       |       9.6  | 86.0%      |    0.72 | [0.58, 0.84] |    3 |   11 |
| gemini-4-neon__calibrated_gt__t1.0_high      | single         | 100 | 0.0%       |      16    | 84.0%      |    0.68 | [0.54, 0.82] |    2 |   14 |
| gemini-4-neon__untuned_baseline__t1.0_high   | single         | 100 | 0.0%       |      16    | 83.0%      |    0.66 | [0.52, 0.80] |    1 |   16 |
| gemini-4-neon__conceptual__t1.0_high         | single         | 100 | 0.0%       |      16    | 77.0%      |    0.55 | [0.40, 0.69] |    1 |   22 |
| gemini-4-neon__standard__t1.0_high           | single         | 100 | 0.0%       |      16    | 68.0%      |    0.38 | [0.25, 0.53] |    0 |   32 |
| gemini-4-neon__strict__t1.0_high             | single         | 100 | 0.0%       |      16    | 55.0%      |    0.14 | [0.06, 0.25] |    0 |   45 |
