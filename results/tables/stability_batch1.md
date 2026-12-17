# Repeat-Run Stability (batch1)

Verdict-flip rates with Wilson 95% CIs across repeated runs.

| config_group                                 |   runs |   temp | thinking   |   n | flip_rate   | flip_95ci    | fleiss_kappa   | mean_pairwise_kappa   |
|:---------------------------------------------|-------:|-------:|:-----------|----:|:------------|:-------------|:---------------|:----------------------|
| ext-consensus__n2_audit                      |      1 |      0 | nan        |  50 | n/a (1 run) | -            | -              | -                     |
| ext-gemini-2.5__n2_audit                     |      1 |      0 | nan        |  50 | n/a (1 run) | -            | -              | -                     |
| ext-gpt-5-nano__n2_audit                     |      1 |      0 | nan        |  50 | n/a (1 run) | -            | -              | -                     |
| ext-haiku-4.5__n2_audit                      |      1 |      0 | nan        |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-2.5-flash__calibrated_gt__t1.0        |      1 |      1 | nan        |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-2.5-flash__conceptual__t1.0           |      1 |      1 | nan        |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-2.5-flash__standard                   |      1 |      0 | nan        |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-2.5-flash__standard__t1.0             |      1 |      1 | nan        |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-2.5-flash__strict__t1.0               |      1 |      1 | nan        |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-2.5-flash__untuned_baseline__t1.0     |      1 |      1 | nan        |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-3.5-flash__calibrated_gt__t1.0_med    |      1 |      1 | MEDIUM     |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-3.5-flash__conceptual                 |      1 |      0 | nan        |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-3.5-flash__conceptual__t1.0_med       |      1 |      1 | MEDIUM     |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-3.5-flash__loose_maryam__t1.0_med     |      1 |      1 | MEDIUM     |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-3.5-flash__standard                   |      1 |      0 | nan        |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-3.5-flash__standard__t1.0_med         |      1 |      1 | MEDIUM     |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-3.5-flash__strict                     |      1 |      0 | nan        |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-3.5-flash__strict__t1.0_med           |      1 |      1 | MEDIUM     |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-3.5-flash__untuned_baseline__t0.0     |      1 |      0 | MEDIUM     |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-3.5-flash__untuned_baseline__t1.0     |      1 |      1 | MEDIUM     |  49 | n/a (1 run) | -            | -              | -                     |
| gemini-3.5-flash__untuned_baseline__t1.0_med |      3 |      1 | MEDIUM     |  50 | 6.0%        | [0.02, 0.16] | 0.920          | 0.920                 |
| gemini-4-neon__calibrated_gt__t1.0_high      |      1 |      1 | HIGH       |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-4-neon__calibrated_gt__t1.0_low       |      1 |      1 | LOW        |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-4-neon__calibrated_gt__t1.0_med       |      1 |      1 | MEDIUM     |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-4-neon__conceptual__t1.0_high         |      1 |      1 | HIGH       |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-4-neon__loose_maryam__t1.0_high       |      1 |      1 | HIGH       |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-4-neon__loose_maryam__t1.0_low        |      1 |      1 | LOW        |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-4-neon__loose_maryam__t1.0_med        |      1 |      1 | MEDIUM     |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-4-neon__standard__t1.0_high           |      1 |      1 | HIGH       |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-4-neon__strict__t1.0_high             |      1 |      1 | HIGH       |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-4-neon__untuned_baseline              |      1 |      1 | HIGH       |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-4-neon__untuned_baseline__t0.0_medium |      1 |      0 | MEDIUM     |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-4-neon__untuned_baseline__t0.0_xhigh  |      1 |      0 | XHIGH      |  46 | n/a (1 run) | -            | -              | -                     |
| gemini-4-neon__untuned_baseline__t1.0_high   |      3 |      1 | HIGH       |  50 | 2.0%        | [0.00, 0.10] | 0.972          | 0.972                 |
| gemini-4-neon__untuned_baseline__t1.0_low    |      1 |      1 | LOW        |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-4-neon__untuned_baseline__t1.0_medium |      1 |      1 | MEDIUM     |  50 | n/a (1 run) | -            | -              | -                     |
| gemini-4-neon__untuned_baseline__t1.0_xhigh  |      1 |      1 | XHIGH      |  43 | n/a (1 run) | -            | -              | -                     |
| production__prod                             |      1 |    nan | nan        |  50 | n/a (1 run) | -            | -              | -                     |
