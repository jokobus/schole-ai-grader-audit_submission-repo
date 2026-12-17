# Prompt and Model Comparison (batch100)

Reference: majority of 3 human raters. 95% bootstrap CIs (2000 resamples). Small-n intervals are wide.

| run                                                | temp   | thinking   |   n | pass   | acc   |   f1 |   kappa | kappa_95ci   |   TP |   TN |   FP |   FN | p_vs_prod   |
|:---------------------------------------------------|:-------|:-----------|----:|:-------|:------|-----:|--------:|:-------------|-----:|-----:|-----:|-----:|:------------|
| gemini-2.5-flash__calibrated_gt__t1.0__run1        | 1.0    | -          | 100 | 44.0%  | 83.0% | 0.82 |    0.66 | [0.51, 0.80] |   40 |   43 |    4 |   13 | 0.607       |
| gemini-2.5-flash__conceptual__t1.0__run1           | 1.0    | -          | 100 | 32.0%  | 79.0% | 0.75 |    0.59 | [0.44, 0.73] |   32 |   47 |    0 |   21 | 0.167       |
| gemini-2.5-flash__standard__t1.0__run1             | 1.0    | -          | 100 | 20.0%  | 67.0% | 0.55 |    0.36 | [0.23, 0.50] |   20 |   47 |    0 |   33 | 0.000       |
| gemini-2.5-flash__strict__t1.0__run1               | 1.0    | -          | 100 | 7.0%   | 54.0% | 0.23 |    0.13 | [0.05, 0.23] |    7 |   47 |    0 |   46 | 0.000       |
| gemini-2.5-flash__untuned_baseline__t1.0__run1     | 1.0    | -          | 100 | 45.0%  | 84.0% | 0.84 |    0.68 | [0.52, 0.80] |   41 |   43 |    4 |   12 | 0.791       |
| gemini-3.5-flash__calibrated_gt__t1.0_med__run1    | 1.0    | MEDIUM     | 100 | 45.0%  | 86.0% | 0.86 |    0.72 | [0.57, 0.84] |   42 |   44 |    3 |   11 | 1.000       |
| gemini-3.5-flash__conceptual__t1.0_med__run1       | 1.0    | MEDIUM     | 100 | 40.0%  | 85.0% | 0.84 |    0.7  | [0.56, 0.82] |   39 |   46 |    1 |   14 | 1.000       |
| gemini-3.5-flash__loose_maryam__t1.0_med__run1     | 1.0    | MEDIUM     | 100 | 25.0%  | 72.0% | 0.64 |    0.46 | [0.32, 0.60] |   25 |   47 |    0 |   28 | 0.004       |
| gemini-3.5-flash__standard__t1.0_med__run1         | 1.0    | MEDIUM     | 100 | 24.0%  | 71.0% | 0.62 |    0.44 | [0.29, 0.58] |   24 |   47 |    0 |   29 | 0.003       |
| gemini-3.5-flash__strict__t1.0_med__run1           | 1.0    | MEDIUM     | 100 | 11.0%  | 58.0% | 0.34 |    0.2  | [0.10, 0.32] |   11 |   47 |    0 |   42 | 0.000       |
| gemini-3.5-flash__untuned_baseline__t1.0_med__run1 | 1.0    | MEDIUM     | 100 | 44.0%  | 87.0% | 0.87 |    0.74 | [0.60, 0.86] |   42 |   45 |    2 |   11 | 1.000       |
| gemini-4-neon__calibrated_gt__t1.0_high__run1      | 1.0    | HIGH       | 100 | 41.0%  | 84.0% | 0.83 |    0.68 | [0.54, 0.82] |   39 |   45 |    2 |   14 | 0.804       |
| gemini-4-neon__calibrated_gt__t1.0_low__run1       | 1.0    | LOW        | 100 | 45.0%  | 86.0% | 0.86 |    0.72 | [0.58, 0.84] |   42 |   44 |    3 |   11 | 1.000       |
| gemini-4-neon__conceptual__t1.0_high__run1         | 1.0    | HIGH       | 100 | 32.0%  | 77.0% | 0.73 |    0.55 | [0.40, 0.69] |   31 |   46 |    1 |   22 | 0.064       |
| gemini-4-neon__multi_agent_indep_noref__run1       | 1.0    | HIGH       |  89 | 33.7%  | 80.9% | 0.77 |    0.61 | [0.45, 0.77] |   28 |   44 |    2 |   15 | 0.629       |
| gemini-4-neon__multi_agent_indep_optref__run1      | 1.0    | HIGH       |  88 | 37.5%  | 81.8% | 0.79 |    0.64 | [0.48, 0.79] |   31 |   41 |    2 |   14 | 0.804       |
| gemini-4-neon__multi_agent_reviewed__run1          | 1.0    | HIGH       |  99 | 32.3%  | 77.8% | 0.74 |    0.56 | [0.42, 0.70] |   31 |   46 |    1 |   21 | 0.115       |
| gemini-4-neon__standard__t1.0_high__run1           | 1.0    | HIGH       | 100 | 21.0%  | 68.0% | 0.57 |    0.38 | [0.25, 0.53] |   21 |   47 |    0 |   32 | 0.001       |
| gemini-4-neon__strict__t1.0_high__run1             | 1.0    | HIGH       | 100 | 8.0%   | 55.0% | 0.26 |    0.14 | [0.06, 0.25] |    8 |   47 |    0 |   45 | 0.000       |
| gemini-4-neon__untuned_baseline__t1.0_high__run1   | 1.0    | HIGH       | 100 | 38.0%  | 83.0% | 0.81 |    0.66 | [0.52, 0.80] |   37 |   46 |    1 |   16 | 0.607       |
| gemini-4-neon__untuned_baseline__t1.0_low__run1    | 1.0    | LOW        | 100 | 44.0%  | 87.0% | 0.87 |    0.74 | [0.60, 0.86] |   42 |   45 |    2 |   11 | 1.000       |
| production__prod__run1                             | -      | -          | 100 | 47.0%  | 86.0% | 0.86 |    0.72 | [0.58, 0.84] |   43 |   43 |    4 |   10 | -           |
