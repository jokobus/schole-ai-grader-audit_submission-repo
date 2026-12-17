# Surface Perturbation Sensitivity (batch2)

Flip rate between original and perturbed answer under identical model+prompt.

| perturbation   | grader                                       |   n | flip_rate   | flip_95ci    | changed_only_flip   |   C->I |   I->C | delta_pass   |
|:---------------|:---------------------------------------------|----:|:------------|:-------------|:--------------------|-------:|-------:|:-------------|
| grammar_noise  | gemini-3.5-flash__untuned_baseline__t1.0_med | 250 | 3.2%        | [0.02, 0.06] | 3.0%                |      5 |      3 | -0.8%        |
| grammar_noise  | gemini-4-neon__untuned_baseline__t1.0_low    | 250 | 2.0%        | [0.01, 0.05] | 3.0%                |      3 |      2 | -0.4%        |
| no_punct_lower | gemini-3.5-flash__untuned_baseline__t1.0_med | 250 | 3.2%        | [0.02, 0.06] | 3.2%                |      4 |      4 | +0.0%        |
| no_punct_lower | gemini-4-neon__untuned_baseline__t1.0_low    | 250 | 2.4%        | [0.01, 0.05] | 2.7%                |      3 |      3 | +0.0%        |
| typos_high     | gemini-3.5-flash__untuned_baseline__t1.0_med | 250 | 4.0%        | [0.02, 0.07] | 3.7%                |      5 |      5 | +0.0%        |
| typos_high     | gemini-4-neon__untuned_baseline__t1.0_low    | 250 | 1.6%        | [0.01, 0.04] | 1.6%                |      2 |      2 | +0.0%        |
| typos_low      | gemini-3.5-flash__untuned_baseline__t1.0_med | 250 | 2.8%        | [0.01, 0.06] | 4.0%                |      2 |      5 | +1.2%        |
| typos_low      | gemini-4-neon__untuned_baseline__t1.0_low    | 250 | 2.8%        | [0.01, 0.06] | 4.0%                |      3 |      4 | +0.4%        |
| uk_us          | gemini-3.5-flash__untuned_baseline__t1.0_med | 250 | 3.6%        | [0.02, 0.07] | 5.9%                |      4 |      5 | +0.4%        |
| uk_us          | gemini-4-neon__untuned_baseline__t1.0_low    | 250 | 2.8%        | [0.01, 0.06] | 0.0%                |      4 |      3 | -0.4%        |
