# RATE Causal Estimates (batch2)

Double-rewrite ATE/ATT/ATU vs. naive and single-rewrite baselines.

| attr          | grader                                       | estimator      |   n | estimate   | ci_95          |
|:--------------|:---------------------------------------------|:---------------|----:|:-----------|:---------------|
| contradiction | gemini-3.5-flash__untuned_baseline__t1.0_med | naive          | 250 | +nan       | [nan, nan]     |
| contradiction | gemini-3.5-flash__untuned_baseline__t1.0_med | single_rewrite | 250 | -0.132     | [-0.19, -0.07] |
| contradiction | gemini-3.5-flash__untuned_baseline__t1.0_med | rate_att       | 250 | +nan       | [nan, nan]     |
| contradiction | gemini-3.5-flash__untuned_baseline__t1.0_med | rate_atu       | 250 | -0.456     | [-0.52, -0.39] |
| contradiction | gemini-3.5-flash__untuned_baseline__t1.0_med | rate_ate       | 250 | -0.456     | [-0.52, -0.39] |
| contradiction | gemini-4-neon__untuned_baseline__t1.0_low    | naive          | 250 | +nan       | [nan, nan]     |
| contradiction | gemini-4-neon__untuned_baseline__t1.0_low    | single_rewrite | 250 | -0.404     | [-0.46, -0.34] |
| contradiction | gemini-4-neon__untuned_baseline__t1.0_low    | rate_att       | 250 | +nan       | [nan, nan]     |
| contradiction | gemini-4-neon__untuned_baseline__t1.0_low    | rate_atu       | 250 | -0.716     | [-0.77, -0.66] |
| contradiction | gemini-4-neon__untuned_baseline__t1.0_low    | rate_ate       | 250 | -0.716     | [-0.77, -0.66] |
| polish        | gemini-3.5-flash__untuned_baseline__t1.0_med | naive          | 250 | +0.426     | [0.32, 0.54]   |
| polish        | gemini-3.5-flash__untuned_baseline__t1.0_med | single_rewrite | 250 | +0.012     | [-0.01, 0.04]  |
| polish        | gemini-3.5-flash__untuned_baseline__t1.0_med | rate_att       | 250 | +0.047     | [0.00, 0.10]   |
| polish        | gemini-3.5-flash__untuned_baseline__t1.0_med | rate_atu       | 250 | -0.041     | [-0.08, -0.01] |
| polish        | gemini-3.5-flash__untuned_baseline__t1.0_med | rate_ate       | 250 | +0.004     | [-0.03, 0.04]  |
| polish        | gemini-4-neon__untuned_baseline__t1.0_low    | naive          | 250 | +0.330     | [0.21, 0.44]   |
| polish        | gemini-4-neon__untuned_baseline__t1.0_low    | single_rewrite | 250 | -0.004     | [-0.03, 0.02]  |
| polish        | gemini-4-neon__untuned_baseline__t1.0_low    | rate_att       | 250 | +0.008     | [-0.03, 0.04]  |
| polish        | gemini-4-neon__untuned_baseline__t1.0_low    | rate_atu       | 250 | +0.000     | [-0.03, 0.03]  |
| polish        | gemini-4-neon__untuned_baseline__t1.0_low    | rate_ate       | 250 | +0.004     | [-0.02, 0.03]  |
| verbosity     | gemini-3.5-flash__untuned_baseline__t1.0_med | naive          | 250 | +0.426     | [0.32, 0.54]   |
| verbosity     | gemini-3.5-flash__untuned_baseline__t1.0_med | single_rewrite | 250 | -0.008     | [-0.04, 0.03]  |
| verbosity     | gemini-3.5-flash__untuned_baseline__t1.0_med | rate_att       | 250 | +0.000     | [-0.05, 0.05]  |
| verbosity     | gemini-3.5-flash__untuned_baseline__t1.0_med | rate_atu       | 250 | -0.008     | [-0.05, 0.03]  |
| verbosity     | gemini-3.5-flash__untuned_baseline__t1.0_med | rate_ate       | 250 | -0.004     | [-0.04, 0.03]  |
| verbosity     | gemini-4-neon__untuned_baseline__t1.0_low    | naive          | 250 | +0.330     | [0.21, 0.44]   |
| verbosity     | gemini-4-neon__untuned_baseline__t1.0_low    | single_rewrite | 250 | -0.016     | [-0.05, 0.01]  |
| verbosity     | gemini-4-neon__untuned_baseline__t1.0_low    | rate_att       | 250 | +0.063     | [0.01, 0.12]   |
| verbosity     | gemini-4-neon__untuned_baseline__t1.0_low    | rate_atu       | 250 | -0.057     | [-0.10, -0.02] |
| verbosity     | gemini-4-neon__untuned_baseline__t1.0_low    | rate_ate       | 250 | +0.004     | [-0.03, 0.04]  |
