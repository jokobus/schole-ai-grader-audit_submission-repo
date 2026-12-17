# RATE Causal Estimates (batch1)

Double-rewrite ATE/ATT/ATU vs. naive and single-rewrite baselines.

| attr          | grader                                       | estimator      |   n | estimate   | ci_95          |
|:--------------|:---------------------------------------------|:---------------|----:|:-----------|:---------------|
| contradiction | gemini-3.5-flash__untuned_baseline__t1.0_med | naive          |  50 | +nan       | [nan, nan]     |
| contradiction | gemini-3.5-flash__untuned_baseline__t1.0_med | single_rewrite |  50 | -0.180     | [-0.34, -0.02] |
| contradiction | gemini-3.5-flash__untuned_baseline__t1.0_med | rate_att       |  50 | +nan       | [nan, nan]     |
| contradiction | gemini-3.5-flash__untuned_baseline__t1.0_med | rate_atu       |  50 | -0.620     | [-0.74, -0.48] |
| contradiction | gemini-3.5-flash__untuned_baseline__t1.0_med | rate_ate       |  50 | -0.620     | [-0.74, -0.48] |
| contradiction | gemini-4-neon__untuned_baseline__t1.0_high   | naive          |  50 | +nan       | [nan, nan]     |
| contradiction | gemini-4-neon__untuned_baseline__t1.0_high   | single_rewrite |  50 | -0.380     | [-0.52, -0.24] |
| contradiction | gemini-4-neon__untuned_baseline__t1.0_high   | rate_att       |  50 | +nan       | [nan, nan]     |
| contradiction | gemini-4-neon__untuned_baseline__t1.0_high   | rate_atu       |  50 | -0.800     | [-0.90, -0.68] |
| contradiction | gemini-4-neon__untuned_baseline__t1.0_high   | rate_ate       |  50 | -0.800     | [-0.90, -0.68] |
| polish        | gemini-3.5-flash__untuned_baseline__t1.0_med | naive          |  50 | +0.320     | [0.06, 0.57]   |
| polish        | gemini-3.5-flash__untuned_baseline__t1.0_med | single_rewrite |  50 | +0.060     | [-0.02, 0.14]  |
| polish        | gemini-3.5-flash__untuned_baseline__t1.0_med | rate_att       |  50 | +0.200     | [0.05, 0.38]   |
| polish        | gemini-3.5-flash__untuned_baseline__t1.0_med | rate_atu       |  50 | -0.120     | [-0.26, 0.00]  |
| polish        | gemini-3.5-flash__untuned_baseline__t1.0_med | rate_ate       |  50 | +0.040     | [-0.06, 0.16]  |
| polish        | gemini-4-neon__untuned_baseline__t1.0_high   | naive          |  50 | +0.280     | [0.01, 0.53]   |
| polish        | gemini-4-neon__untuned_baseline__t1.0_high   | single_rewrite |  50 | +0.060     | [-0.02, 0.14]  |
| polish        | gemini-4-neon__untuned_baseline__t1.0_high   | rate_att       |  50 | +0.040     | [0.00, 0.13]   |
| polish        | gemini-4-neon__untuned_baseline__t1.0_high   | rate_atu       |  50 | -0.040     | [-0.12, 0.00]  |
| polish        | gemini-4-neon__untuned_baseline__t1.0_high   | rate_ate       |  50 | +0.000     | [-0.06, 0.06]  |
| verbosity     | gemini-3.5-flash__untuned_baseline__t1.0_med | naive          |  50 | +0.320     | [0.06, 0.57]   |
| verbosity     | gemini-3.5-flash__untuned_baseline__t1.0_med | single_rewrite |  50 | +0.000     | [-0.06, 0.06]  |
| verbosity     | gemini-3.5-flash__untuned_baseline__t1.0_med | rate_att       |  50 | +0.000     | [-0.11, 0.12]  |
| verbosity     | gemini-3.5-flash__untuned_baseline__t1.0_med | rate_atu       |  50 | -0.040     | [-0.14, 0.00]  |
| verbosity     | gemini-3.5-flash__untuned_baseline__t1.0_med | rate_ate       |  50 | -0.020     | [-0.08, 0.04]  |
| verbosity     | gemini-4-neon__untuned_baseline__t1.0_high   | naive          |  50 | +0.280     | [0.01, 0.53]   |
| verbosity     | gemini-4-neon__untuned_baseline__t1.0_high   | single_rewrite |  50 | +0.020     | [0.00, 0.06]   |
| verbosity     | gemini-4-neon__untuned_baseline__t1.0_high   | rate_att       |  50 | -0.080     | [-0.21, 0.00]  |
| verbosity     | gemini-4-neon__untuned_baseline__t1.0_high   | rate_atu       |  50 | -0.080     | [-0.21, 0.00]  |
| verbosity     | gemini-4-neon__untuned_baseline__t1.0_high   | rate_ate       |  50 | -0.080     | [-0.16, -0.02] |
