# Behavioural Validity on Next Key-Scored Activity (batch_all)

Logistic regression adjusted for learner prior accuracy, log prior count, next-activity modality, and grader version, with learner-cluster sandwich SEs and Benjamini-Hochberg FDR q-values.

| grader                                       |   n |   learners | next_after_fail   | next_after_pass   |   OR | OR_95ci      |   p_raw |   q_BH |   AUC |
|:---------------------------------------------|----:|-----------:|:------------------|:------------------|-----:|:-------------|--------:|-------:|------:|
| production__prod                             | 981 |        302 | 60.6%             | 62.4%             | 1.11 | [0.85, 1.46] |  0.4522 | 0.4821 | 0.509 |
| gemini-2.5-flash__untuned_baseline__t1.0     | 981 |        302 | 59.8%             | 63.5%             | 1.17 | [0.87, 1.58] |  0.3063 | 0.4821 | 0.519 |
| gemini-3.5-flash__calibrated_gt__t1.0_med    | 981 |        302 | 59.6%             | 63.8%             | 1.21 | [0.89, 1.65] |  0.2265 | 0.4821 | 0.522 |
| gemini-3.5-flash__untuned_baseline__t1.0_med | 981 |        302 | 59.0%             | 64.0%             | 1.26 | [0.93, 1.70] |  0.135  | 0.4821 | 0.526 |
| gemini-4-neon__untuned_baseline__t1.0_low    | 981 |        302 | 60.2%             | 63.0%             | 1.11 | [0.83, 1.49] |  0.4821 | 0.4821 | 0.515 |
