# Cost-Accuracy Routing Pareto (batch2)

Strong target: gemini-4-neon__untuned_baseline__t1.0_low__run1. Relative costs from configs/model_costs.json.

| strategy                                     | type           |   n | esc_rate   |   rel_cost | accuracy   |   kappa | kappa_95ci   |   FP |   FN |
|:---------------------------------------------|:---------------|----:|:-----------|-----------:|:-----------|--------:|:-------------|-----:|-----:|
| production__prod                             | single         |  50 | 0.0%       |       1    | 86.0%      |    0.72 | [0.51, 0.88] |    2 |    5 |
| gemini-2.5-flash__untuned_baseline__t1.0     | single         |  50 | 0.0%       |       1    | 84.0%      |    0.68 | [0.49, 0.88] |    1 |    7 |
| gemini-2.5-flash__calibrated_gt__t1.0        | single         |  50 | 0.0%       |       1    | 82.0%      |    0.65 | [0.45, 0.84] |    1 |    8 |
| gemini-2.5-flash__conceptual__t1.0           | single         |  50 | 0.0%       |       1    | 74.0%      |    0.5  | [0.31, 0.72] |    0 |   13 |
| gemini-2.5-flash__standard__t1.0             | single         |  50 | 0.0%       |       1    | 64.0%      |    0.33 | [0.16, 0.53] |    0 |   18 |
| gemini-2.5-flash__strict__t1.0               | single         |  50 | 0.0%       |       1    | 50.0%      |    0.1  | [0.00, 0.23] |    0 |   25 |
| margin(gemini-2.5-flash(untu),t=0.15)        | margin_cascade |  50 | 15.2%      |       2.46 | 82.0%      |    0.64 | [0.42, 0.84] |    2 |    7 |
| gemini-3.5-flash__calibrated_gt__t1.0_med    | single         |  50 | 0.0%       |       3    | 86.0%      |    0.73 | [0.53, 0.88] |    0 |    7 |
| gemini-3.5-flash__conceptual__t1.0_med       | single         |  50 | 0.0%       |       3    | 86.0%      |    0.73 | [0.53, 0.88] |    0 |    7 |
| gemini-3.5-flash__untuned_baseline__t1.0_med | single         |  50 | 0.0%       |       3    | 84.0%      |    0.68 | [0.47, 0.88] |    1 |    7 |
| gemini-3.5-flash__loose_maryam__t1.0_med     | single         |  50 | 0.0%       |       3    | 74.0%      |    0.5  | [0.31, 0.70] |    0 |   13 |
| gemini-3.5-flash__standard__t1.0_med         | single         |  50 | 0.0%       |       3    | 74.0%      |    0.5  | [0.31, 0.72] |    0 |   13 |
| gemini-3.5-flash__strict__t1.0_med           | single         |  50 | 0.0%       |       3    | 52.0%      |    0.13 | [0.03, 0.28] |    0 |   24 |
| margin(gemini-2.5-flash(untu),t=0.25)        | margin_cascade |  50 | 24.4%      |       3.34 | 82.0%      |    0.64 | [0.42, 0.84] |    2 |    7 |
| margin(gemini-2.5-flash(cali),t=0.15)        | margin_cascade |  50 | 26.8%      |       3.57 | 80.0%      |    0.61 | [0.38, 0.80] |    2 |    8 |
| margin(gemini-2.5-flash(cali),t=0.25)        | margin_cascade |  50 | 27.2%      |       3.61 | 80.0%      |    0.61 | [0.38, 0.80] |    2 |    8 |
| margin(gemini-3.5-flash(untu),t=0.15)        | margin_cascade |  50 | 12.4%      |       4.19 | 84.0%      |    0.68 | [0.47, 0.88] |    1 |    7 |
| margin(gemini-3.5-flash(loos),t=0.15)        | margin_cascade |  50 | 16.4%      |       4.57 | 80.0%      |    0.61 | [0.39, 0.80] |    1 |    9 |
| margin(gemini-2.5-flash(untu),t=0.35)        | margin_cascade |  50 | 40.0%      |       4.84 | 84.0%      |    0.68 | [0.46, 0.87] |    2 |    6 |
| disagree(2.5+3.5->gemini-4-neon)             | cascade        |  50 | 10.0%      |       4.96 | 84.0%      |    0.68 | [0.47, 0.88] |    1 |    7 |
| 3vote_maj(prod+2.5+3.5)                      | cheap_vote     |  50 | 0.0%       |       5    | 86.0%      |    0.73 | [0.54, 0.88] |    0 |    7 |
| margin(gemini-3.5-flash(cali),t=0.15)        | margin_cascade |  50 | 22.4%      |       5.15 | 84.0%      |    0.68 | [0.47, 0.88] |    1 |    7 |
| margin(gemini-3.5-flash(cali),t=0.25)        | margin_cascade |  50 | 22.8%      |       5.19 | 84.0%      |    0.68 | [0.47, 0.88] |    1 |    7 |
| margin(gemini-3.5-flash(untu),t=0.25)        | margin_cascade |  50 | 26.4%      |       5.53 | 84.0%      |    0.68 | [0.47, 0.88] |    1 |    7 |
| disagree(prod+3.5->gemini-4-neon)            | cascade        |  50 | 17.6%      |       5.69 | 84.0%      |    0.68 | [0.47, 0.88] |    1 |    7 |
| margin(gemini-2.5-flash(cali),t=0.35)        | margin_cascade |  50 | 50.4%      |       5.84 | 82.0%      |    0.64 | [0.42, 0.84] |    2 |    7 |
| margin(gemini-3.5-flash(loos),t=0.25)        | margin_cascade |  50 | 34.4%      |       6.3  | 82.0%      |    0.65 | [0.44, 0.84] |    1 |    8 |
| margin(gemini-3.5-flash(untu),t=0.35)        | margin_cascade |  50 | 39.6%      |       6.8  | 84.0%      |    0.68 | [0.47, 0.88] |    1 |    7 |
| llm_triage_3tier(gemini-2.5-flash)           | triage_llm     |  50 | 63.6%      |       7.41 | 86.0%      |    0.73 | [0.53, 0.88] |    0 |    7 |
| llm_triage_2tier(gemini-2.5-flash)           | triage_llm     |  50 | 63.6%      |       7.6  | 84.0%      |    0.68 | [0.47, 0.88] |    1 |    7 |
| margin(gemini-3.5-flash(loos),t=0.35)        | margin_cascade |  50 | 48.8%      |       7.68 | 84.0%      |    0.68 | [0.47, 0.88] |    1 |    7 |
| rule_triage(explain|11-25w)                  | triage_rule    |  50 | 74.0%      |       7.88 | 84.0%      |    0.68 | [0.47, 0.88] |    1 |    7 |
| margin(gemini-3.5-flash(cali),t=0.35)        | margin_cascade |  50 | 54.8%      |       8.26 | 84.0%      |    0.68 | [0.47, 0.88] |    1 |    7 |
| gemini-4-neon__untuned_baseline__t1.0_low    | single         |  50 | 0.0%       |       9.6  | 84.0%      |    0.68 | [0.47, 0.88] |    1 |    7 |
| gemini-4-neon__calibrated_gt__t1.0_low       | single         |  50 | 0.0%       |       9.6  | 82.0%      |    0.65 | [0.43, 0.84] |    1 |    8 |
| gemini-4-neon__untuned_baseline__t1.0_high   | single         |  50 | 0.0%       |      16    | 82.0%      |    0.65 | [0.45, 0.84] |    0 |    9 |
| gemini-4-neon__calibrated_gt__t1.0_high      | single         |  50 | 0.0%       |      16    | 80.0%      |    0.61 | [0.39, 0.80] |    1 |    9 |
| gemini-4-neon__conceptual__t1.0_high         | single         |  50 | 0.0%       |      16    | 78.0%      |    0.58 | [0.36, 0.76] |    0 |   11 |
| gemini-4-neon__standard__t1.0_high           | single         |  50 | 0.0%       |      16    | 66.0%      |    0.36 | [0.19, 0.55] |    0 |   17 |
| gemini-4-neon__strict__t1.0_high             | single         |  50 | 0.0%       |      16    | 50.0%      |    0.1  | [0.00, 0.22] |    0 |   25 |
