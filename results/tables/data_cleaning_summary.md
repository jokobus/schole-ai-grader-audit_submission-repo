# Dataset Cleaning and Production Match Summary

Source: levelB_2026-10-15 (non-research unique first plays). Matched 50/50 batch1 and 250/250 batch2.

| batch     |   raw_n |   non_attempts |   clean_n | prod_pass_raw   | prod_pass_clean   | reasons                                    |
|:----------|--------:|---------------:|----------:|:----------------|:------------------|:-------------------------------------------|
| batch1    |      50 |              1 |        49 | 44.0%           | 44.9%             | explicit_idk:1                             |
| batch2    |     250 |              4 |       246 | 44.4%           | 45.1%             | explicit_idk:2; too_short:2                |
| batch_all |    2089 |             28 |      2061 | 49.8%           | 50.5%             | explicit_idk:16; punct_only:4; too_short:8 |
