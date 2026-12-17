# Prompt and Model Comparison (batch1)

Reference: majority of 3 human raters. 95% bootstrap CIs (2000 resamples). Small-n intervals are wide.

| run                                                | temp   | thinking   |   n | pass   | acc   |   f1 |   kappa | kappa_95ci   |   TP |   TN |   FP |   FN | p_vs_prod   |
|:---------------------------------------------------|:-------|:-----------|----:|:-------|:------|-----:|--------:|:-------------|-----:|-----:|-----:|-----:|:------------|
| ext-consensus__n2_audit__run1                      | 0.0    | -          |  50 | 28.0%  | 78.0% | 0.72 |    0.56 | [0.36, 0.76] |   14 |   25 |    0 |   11 | 0.344       |
| ext-gemini-2.5__n2_audit__run1                     | 0.0    | -          |  50 | 38.0%  | 80.0% | 0.77 |    0.6  | [0.37, 0.80] |   17 |   23 |    2 |    8 | 0.453       |
| ext-gpt-5-nano__n2_audit__run1                     | 0.0    | -          |  50 | 26.0%  | 72.0% | 0.63 |    0.44 | [0.22, 0.66] |   12 |   24 |    1 |   13 | 0.092       |
| ext-haiku-4.5__n2_audit__run1                      | 0.0    | -          |  50 | 36.0%  | 82.0% | 0.79 |    0.64 | [0.44, 0.84] |   17 |   24 |    1 |    8 | 0.754       |
| gemini-2.5-flash__calibrated_gt__t1.0__run1        | 1.0    | -          |  50 | 46.0%  | 84.0% | 0.83 |    0.68 | [0.47, 0.84] |   20 |   22 |    3 |    5 | 1.000       |
| gemini-2.5-flash__conceptual__t1.0__run1           | 1.0    | -          |  50 | 34.0%  | 84.0% | 0.81 |    0.68 | [0.49, 0.87] |   17 |   25 |    0 |    8 | 1.000       |
| gemini-2.5-flash__standard__run1                   | 0.0    | -          |  50 | 20.0%  | 70.0% | 0.57 |    0.4  | [0.20, 0.61] |   10 |   25 |    0 |   15 | 0.039       |
| gemini-2.5-flash__standard__t1.0__run1             | 1.0    | -          |  50 | 20.0%  | 70.0% | 0.57 |    0.4  | [0.20, 0.61] |   10 |   25 |    0 |   15 | 0.039       |
| gemini-2.5-flash__strict__t1.0__run1               | 1.0    | -          |  50 | 8.0%   | 58.0% | 0.28 |    0.16 | [0.03, 0.34] |    4 |   25 |    0 |   21 | 0.001       |
| gemini-2.5-flash__untuned_baseline__t1.0__run1     | 1.0    | -          |  50 | 46.0%  | 84.0% | 0.83 |    0.68 | [0.47, 0.88] |   20 |   22 |    3 |    5 | 1.000       |
| gemini-3.5-flash__calibrated_gt__t1.0_med__run1    | 1.0    | MEDIUM     |  50 | 48.0%  | 86.0% | 0.86 |    0.72 | [0.52, 0.88] |   21 |   22 |    3 |    4 | 1.000       |
| gemini-3.5-flash__conceptual__run1                 | 0.0    | -          |  50 | 44.0%  | 90.0% | 0.89 |    0.8  | [0.63, 0.96] |   21 |   24 |    1 |    4 | 0.754       |
| gemini-3.5-flash__conceptual__t1.0_med__run1       | 1.0    | MEDIUM     |  50 | 38.0%  | 84.0% | 0.82 |    0.68 | [0.47, 0.87] |   18 |   24 |    1 |    7 | 1.000       |
| gemini-3.5-flash__loose_maryam__t1.0_med__run1     | 1.0    | MEDIUM     |  50 | 20.0%  | 70.0% | 0.57 |    0.4  | [0.21, 0.62] |   10 |   25 |    0 |   15 | 0.039       |
| gemini-3.5-flash__standard__run1                   | 0.0    | -          |  50 | 18.0%  | 68.0% | 0.53 |    0.36 | [0.17, 0.57] |    9 |   25 |    0 |   16 | 0.022       |
| gemini-3.5-flash__standard__t1.0_med__run1         | 1.0    | MEDIUM     |  50 | 18.0%  | 68.0% | 0.53 |    0.36 | [0.17, 0.57] |    9 |   25 |    0 |   16 | 0.022       |
| gemini-3.5-flash__strict__run1                     | 0.0    | -          |  50 | 12.0%  | 62.0% | 0.39 |    0.24 | [0.09, 0.44] |    6 |   25 |    0 |   19 | 0.004       |
| gemini-3.5-flash__strict__t1.0_med__run1           | 1.0    | MEDIUM     |  50 | 14.0%  | 64.0% | 0.44 |    0.28 | [0.11, 0.49] |    7 |   25 |    0 |   18 | 0.007       |
| gemini-3.5-flash__untuned_baseline__t0.0__run1     | 0.0    | MEDIUM     |  50 | 48.0%  | 90.0% | 0.9  |    0.8  | [0.63, 0.96] |   22 |   23 |    2 |    3 | 0.727       |
| gemini-3.5-flash__untuned_baseline__t1.0__run1     | 1.0    | MEDIUM     |  49 | 44.9%  | 83.7% | 0.83 |    0.67 | [0.46, 0.88] |   19 |   22 |    3 |    5 | 1.000       |
| gemini-3.5-flash__untuned_baseline__t1.0_med__run1 | 1.0    | MEDIUM     |  50 | 44.0%  | 90.0% | 0.89 |    0.8  | [0.61, 0.96] |   21 |   24 |    1 |    4 | 0.688       |
| gemini-3.5-flash__untuned_baseline__t1.0_med__run2 | 1.0    | MEDIUM     |  50 | 48.0%  | 90.0% | 0.9  |    0.8  | [0.62, 0.96] |   22 |   23 |    2 |    3 | 0.727       |
| gemini-3.5-flash__untuned_baseline__t1.0_med__run3 | 1.0    | MEDIUM     |  50 | 48.0%  | 90.0% | 0.9  |    0.8  | [0.63, 0.96] |   22 |   23 |    2 |    3 | 0.727       |
| gemini-4-neon__calibrated_gt__t1.0_high__run1      | 1.0    | HIGH       |  50 | 42.0%  | 88.0% | 0.87 |    0.76 | [0.57, 0.92] |   20 |   24 |    1 |    5 | 1.000       |
| gemini-4-neon__calibrated_gt__t1.0_low__run1       | 1.0    | LOW        |  50 | 48.0%  | 90.0% | 0.9  |    0.8  | [0.63, 0.96] |   22 |   23 |    2 |    3 | 0.727       |
| gemini-4-neon__calibrated_gt__t1.0_med__run1       | 1.0    | MEDIUM     |  50 | 46.0%  | 84.0% | 0.83 |    0.68 | [0.46, 0.88] |   20 |   22 |    3 |    5 | 1.000       |
| gemini-4-neon__conceptual__t1.0_high__run1         | 1.0    | HIGH       |  50 | 30.0%  | 76.0% | 0.7  |    0.52 | [0.30, 0.73] |   14 |   24 |    1 |   11 | 0.180       |
| gemini-4-neon__loose_maryam__t1.0_high__run1       | 1.0    | HIGH       |  50 | 22.0%  | 72.0% | 0.61 |    0.44 | [0.24, 0.66] |   11 |   25 |    0 |   14 | 0.065       |
| gemini-4-neon__loose_maryam__t1.0_low__run1        | 1.0    | LOW        |  50 | 22.0%  | 72.0% | 0.61 |    0.44 | [0.23, 0.65] |   11 |   25 |    0 |   14 | 0.065       |
| gemini-4-neon__loose_maryam__t1.0_med__run1        | 1.0    | MEDIUM     |  50 | 20.0%  | 70.0% | 0.57 |    0.4  | [0.20, 0.62] |   10 |   25 |    0 |   15 | 0.039       |
| gemini-4-neon__standard__t1.0_high__run1           | 1.0    | HIGH       |  50 | 20.0%  | 70.0% | 0.57 |    0.4  | [0.20, 0.62] |   10 |   25 |    0 |   15 | 0.039       |
| gemini-4-neon__strict__t1.0_high__run1             | 1.0    | HIGH       |  50 | 10.0%  | 60.0% | 0.33 |    0.2  | [0.05, 0.39] |    5 |   25 |    0 |   20 | 0.002       |
| gemini-4-neon__untuned_baseline__run1              | 1.0    | HIGH       |  50 | 40.0%  | 86.0% | 0.84 |    0.72 | [0.52, 0.88] |   19 |   24 |    1 |    6 | 1.000       |
| gemini-4-neon__untuned_baseline__t0.0_medium__run1 | 0.0    | MEDIUM     |  50 | 40.0%  | 86.0% | 0.84 |    0.72 | [0.52, 0.88] |   19 |   24 |    1 |    6 | 1.000       |
| gemini-4-neon__untuned_baseline__t0.0_xhigh__run1  | 0.0    | XHIGH      |  46 | 34.8%  | 84.8% | 0.81 |    0.69 | [0.47, 0.87] |   15 |   24 |    1 |    6 | 0.453       |
| gemini-4-neon__untuned_baseline__t1.0_high__run1   | 1.0    | HIGH       |  50 | 38.0%  | 84.0% | 0.82 |    0.68 | [0.47, 0.88] |   18 |   24 |    1 |    7 | 1.000       |
| gemini-4-neon__untuned_baseline__t1.0_high__run2   | 1.0    | HIGH       |  50 | 40.0%  | 86.0% | 0.84 |    0.72 | [0.52, 0.88] |   19 |   24 |    1 |    6 | 1.000       |
| gemini-4-neon__untuned_baseline__t1.0_high__run3   | 1.0    | HIGH       |  50 | 40.0%  | 86.0% | 0.84 |    0.72 | [0.52, 0.88] |   19 |   24 |    1 |    6 | 1.000       |
| gemini-4-neon__untuned_baseline__t1.0_low__run1    | 1.0    | LOW        |  50 | 44.0%  | 90.0% | 0.89 |    0.8  | [0.63, 0.96] |   21 |   24 |    1 |    4 | 0.688       |
| gemini-4-neon__untuned_baseline__t1.0_medium__run1 | 1.0    | MEDIUM     |  50 | 42.0%  | 88.0% | 0.87 |    0.76 | [0.57, 0.92] |   20 |   24 |    1 |    5 | 1.000       |
| gemini-4-neon__untuned_baseline__t1.0_xhigh__run1  | 1.0    | XHIGH      |  43 | 32.6%  | 88.4% | 0.85 |    0.76 | [0.54, 0.94] |   14 |   24 |    0 |    5 | 1.000       |
| production__prod__run1                             | -      | -          |  50 | 44.0%  | 86.0% | 0.85 |    0.72 | [0.52, 0.88] |   20 |   23 |    2 |    5 | -           |
