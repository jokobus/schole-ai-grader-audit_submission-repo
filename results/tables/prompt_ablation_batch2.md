# Prompt and Model Comparison (batch2)

Reference: majority of 3 human raters. 95% bootstrap CIs (2000 resamples). Small-n intervals are wide.

| run                                                | temp   | thinking   |   n | pass   | acc   |   f1 |   kappa | kappa_95ci   |   TP |   TN |   FP |   FN | p_vs_prod   |
|:---------------------------------------------------|:-------|:-----------|----:|:-------|:------|-----:|--------:|:-------------|-----:|-----:|-----:|-----:|:------------|
| gemini-2.5-flash__calibrated_gt__t1.0__run1        | 1.0    | -          |  50 | 42.0%  | 82.0% | 0.82 |    0.65 | [0.45, 0.84] |   20 |   21 |    1 |    8 | 0.727       |
| gemini-2.5-flash__conceptual__t1.0__run1           | 1.0    | -          |  50 | 30.0%  | 74.0% | 0.7  |    0.5  | [0.31, 0.72] |   15 |   22 |    0 |   13 | 0.109       |
| gemini-2.5-flash__standard__t1.0__run1             | 1.0    | -          |  50 | 20.0%  | 64.0% | 0.53 |    0.33 | [0.16, 0.53] |   10 |   22 |    0 |   18 | 0.007       |
| gemini-2.5-flash__strict__t1.0__run1               | 1.0    | -          |  50 | 6.0%   | 50.0% | 0.19 |    0.1  | [0.00, 0.23] |    3 |   22 |    0 |   25 | 0.000       |
| gemini-2.5-flash__untuned_baseline__t1.0__run1     | 1.0    | -          |  50 | 44.0%  | 84.0% | 0.84 |    0.68 | [0.49, 0.88] |   21 |   21 |    1 |    7 | 1.000       |
| gemini-3.5-flash__calibrated_gt__t1.0_med__run1    | 1.0    | MEDIUM     |  50 | 42.0%  | 86.0% | 0.86 |    0.73 | [0.53, 0.88] |   21 |   22 |    0 |    7 | 1.000       |
| gemini-3.5-flash__conceptual__t1.0_med__run1       | 1.0    | MEDIUM     |  50 | 42.0%  | 86.0% | 0.86 |    0.73 | [0.53, 0.88] |   21 |   22 |    0 |    7 | 1.000       |
| gemini-3.5-flash__loose_maryam__t1.0_med__run1     | 1.0    | MEDIUM     |  50 | 30.0%  | 74.0% | 0.7  |    0.5  | [0.31, 0.70] |   15 |   22 |    0 |   13 | 0.109       |
| gemini-3.5-flash__standard__t1.0_med__run1         | 1.0    | MEDIUM     |  50 | 30.0%  | 74.0% | 0.7  |    0.5  | [0.31, 0.72] |   15 |   22 |    0 |   13 | 0.109       |
| gemini-3.5-flash__strict__t1.0_med__run1           | 1.0    | MEDIUM     |  50 | 8.0%   | 52.0% | 0.25 |    0.13 | [0.03, 0.28] |    4 |   22 |    0 |   24 | 0.000       |
| gemini-3.5-flash__untuned_baseline__t1.0_med__run1 | 1.0    | MEDIUM     |  50 | 44.0%  | 84.0% | 0.84 |    0.68 | [0.47, 0.88] |   21 |   21 |    1 |    7 | 1.000       |
| gemini-4-neon__calibrated_gt__t1.0_high__run1      | 1.0    | HIGH       |  50 | 40.0%  | 80.0% | 0.79 |    0.61 | [0.39, 0.80] |   19 |   21 |    1 |    9 | 0.508       |
| gemini-4-neon__calibrated_gt__t1.0_low__run1       | 1.0    | LOW        |  50 | 42.0%  | 82.0% | 0.82 |    0.65 | [0.43, 0.84] |   20 |   21 |    1 |    8 | 0.727       |
| gemini-4-neon__conceptual__t1.0_high__run1         | 1.0    | HIGH       |  50 | 34.0%  | 78.0% | 0.76 |    0.58 | [0.36, 0.76] |   17 |   22 |    0 |   11 | 0.344       |
| gemini-4-neon__standard__t1.0_high__run1           | 1.0    | HIGH       |  50 | 22.0%  | 66.0% | 0.56 |    0.36 | [0.19, 0.55] |   11 |   22 |    0 |   17 | 0.013       |
| gemini-4-neon__strict__t1.0_high__run1             | 1.0    | HIGH       |  50 | 6.0%   | 50.0% | 0.19 |    0.1  | [0.00, 0.22] |    3 |   22 |    0 |   25 | 0.000       |
| gemini-4-neon__untuned_baseline__t1.0_high__run1   | 1.0    | HIGH       |  50 | 38.0%  | 82.0% | 0.81 |    0.65 | [0.45, 0.84] |   19 |   22 |    0 |    9 | 0.727       |
| gemini-4-neon__untuned_baseline__t1.0_low__run1    | 1.0    | LOW        |  50 | 44.0%  | 84.0% | 0.84 |    0.68 | [0.47, 0.88] |   21 |   21 |    1 |    7 | 1.000       |
| production__prod__run1                             | -      | -          |  50 | 50.0%  | 86.0% | 0.87 |    0.72 | [0.51, 0.88] |   23 |   20 |    2 |    5 | -           |
