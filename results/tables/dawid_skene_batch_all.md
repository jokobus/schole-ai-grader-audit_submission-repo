# Dawid-Skene Latent Sensitivity and Specificity (batch_all)

EM estimates with Jeffreys (0.5) Laplace smoothing and 400 bootstrap resamples. Label-free AI panel violates conditional independence where prompts/models overlap; compare directly against human_plus_ai on batch1.

| panel             | rater                                              |   n_obs | raw_pass   | est_prev           |   sensitivity | sens_95ci    |   specificity | spec_95ci    |
|:------------------|:---------------------------------------------------|--------:|:-----------|:-------------------|--------------:|:-------------|--------------:|:-------------|
| label_free_ai     | production__prod__run1                             |    2089 | 49.8%      | 0.494 [0.47, 0.52] |         0.841 | [0.81, 0.86] |         0.837 | [0.81, 0.86] |
| label_free_ai     | gemini-2.5-flash__untuned_baseline__t1.0__run1     |    2089 | 47.4%      | 0.494 [0.47, 0.52] |         0.891 | [0.87, 0.91] |         0.934 | [0.92, 0.95] |
| label_free_ai     | gemini-3.5-flash__untuned_baseline__t1.0_med__run1 |    2089 | 51.1%      | 0.494 [0.47, 0.52] |         0.974 | [0.96, 0.99] |         0.942 | [0.93, 0.96] |
| label_free_ai     | gemini-4-neon__untuned_baseline__t1.0_low__run1    |    2089 | 48.3%      | 0.494 [0.47, 0.52] |         0.929 | [0.91, 0.95] |         0.952 | [0.94, 0.97] |
| label_free_no_2.5 | production__prod__run1                             |    2089 | 49.8%      | 0.500 [0.47, 0.52] |         0.848 | [0.82, 0.87] |         0.851 | [0.83, 0.87] |
| label_free_no_2.5 | gemini-3.5-flash__untuned_baseline__t1.0_med__run1 |    2089 | 51.1%      | 0.500 [0.47, 0.52] |         0.977 | [0.96, 0.99] |         0.955 | [0.94, 0.97] |
| label_free_no_2.5 | gemini-4-neon__untuned_baseline__t1.0_low__run1    |    2089 | 48.3%      | 0.500 [0.47, 0.52] |         0.92  | [0.90, 0.94] |         0.952 | [0.93, 0.97] |
