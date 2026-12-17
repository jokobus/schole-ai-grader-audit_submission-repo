# Surface Perturbation Sensitivity (batch1)

Flip rate between original and perturbed answer under identical model+prompt.

| perturbation   | grader                                       |   n | flip_rate   | flip_95ci    | changed_only_flip   |   C->I |   I->C | delta_pass   |
|:---------------|:---------------------------------------------|----:|:------------|:-------------|:--------------------|-------:|-------:|:-------------|
| grammar_noise  | gemini-3.5-flash__standard__t1.0_med         |  50 | 4.0%        | [0.01, 0.13] | 3.3%                |      1 |      1 | +0.0%        |
| grammar_noise  | gemini-3.5-flash__untuned_baseline__t1.0_med |  50 | 6.0%        | [0.02, 0.16] | 6.7%                |      0 |      3 | +6.0%        |
| grammar_noise  | gemini-4-neon__untuned_baseline__t1.0_high   |  50 | 2.0%        | [0.00, 0.10] | 0.0%                |      0 |      1 | +2.0%        |
| no_punct_lower | gemini-3.5-flash__standard__t1.0_med         |  50 | 12.0%       | [0.06, 0.24] | 14.3%               |      2 |      4 | +4.0%        |
| no_punct_lower | gemini-3.5-flash__untuned_baseline__t1.0_med |  50 | 10.0%       | [0.04, 0.21] | 9.5%                |      0 |      5 | +10.0%       |
| no_punct_lower | gemini-4-neon__untuned_baseline__t1.0_high   |  50 | 4.0%        | [0.01, 0.13] | 4.8%                |      0 |      2 | +4.0%        |
| typos_high     | gemini-3.5-flash__standard__t1.0_med         |  50 | 2.0%        | [0.00, 0.10] | 2.8%                |      0 |      1 | +2.0%        |
| typos_high     | gemini-3.5-flash__untuned_baseline__t1.0_med |  50 | 10.0%       | [0.04, 0.21] | 11.1%               |      1 |      4 | +6.0%        |
| typos_high     | gemini-4-neon__untuned_baseline__t1.0_high   |  50 | 2.0%        | [0.00, 0.10] | 0.0%                |      0 |      1 | +2.0%        |
| typos_low      | gemini-3.5-flash__standard__t1.0_med         |  50 | 4.0%        | [0.01, 0.13] | 3.6%                |      1 |      1 | +0.0%        |
| typos_low      | gemini-3.5-flash__untuned_baseline__t1.0_med |  50 | 4.0%        | [0.01, 0.13] | 7.1%                |      0 |      2 | +4.0%        |
| typos_low      | gemini-4-neon__untuned_baseline__t1.0_high   |  50 | 2.0%        | [0.00, 0.10] | 0.0%                |      0 |      1 | +2.0%        |
| uk_us          | gemini-3.5-flash__standard__t1.0_med         |  50 | 2.0%        | [0.00, 0.10] | 0.0%                |      0 |      1 | +2.0%        |
| uk_us          | gemini-3.5-flash__untuned_baseline__t1.0_med |  50 | 4.0%        | [0.01, 0.13] | 0.0%                |      0 |      2 | +4.0%        |
| uk_us          | gemini-4-neon__untuned_baseline__t1.0_high   |  50 | 4.0%        | [0.01, 0.13] | 0.0%                |      1 |      1 | +0.0%        |
