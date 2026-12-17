# Dawid-Skene Latent Sensitivity and Specificity (batch1)

EM estimates with Jeffreys (0.5) Laplace smoothing and 400 bootstrap resamples. Label-free AI panel violates conditional independence where prompts/models overlap; compare directly against human_plus_ai on batch1.

| panel             | rater                                              |   n_obs | raw_pass   | est_prev           |   sensitivity | sens_95ci    |   specificity | spec_95ci    |
|:------------------|:---------------------------------------------------|--------:|:-----------|:-------------------|--------------:|:-------------|--------------:|:-------------|
| label_free_ai     | production__prod__run1                             |      50 | 44.0%      | 0.419 [0.28, 0.56] |         0.892 | [0.72, 0.98] |         0.884 | [0.78, 0.98] |
| label_free_ai     | gemini-2.5-flash__untuned_baseline__t1.0__run1     |      50 | 46.0%      | 0.419 [0.28, 0.56] |         0.93  | [0.81, 0.98] |         0.878 | [0.74, 0.98] |
| label_free_ai     | gemini-3.5-flash__untuned_baseline__t1.0_med__run1 |      50 | 44.0%      | 0.419 [0.28, 0.56] |         0.942 | [0.80, 0.98] |         0.92  | [0.81, 0.98] |
| label_free_ai     | gemini-4-neon__untuned_baseline__t1.0_low__run1    |      50 | 44.0%      | 0.419 [0.28, 0.56] |         0.927 | [0.81, 0.98] |         0.909 | [0.79, 0.98] |
| label_free_ai     | ext-haiku-4.5__n2_audit__run1                      |      50 | 36.0%      | 0.419 [0.28, 0.56] |         0.79  | [0.61, 0.93] |         0.942 | [0.84, 0.99] |
| label_free_ai     | ext-gpt-5-nano__n2_audit__run1                     |      50 | 26.0%      | 0.419 [0.28, 0.56] |         0.572 | [0.34, 0.80] |         0.95  | [0.87, 0.99] |
| label_free_no_2.5 | production__prod__run1                             |      50 | 44.0%      | 0.405 [0.27, 0.54] |         0.92  | [0.74, 0.98] |         0.885 | [0.78, 0.98] |
| label_free_no_2.5 | gemini-3.5-flash__untuned_baseline__t1.0_med__run1 |      50 | 44.0%      | 0.405 [0.27, 0.54] |         0.973 | [0.94, 0.98] |         0.921 | [0.81, 0.98] |
| label_free_no_2.5 | gemini-4-neon__untuned_baseline__t1.0_low__run1    |      50 | 44.0%      | 0.405 [0.27, 0.54] |         0.923 | [0.76, 0.98] |         0.887 | [0.77, 0.98] |
| label_free_no_2.5 | ext-haiku-4.5__n2_audit__run1                      |      50 | 36.0%      | 0.405 [0.27, 0.54] |         0.789 | [0.61, 0.94] |         0.925 | [0.81, 0.98] |
| label_free_no_2.5 | ext-gpt-5-nano__n2_audit__run1                     |      50 | 26.0%      | 0.405 [0.27, 0.54] |         0.586 | [0.34, 0.82] |         0.948 | [0.87, 0.99] |
| human_plus_ai     | r1                                                 |      50 | 60.0%      | 0.465 [0.34, 0.60] |         0.936 | [0.81, 0.98] |         0.701 | [0.51, 0.89] |
| human_plus_ai     | r2                                                 |      50 | 52.0%      | 0.465 [0.34, 0.60] |         0.863 | [0.71, 0.98] |         0.78  | [0.57, 0.97] |
| human_plus_ai     | r3                                                 |      50 | 32.0%      | 0.465 [0.34, 0.60] |         0.646 | [0.45, 0.84] |         0.951 | [0.82, 0.98] |
| human_plus_ai     | production__prod__run1                             |      50 | 44.0%      | 0.465 [0.34, 0.60] |         0.818 | [0.63, 0.98] |         0.886 | [0.77, 0.98] |
| human_plus_ai     | gemini-2.5-flash__untuned_baseline__t1.0__run1     |      50 | 46.0%      | 0.465 [0.34, 0.60] |         0.882 | [0.72, 0.98] |         0.905 | [0.71, 0.98] |
| human_plus_ai     | gemini-3.5-flash__untuned_baseline__t1.0_med__run1 |      50 | 44.0%      | 0.465 [0.34, 0.60] |         0.892 | [0.71, 0.98] |         0.95  | [0.85, 0.98] |
| human_plus_ai     | gemini-4-neon__untuned_baseline__t1.0_low__run1    |      50 | 44.0%      | 0.465 [0.34, 0.60] |         0.879 | [0.73, 0.98] |         0.939 | [0.78, 0.98] |
| human_plus_ai     | ext-haiku-4.5__n2_audit__run1                      |      50 | 36.0%      | 0.465 [0.34, 0.60] |         0.76  | [0.56, 0.94] |         0.979 | [0.90, 0.98] |
