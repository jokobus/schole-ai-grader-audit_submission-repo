# Dawid-Skene Latent Sensitivity and Specificity (batch100)

EM estimates with Jeffreys (0.5) Laplace smoothing and 400 bootstrap resamples. Label-free AI panel violates conditional independence where prompts/models overlap; compare directly against human_plus_ai on batch1.

| panel             | rater                                              |   n_obs | raw_pass   | est_prev           |   sensitivity | sens_95ci    |   specificity | spec_95ci    |
|:------------------|:---------------------------------------------------|--------:|:-----------|:-------------------|--------------:|:-------------|--------------:|:-------------|
| label_free_ai     | production__prod__run1                             |     100 | 47.0%      | 0.393 [0.32, 0.50] |         0.982 | [0.79, 0.99] |         0.862 | [0.76, 0.94] |
| label_free_ai     | gemini-2.5-flash__untuned_baseline__t1.0__run1     |     100 | 45.0%      | 0.393 [0.32, 0.50] |         0.96  | [0.86, 0.99] |         0.88  | [0.80, 0.99] |
| label_free_ai     | gemini-3.5-flash__untuned_baseline__t1.0_med__run1 |     100 | 44.0%      | 0.393 [0.32, 0.50] |         0.986 | [0.90, 0.99] |         0.913 | [0.85, 0.99] |
| label_free_ai     | gemini-4-neon__untuned_baseline__t1.0_low__run1    |     100 | 44.0%      | 0.393 [0.32, 0.50] |         0.986 | [0.90, 0.99] |         0.913 | [0.85, 0.99] |
| label_free_no_2.5 | production__prod__run1                             |     100 | 47.0%      | 0.410 [0.32, 0.51] |         0.942 | [0.87, 0.99] |         0.858 | [0.75, 0.94] |
| label_free_no_2.5 | gemini-3.5-flash__untuned_baseline__t1.0_med__run1 |     100 | 44.0%      | 0.410 [0.32, 0.51] |         0.987 | [0.98, 0.99] |         0.939 | [0.89, 0.99] |
| label_free_no_2.5 | gemini-4-neon__untuned_baseline__t1.0_low__run1    |     100 | 44.0%      | 0.410 [0.32, 0.51] |         0.987 | [0.98, 0.99] |         0.939 | [0.87, 0.99] |
| human_plus_ai     | r1                                                 |     100 | 56.0%      | 0.405 [0.32, 0.55] |         0.988 | [0.92, 0.99] |         0.734 | [0.63, 0.89] |
| human_plus_ai     | r2                                                 |     100 | 52.0%      | 0.405 [0.32, 0.55] |         0.861 | [0.73, 0.94] |         0.714 | [0.61, 0.89] |
| human_plus_ai     | r3                                                 |     100 | 45.0%      | 0.405 [0.32, 0.55] |         0.813 | [0.68, 0.93] |         0.797 | [0.69, 0.94] |
| human_plus_ai     | production__prod__run1                             |     100 | 47.0%      | 0.405 [0.32, 0.55] |         0.954 | [0.79, 0.99] |         0.86  | [0.75, 0.96] |
| human_plus_ai     | gemini-2.5-flash__untuned_baseline__t1.0__run1     |     100 | 45.0%      | 0.405 [0.32, 0.55] |         0.938 | [0.76, 0.99] |         0.882 | [0.81, 0.99] |
| human_plus_ai     | gemini-3.5-flash__untuned_baseline__t1.0_med__run1 |     100 | 44.0%      | 0.405 [0.32, 0.55] |         0.983 | [0.80, 0.99] |         0.929 | [0.88, 0.99] |
| human_plus_ai     | gemini-4-neon__untuned_baseline__t1.0_low__run1    |     100 | 44.0%      | 0.405 [0.32, 0.55] |         0.983 | [0.78, 0.99] |         0.929 | [0.86, 0.99] |
