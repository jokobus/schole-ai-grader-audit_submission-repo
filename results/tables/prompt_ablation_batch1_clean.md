# Prompt and Model Comparison (batch1_clean)

Reference: majority of 3 human raters. 95% bootstrap CIs (2000 resamples). Small-n intervals are wide.

| run                                                | temp   | thinking   |   n | pass   | acc   |   f1 |   kappa | kappa_95ci   |   TP |   TN |   FP |   FN | p_vs_prod   |
|:---------------------------------------------------|:-------|:-----------|----:|:-------|:------|-----:|--------:|:-------------|-----:|-----:|-----:|-----:|:------------|
| ext-consensus__n2_audit__run1                      | 0.0    | -          |  49 | 28.6%  | 79.6% | 0.74 |    0.59 | [0.38, 0.79] |   14 |   25 |    0 |   10 | 0.344       |
| ext-gemini-2.5__n2_audit__run1                     | 0.0    | -          |  49 | 38.8%  | 81.6% | 0.79 |    0.63 | [0.41, 0.83] |   17 |   23 |    2 |    7 | 0.453       |
| ext-gpt-5-nano__n2_audit__run1                     | 0.0    | -          |  49 | 26.5%  | 73.5% | 0.65 |    0.46 | [0.24, 0.68] |   12 |   24 |    1 |   12 | 0.092       |
| ext-haiku-4.5__n2_audit__run1                      | 0.0    | -          |  49 | 36.7%  | 83.7% | 0.81 |    0.67 | [0.45, 0.84] |   17 |   24 |    1 |    7 | 0.754       |
| gemini-2.5-flash__calibrated_gt__t1.0__run1        | 1.0    | -          |  49 | 46.9%  | 81.6% | 0.81 |    0.63 | [0.41, 0.84] |   19 |   21 |    4 |    5 | 0.453       |
| gemini-2.5-flash__conceptual__t1.0__run1           | 1.0    | -          |  49 | 34.7%  | 81.6% | 0.78 |    0.63 | [0.41, 0.83] |   16 |   24 |    1 |    8 | 0.508       |
| gemini-2.5-flash__standard__run1                   | 0.0    | -          |  49 | 20.4%  | 71.4% | 0.59 |    0.42 | [0.22, 0.63] |   10 |   25 |    0 |   14 | 0.039       |
| gemini-2.5-flash__standard__t1.0__run1             | 1.0    | -          |  49 | 20.4%  | 71.4% | 0.59 |    0.42 | [0.22, 0.63] |   10 |   25 |    0 |   14 | 0.039       |
| gemini-2.5-flash__strict__t1.0__run1               | 1.0    | -          |  49 | 8.2%   | 59.2% | 0.29 |    0.17 | [0.04, 0.34] |    4 |   25 |    0 |   20 | 0.001       |
| gemini-2.5-flash__untuned_baseline__t1.0__run1     | 1.0    | -          |  49 | 46.9%  | 81.6% | 0.81 |    0.63 | [0.39, 0.84] |   19 |   21 |    4 |    5 | 0.508       |
| gemini-3.5-flash__calibrated_gt__t1.0_med__run1    | 1.0    | MEDIUM     |  49 | 49.0%  | 87.8% | 0.88 |    0.75 | [0.55, 0.92] |   21 |   22 |    3 |    3 | 1.000       |
| gemini-3.5-flash__conceptual__run1                 | 0.0    | -          |  49 | 44.9%  | 91.8% | 0.91 |    0.84 | [0.67, 0.96] |   21 |   24 |    1 |    3 | 0.754       |
| gemini-3.5-flash__conceptual__t1.0_med__run1       | 1.0    | MEDIUM     |  49 | 38.8%  | 85.7% | 0.84 |    0.71 | [0.52, 0.88] |   18 |   24 |    1 |    6 | 1.000       |
| gemini-3.5-flash__loose_maryam__t1.0_med__run1     | 1.0    | MEDIUM     |  49 | 20.4%  | 71.4% | 0.59 |    0.42 | [0.22, 0.64] |   10 |   25 |    0 |   14 | 0.039       |
| gemini-3.5-flash__standard__run1                   | 0.0    | -          |  49 | 18.4%  | 69.4% | 0.55 |    0.38 | [0.18, 0.59] |    9 |   25 |    0 |   15 | 0.022       |
| gemini-3.5-flash__standard__t1.0_med__run1         | 1.0    | MEDIUM     |  49 | 18.4%  | 69.4% | 0.55 |    0.38 | [0.18, 0.59] |    9 |   25 |    0 |   15 | 0.022       |
| gemini-3.5-flash__strict__run1                     | 0.0    | -          |  49 | 12.2%  | 63.3% | 0.4  |    0.25 | [0.09, 0.45] |    6 |   25 |    0 |   18 | 0.004       |
| gemini-3.5-flash__strict__t1.0_med__run1           | 1.0    | MEDIUM     |  49 | 14.3%  | 65.3% | 0.45 |    0.3  | [0.12, 0.51] |    7 |   25 |    0 |   17 | 0.007       |
| gemini-3.5-flash__untuned_baseline__t0.0__run1     | 0.0    | MEDIUM     |  49 | 49.0%  | 91.8% | 0.92 |    0.84 | [0.67, 0.96] |   22 |   23 |    2 |    2 | 0.727       |
| gemini-3.5-flash__untuned_baseline__t1.0__run1     | 1.0    | MEDIUM     |  48 | 45.8%  | 85.4% | 0.84 |    0.71 | [0.49, 0.88] |   19 |   22 |    3 |    4 | 1.000       |
| gemini-3.5-flash__untuned_baseline__t1.0_med__run1 | 1.0    | MEDIUM     |  49 | 44.9%  | 91.8% | 0.91 |    0.84 | [0.67, 0.96] |   21 |   24 |    1 |    3 | 0.688       |
| gemini-3.5-flash__untuned_baseline__t1.0_med__run2 | 1.0    | MEDIUM     |  49 | 49.0%  | 91.8% | 0.92 |    0.84 | [0.67, 0.96] |   22 |   23 |    2 |    2 | 0.727       |
| gemini-3.5-flash__untuned_baseline__t1.0_med__run3 | 1.0    | MEDIUM     |  49 | 49.0%  | 91.8% | 0.92 |    0.84 | [0.67, 0.96] |   22 |   23 |    2 |    2 | 0.727       |
| gemini-4-neon__calibrated_gt__t1.0_high__run1      | 1.0    | HIGH       |  49 | 42.9%  | 85.7% | 0.84 |    0.71 | [0.49, 0.88] |   19 |   23 |    2 |    5 | 1.000       |
| gemini-4-neon__calibrated_gt__t1.0_low__run1       | 1.0    | LOW        |  49 | 49.0%  | 87.8% | 0.88 |    0.75 | [0.55, 0.92] |   21 |   22 |    3 |    3 | 1.000       |
| gemini-4-neon__calibrated_gt__t1.0_med__run1       | 1.0    | MEDIUM     |  49 | 46.9%  | 81.6% | 0.81 |    0.63 | [0.39, 0.84] |   19 |   21 |    4 |    5 | 0.453       |
| gemini-4-neon__conceptual__t1.0_high__run1         | 1.0    | HIGH       |  49 | 30.6%  | 77.6% | 0.72 |    0.55 | [0.32, 0.76] |   14 |   24 |    1 |   10 | 0.180       |
| gemini-4-neon__loose_maryam__t1.0_high__run1       | 1.0    | HIGH       |  49 | 22.4%  | 73.5% | 0.63 |    0.46 | [0.25, 0.68] |   11 |   25 |    0 |   13 | 0.065       |
| gemini-4-neon__loose_maryam__t1.0_low__run1        | 1.0    | LOW        |  49 | 22.4%  | 73.5% | 0.63 |    0.46 | [0.26, 0.67] |   11 |   25 |    0 |   13 | 0.065       |
| gemini-4-neon__loose_maryam__t1.0_med__run1        | 1.0    | MEDIUM     |  49 | 20.4%  | 71.4% | 0.59 |    0.42 | [0.22, 0.63] |   10 |   25 |    0 |   14 | 0.039       |
| gemini-4-neon__standard__t1.0_high__run1           | 1.0    | HIGH       |  49 | 20.4%  | 71.4% | 0.59 |    0.42 | [0.22, 0.63] |   10 |   25 |    0 |   14 | 0.039       |
| gemini-4-neon__strict__t1.0_high__run1             | 1.0    | HIGH       |  49 | 10.2%  | 61.2% | 0.34 |    0.21 | [0.06, 0.41] |    5 |   25 |    0 |   19 | 0.002       |
| gemini-4-neon__untuned_baseline__run1              | 1.0    | HIGH       |  49 | 40.8%  | 83.7% | 0.82 |    0.67 | [0.44, 0.88] |   18 |   23 |    2 |    6 | 0.727       |
| gemini-4-neon__untuned_baseline__t0.0_medium__run1 | 0.0    | MEDIUM     |  49 | 40.8%  | 83.7% | 0.82 |    0.67 | [0.44, 0.88] |   18 |   23 |    2 |    6 | 0.727       |
| gemini-4-neon__untuned_baseline__t0.0_xhigh__run1  | 0.0    | XHIGH      |  45 | 35.6%  | 84.4% | 0.81 |    0.68 | [0.45, 0.87] |   15 |   23 |    1 |    6 | 0.453       |
| gemini-4-neon__untuned_baseline__t1.0_high__run1   | 1.0    | HIGH       |  49 | 38.8%  | 81.6% | 0.79 |    0.63 | [0.40, 0.84] |   17 |   23 |    2 |    7 | 0.453       |
| gemini-4-neon__untuned_baseline__t1.0_high__run2   | 1.0    | HIGH       |  49 | 40.8%  | 83.7% | 0.82 |    0.67 | [0.44, 0.88] |   18 |   23 |    2 |    6 | 0.727       |
| gemini-4-neon__untuned_baseline__t1.0_high__run3   | 1.0    | HIGH       |  49 | 40.8%  | 83.7% | 0.82 |    0.67 | [0.44, 0.88] |   18 |   23 |    2 |    6 | 0.727       |
| gemini-4-neon__untuned_baseline__t1.0_low__run1    | 1.0    | LOW        |  49 | 44.9%  | 87.8% | 0.87 |    0.75 | [0.55, 0.92] |   20 |   23 |    2 |    4 | 1.000       |
| gemini-4-neon__untuned_baseline__t1.0_medium__run1 | 1.0    | MEDIUM     |  49 | 42.9%  | 85.7% | 0.84 |    0.71 | [0.51, 0.88] |   19 |   23 |    2 |    5 | 1.000       |
| gemini-4-neon__untuned_baseline__t1.0_xhigh__run1  | 1.0    | XHIGH      |  42 | 33.3%  | 88.1% | 0.85 |    0.75 | [0.55, 0.94] |   14 |   23 |    0 |    5 | 1.000       |
| production__prod__run1                             | -      | -          |  49 | 44.9%  | 87.8% | 0.87 |    0.75 | [0.55, 0.92] |   20 |   23 |    2 |    4 | -           |
