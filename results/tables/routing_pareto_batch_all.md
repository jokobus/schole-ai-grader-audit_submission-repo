# Cost-Accuracy Routing Pareto (batch_all)

Strong target: gemini-4-neon__untuned_baseline__t1.0_low__run1. Relative costs from configs/model_costs.json.

| strategy                                     | type           |    n | esc_rate   |   rel_cost | accuracy   |   kappa | kappa_95ci   |   FP |   FN |
|:---------------------------------------------|:---------------|-----:|:-----------|-----------:|:-----------|--------:|:-------------|-----:|-----:|
| gemini-2.5-flash__untuned_baseline__t1.0     | single         | 2089 | 0.0%       |       1    | 87.6%      |    0.75 | [0.72, 0.78] |  120 |  140 |
| production__prod                             | single         | 2089 | 0.0%       |       1    | 80.5%      |    0.61 | [0.58, 0.64] |  219 |  188 |
| margin(gemini-2.5-flash(untu),t=0.15)        | margin_cascade | 2089 | 15.1%      |       2.45 | 91.7%      |    0.83 | [0.81, 0.86] |  116 |   57 |
| gemini-3.5-flash__calibrated_gt__t1.0_med    | single         | 2089 | 0.0%       |       3    | 91.0%      |    0.82 | [0.79, 0.84] |  100 |   89 |
| gemini-3.5-flash__untuned_baseline__t1.0_med | single         | 2089 | 0.0%       |       3    | 90.7%      |    0.81 | [0.79, 0.84] |  126 |   69 |
| margin(gemini-2.5-flash(untu),t=0.25)        | margin_cascade | 2089 | 26.5%      |       3.54 | 93.9%      |    0.88 | [0.86, 0.90] |  107 |   20 |
| margin(gemini-3.5-flash(untu),t=0.15)        | margin_cascade | 2089 | 10.5%      |       4.01 | 92.5%      |    0.85 | [0.83, 0.87] |  119 |   37 |
| margin(gemini-2.5-flash(untu),t=0.35)        | margin_cascade | 2089 | 37.3%      |       4.58 | 95.9%      |    0.92 | [0.90, 0.93] |   79 |    7 |
| margin(gemini-3.5-flash(cali),t=0.15)        | margin_cascade | 2089 | 19.4%      |       4.86 | 94.3%      |    0.89 | [0.87, 0.91] |  100 |   19 |
| margin(gemini-3.5-flash(cali),t=0.25)        | margin_cascade | 2089 | 20.1%      |       4.93 | 94.3%      |    0.89 | [0.87, 0.91] |  100 |   19 |
| 3vote_maj(prod+2.5+3.5)                      | cheap_vote     | 2089 | 0.0%       |       5    | 90.1%      |    0.8  | [0.78, 0.83] |  117 |   90 |
| disagree(2.5+3.5->gemini-4-neon)             | cascade        | 2089 | 12.0%      |       5.15 | 95.1%      |    0.9  | [0.88, 0.92] |   59 |   43 |
| margin(gemini-3.5-flash(untu),t=0.25)        | margin_cascade | 2089 | 23.8%      |       5.28 | 94.9%      |    0.9  | [0.88, 0.92] |   93 |   13 |
| disagree(prod+3.5->gemini-4-neon)            | cascade        | 2089 | 17.3%      |       5.66 | 94.3%      |    0.89 | [0.86, 0.91] |   76 |   44 |
| margin(gemini-3.5-flash(untu),t=0.35)        | margin_cascade | 2089 | 40.0%      |       6.84 | 97.7%      |    0.95 | [0.94, 0.97] |   44 |    5 |
| llm_triage_3tier(gemini-2.5-flash)           | triage_llm     | 2089 | 64.9%      |       7.48 | 96.9%      |    0.94 | [0.92, 0.95] |   35 |   29 |
| llm_triage_2tier(gemini-2.5-flash)           | triage_llm     | 2089 | 64.9%      |       7.68 | 97.3%      |    0.95 | [0.93, 0.96] |   35 |   22 |
| rule_triage(explain|11-25w)                  | triage_rule    | 2089 | 73.9%      |       7.87 | 98.4%      |    0.97 | [0.96, 0.98] |   21 |   13 |
| margin(gemini-3.5-flash(cali),t=0.35)        | margin_cascade | 2089 | 52.3%      |       8.02 | 99.0%      |    0.98 | [0.97, 0.99] |   12 |    8 |
| gemini-4-neon__untuned_baseline__t1.0_low    | single         | 2089 | 0.0%       |       9.6  | 100.0%     |    1    | [1.00, 1.00] |    0 |    0 |
