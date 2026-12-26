# Test report

Generated from the saved runs by `python -m scripts.write_report`. Don't edit by hand.

- **Test set:** 1,500 closed `microsoft/vscode` issues, created 2025-10-01 to 2026-09-30, plus 147 extra questions
- **Runs:** one per model, both on commit `6a54f64` with prompt `bfc525bf` at low effort

## Headline results

| Metric | Issues | Sonnet 5.6 | Baseline | Gap |
| --- | --- | --- | --- | --- |
| Type accuracy | 1,500 | 90.5% (89.1% to 91.9%) | Template rules: 81.2% (79.1% to 83.3%) | +9.3 points (7.1 to 11.3) |
| Area accuracy | 1,077 | 85.2% (83.1% to 87.3%) | Always guess `agents`: 27.1% (24.5% to 29.7%) | +58.1 points (54.7 to 61.4) |

## Sonnet 5.6 vs. Haiku 5.5

| Metric | Sonnet 5.6 | Haiku 5.5 | Gap (paired) |
| --- | --- | --- | --- |
| Type accuracy | 90.5% | 88.9% | +1.6 points (0.6 to 2.6) |
| Type macro-F1 | 0.742 | 0.672 | +0.070 (0.028 to 0.112) |
| Area accuracy | 85.2% | 78.7% | +6.5 points (4.4 to 8.6) |
| Area macro-F1 | 0.853 | 0.791 | +0.062 (0.034 to 0.090) |
| Cost per 1,000 issues | $5.38 | $0.25 | 22 times as much |

## Dev vs. test

The prompt was tuned on dev, so the test scores are the ones to quote.

| Model | Metric | Dev | Test | Change |
| --- | --- | --- | --- | --- |
| claude-sonnet-5-6 | Type accuracy | 92.2% of 500 | 90.5% of 1,500 | -1.7 points |
| claude-sonnet-5-6 | Area accuracy | 89.0% of 364 | 85.2% of 1,077 | -3.8 points |
| claude-haiku-5-5 | Type accuracy | 91.4% of 500 | 88.9% of 1,500 | -2.5 points |
| claude-haiku-5-5 | Area accuracy | 83.8% of 364 | 78.7% of 1,077 | -5.1 points |

## Check added after the test run: without automated issues

This check wasn't in the test plan, and the headline results don't change. It leaves out the 80 test issues labeled `ai-analyzed`, `ai-generated`, `ai-triaged`, `error-telemetry`, which suggest that a tool wrote or triaged the issue.

| Metric | Issues | Sonnet 5.6 | Baseline | Gap |
| --- | --- | --- | --- | --- |
| Type accuracy | 1,420 | 89.9% (88.5% to 91.5%) | Template rules: 80.2% (78.1% to 82.3%) | +9.7 points (7.5 to 12.0) |
| Area accuracy | 1,041 | 85.7% (83.5% to 87.8%) | Always guess `agents`: 26.2% (23.5% to 29.0%) | +59.5 points (56.1 to 62.7) |

## How to read this

- **Only issues that maintainers gave exactly one type label are included.** Accuracy on other
  issues is unknown.
- **Area scores skip issues with no area label.** An issue can have several area groups, and a
  prediction counts as correct if it matches any of them.
- **Extra questions** only measure question recall. They are never mixed into the other scores.
- **Intervals** are 95%: bootstrap over issues, or Wilson for simple shares.
- **Don't use the latency figures to compare the models' speed.** They include waiting for
  automatic retries, and both runs were interrupted by the API's rate limit and resumed.

## Full output

### Sonnet 5.6 on the test set

`python -m scripts.report_run final-claude-sonnet-5-6`

```text
=== Type, all (1500 issues)

                         accuracy  95% interval      macro-F1  95% interval
  Claude                    90.5%  89.1% to 91.9%       0.742  0.677 to 0.794
  Template rules            81.2%  79.1% to 83.3%       0.486  0.468 to 0.505
  Always guess bug          71.7%  69.3% to 74.1%       0.278  0.273 to 0.284
  Claude minus template rules: +9.3% accuracy (7.1% to 11.3%)
  Claude minus always guess bug: +18.7% accuracy (16.3% to 21.3%)

  Claude                count  precision  recall  out of     F1
  bug                    1076      94.2%   93.1%    1076  0.936
  feature-request         384      81.5%   89.3%     384  0.852
  question                 40      80.0%   30.0%      40  0.436

  Template rules        count  precision  recall  out of     F1
  bug                    1076      80.9%   97.5%    1076  0.884
  feature-request         384      82.8%   44.0%     384  0.575
  question                 40       0.0%    0.0%      40  0.000

  Always guess bug      count  precision  recall  out of     F1
  bug                    1076      71.7%  100.0%    1076  0.835
  feature-request         384       0.0%    0.0%     384  0.000
  question                 40       0.0%    0.0%      40  0.000

  Rows: maintainer label. Columns: prediction.
                             bug feature-r  question
  bug                       1002        71         3
  feature-request             41       343         .
  question                    21         7        12

=== Type, with a hint (629 issues)

                         accuracy  95% interval      macro-F1  95% interval
  Claude                    90.8%  88.4% to 93.0%       0.755  0.681 to 0.816
  Template rules            87.0%  84.3% to 89.5%       0.587  0.569 to 0.604
  Always guess bug          64.4%  60.4% to 68.2%       0.261  0.251 to 0.270
  Claude minus template rules: +3.8% accuracy (1.7% to 6.0%)
  Claude minus always guess bug: +26.4% accuracy (22.6% to 30.4%)

  Claude                count  precision  recall  out of     F1
  bug                     405      92.1%   95.1%     405  0.936
  feature-request         193      88.5%   91.7%     193  0.901
  question                 31      81.8%   29.0%      31  0.429

  Template rules        count  precision  recall  out of     F1
  bug                     405      88.9%   93.3%     405  0.911
  feature-request         193      82.8%   87.6%     193  0.851
  question                 31       0.0%    0.0%      31  0.000

  Always guess bug      count  precision  recall  out of     F1
  bug                     405      64.4%  100.0%     405  0.783
  feature-request         193       0.0%    0.0%     193  0.000
  question                 31       0.0%    0.0%      31  0.000

  Rows: maintainer label. Columns: prediction.
                             bug feature-r  question
  bug                        385        18         2
  feature-request             16       177         .
  question                    17         5         9

=== Type, without a hint (871 issues)

                         accuracy  95% interval      macro-F1  95% interval
  Claude                    90.2%  88.4% to 92.2%       0.735  0.582 to 0.833
  Template rules            77.0%  74.2% to 79.8%       0.290  0.284 to 0.296
  Always guess bug          77.0%  74.2% to 79.8%       0.290  0.284 to 0.296
  Claude minus template rules: +13.2% accuracy (9.9% to 16.4%)
  Claude minus always guess bug: +13.2% accuracy (9.9% to 16.4%)

  Claude                count  precision  recall  out of     F1
  bug                     671      95.5%   92.0%     671  0.937
  feature-request         191      75.1%   86.9%     191  0.806
  question                  9      75.0%   33.3%       9  0.462

  Template rules        count  precision  recall  out of     F1
  bug                     671      77.0%  100.0%     671  0.870
  feature-request         191       0.0%    0.0%     191  0.000
  question                  9       0.0%    0.0%       9  0.000

  Always guess bug      count  precision  recall  out of     F1
  bug                     671      77.0%  100.0%     671  0.870
  feature-request         191       0.0%    0.0%     191  0.000
  question                  9       0.0%    0.0%       9  0.000

  Rows: maintainer label. Columns: prediction.
                             bug feature-r  question
  bug                        617        53         1
  feature-request             25       166         .
  question                     4         2         3

=== Question recall, by file
  test.jsonl               30.0%  12 of 40 (18.1% to 45.4%)
  questions_extra.jsonl    32.7%  48 of 147 (25.6% to 40.6%)

=== Area (1077 issues, 423 skipped: no area label)

                         accuracy  95% interval      macro-F1  95% interval
  Claude                    85.2%  83.1% to 87.3%       0.853  0.825 to 0.876
  Always guess agents       27.1%  24.5% to 29.7%       0.039  0.036 to 0.042
  Claude minus always guess agents: +58.1% accuracy (54.7% to 61.4%)

  Claude                count  precision  recall  out of     F1
  agents                  292      90.0%   86.8%     281  0.884
  chat                    256      80.9%   84.6%     240  0.827
  other                   164      84.4%   69.2%     133  0.760
  terminal                121      87.6%   95.8%     118  0.915
  workbench                97      79.3%   81.2%      85  0.802
  editor                   51      72.9%   86.0%      50  0.789
  models                   50      82.0%   87.2%      47  0.845
  browser-integration      43      95.5%   97.7%      43  0.966
  accessibility            35      96.4%   93.1%      29  0.947
  source-control           33      90.3%   87.5%      32  0.889
  install-update           25      88.9%   66.7%      24  0.762

  Always guess agents   count  precision  recall  out of     F1
  agents                  292      27.1%  100.0%     292  0.427
  chat                    256       0.0%    0.0%     240  0.000
  other                   164       0.0%    0.0%     154  0.000
  terminal                121       0.0%    0.0%     117  0.000
  workbench                97       0.0%    0.0%      91  0.000
  editor                   51       0.0%    0.0%      51  0.000
  models                   50       0.0%    0.0%      48  0.000
  browser-integration      43       0.0%    0.0%      43  0.000
  accessibility            35       0.0%    0.0%      30  0.000
  source-control           33       0.0%    0.0%      33  0.000
  install-update           25       0.0%    0.0%      25  0.000

  Issues with exactly one group: 84.5%, 837 of 991 (82.1% to 86.6%)

  Rows: maintainer label. Columns: prediction.
                          agents      chat  terminal    models    editor workbench browser-i source-co accessibi install-u     other
  agents                     215        20         5         1         3         5         .         .         .         .         3
  chat                        16       189         4         5         2         .         .         1         1         .         3
  terminal                     1         4       102         .         .         .         .         .         .         .         .
  models                       2         3         1        39         .         .         .         .         .         .         .
  editor                       .         .         .         1        39         2         .         .         .         .         4
  workbench                    2         5         2         .         3        64         .         2         .         .         2
  browser-integration          1         .         .         .         .         .        40         .         .         .         .
  source-control               1         .         .         1         1         .         .        27         .         .         1
  accessibility                .         2         .         .         .         .         .         .        23         .         .
  install-update               .         1         1         .         .         2         .         .         .        14         4
  other                        4        13         2         .         7         8         .         .         .         2        85

=== Cost (1647 issues, model claude-sonnet-5-6)
Input tokens   3,882,208  average 2,357
Output tokens    110,450  average 67
Cost           $8.86892  average $0.005385
Latency        median 1.0s, p95 3.3s
No usable answer: 0. Retried: {}
```

### Haiku 5.5 on the test set

`python -m scripts.report_run final-claude-haiku-5-5`

```text
=== Type, all (1500 issues)

                         accuracy  95% interval      macro-F1  95% interval
  Claude                    88.9%  87.3% to 90.4%       0.672  0.617 to 0.724
  Template rules            81.2%  79.1% to 83.3%       0.486  0.468 to 0.505
  Always guess bug          71.7%  69.3% to 74.1%       0.278  0.273 to 0.284
  Claude minus template rules: +7.7% accuracy (5.5% to 9.7%)
  Claude minus always guess bug: +17.1% accuracy (14.7% to 19.6%)

  Claude                count  precision  recall  out of     F1
  bug                    1076      93.1%   92.2%    1076  0.926
  feature-request         384      79.5%   87.0%     384  0.831
  question                 40      50.0%   17.5%      40  0.259

  Template rules        count  precision  recall  out of     F1
  bug                    1076      80.9%   97.5%    1076  0.884
  feature-request         384      82.8%   44.0%     384  0.575
  question                 40       0.0%    0.0%      40  0.000

  Always guess bug      count  precision  recall  out of     F1
  bug                    1076      71.7%  100.0%    1076  0.835
  feature-request         384       0.0%    0.0%     384  0.000
  question                 40       0.0%    0.0%      40  0.000

  Rows: maintainer label. Columns: prediction.
                             bug feature-r  question
  bug                        992        78         6
  feature-request             49       334         1
  question                    25         8         7

=== Type, with a hint (629 issues)

                         accuracy  95% interval      macro-F1  95% interval
  Claude                    89.2%  86.6% to 91.6%       0.676  0.610 to 0.740
  Template rules            87.0%  84.3% to 89.5%       0.587  0.569 to 0.604
  Always guess bug          64.4%  60.4% to 68.2%       0.261  0.251 to 0.270
  Claude minus template rules: +2.2% accuracy (0.6% to 4.0%)
  Claude minus always guess bug: +24.8% accuracy (21.1% to 28.6%)

  Claude                count  precision  recall  out of     F1
  bug                     405      89.6%   95.8%     405  0.926
  feature-request         193      88.5%   87.6%     193  0.880
  question                 31      80.0%   12.9%      31  0.222

  Template rules        count  precision  recall  out of     F1
  bug                     405      88.9%   93.3%     405  0.911
  feature-request         193      82.8%   87.6%     193  0.851
  question                 31       0.0%    0.0%      31  0.000

  Always guess bug      count  precision  recall  out of     F1
  bug                     405      64.4%  100.0%     405  0.783
  feature-request         193       0.0%    0.0%     193  0.000
  question                 31       0.0%    0.0%      31  0.000

  Rows: maintainer label. Columns: prediction.
                             bug feature-r  question
  bug                        388        16         1
  feature-request             24       169         .
  question                    21         6         4

=== Type, without a hint (871 issues)

                         accuracy  95% interval      macro-F1  95% interval
  Claude                    88.6%  86.5% to 90.7%       0.682  0.572 to 0.771
  Template rules            77.0%  74.2% to 79.8%       0.290  0.284 to 0.296
  Always guess bug          77.0%  74.2% to 79.8%       0.290  0.284 to 0.296
  Claude minus template rules: +11.6% accuracy (8.2% to 14.8%)
  Claude minus always guess bug: +11.6% accuracy (8.2% to 14.8%)

  Claude                count  precision  recall  out of     F1
  bug                     671      95.4%   90.0%     671  0.926
  feature-request         191      72.1%   86.4%     191  0.786
  question                  9      33.3%   33.3%       9  0.333

  Template rules        count  precision  recall  out of     F1
  bug                     671      77.0%  100.0%     671  0.870
  feature-request         191       0.0%    0.0%     191  0.000
  question                  9       0.0%    0.0%       9  0.000

  Always guess bug      count  precision  recall  out of     F1
  bug                     671      77.0%  100.0%     671  0.870
  feature-request         191       0.0%    0.0%     191  0.000
  question                  9       0.0%    0.0%       9  0.000

  Rows: maintainer label. Columns: prediction.
                             bug feature-r  question
  bug                        604        62         5
  feature-request             25       165         1
  question                     4         2         3

=== Question recall, by file
  test.jsonl               17.5%  7 of 40 (8.7% to 32.0%)
  questions_extra.jsonl    17.7%  26 of 147 (12.4% to 24.7%)

=== Area (1077 issues, 423 skipped: no area label)

                         accuracy  95% interval      macro-F1  95% interval
  Claude                    78.7%  76.2% to 81.2%       0.791  0.760 to 0.817
  Always guess agents       27.1%  24.5% to 29.7%       0.039  0.036 to 0.042
  Claude minus always guess agents: +51.6% accuracy (47.9% to 55.1%)

  Claude                count  precision  recall  out of     F1
  agents                  292      85.6%   79.5%     283  0.824
  chat                    256      75.1%   77.6%     241  0.763
  other                   164      86.5%   47.1%     136  0.610
  terminal                121      88.4%   91.5%     117  0.899
  workbench                97      62.3%   77.6%      85  0.691
  editor                   51      61.2%   82.0%      50  0.701
  models                   50      67.7%   89.4%      47  0.771
  browser-integration      43      95.5%   97.7%      43  0.966
  accessibility            35      89.7%   86.7%      30  0.881
  source-control           33      82.9%   87.9%      33  0.853
  install-update           25      70.4%   79.2%      24  0.745

  Always guess agents   count  precision  recall  out of     F1
  agents                  292      27.1%  100.0%     292  0.427
  chat                    256       0.0%    0.0%     240  0.000
  other                   164       0.0%    0.0%     154  0.000
  terminal                121       0.0%    0.0%     117  0.000
  workbench                97       0.0%    0.0%      91  0.000
  editor                   51       0.0%    0.0%      51  0.000
  models                   50       0.0%    0.0%      48  0.000
  browser-integration      43       0.0%    0.0%      43  0.000
  accessibility            35       0.0%    0.0%      30  0.000
  source-control           33       0.0%    0.0%      33  0.000
  install-update           25       0.0%    0.0%      25  0.000

  Issues with exactly one group: 78.1%, 774 of 991 (75.4% to 80.6%)

  Rows: maintainer label. Columns: prediction.
                          agents      chat  terminal    models    editor workbench browser-i source-co accessibi install-u     other
  agents                     195        31         4         4         3         9         .         4         1         .         1
  chat                        22       172         3        10         3         4         .         1         1         .         5
  terminal                     4         5        98         .         .         .         .         .         .         .         .
  models                       2         3         .        40         .         .         .         .         .         .         .
  editor                       .         .         .         3        38         3         .         .         .         .         2
  workbench                    2         7         2         .         2        64         .         1         .         1         1
  browser-integration          .         .         .         .         1         .        40         .         .         .         .
  source-control               1         .         .         .         1         .         .        28         .         .         1
  accessibility                .         2         .         .         .         1         .         .        22         .         .
  install-update               1         .         2         .         .         2         .         .         .        17         .
  other                        4        14         2         2        15        19         .         .         1         4        60

=== Cost (1647 issues, model claude-haiku-5-5)
Input tokens   3,845,974  average 2,335
Output tokens     39,512  average 24
Cost           $0.40435  average $0.000246
Latency        median 1.6s, p95 4.2s
No usable answer: 0. Retried: {}
```

### Haiku 5.5 (old) vs. Sonnet 5.6 (new) on the test set

`python -m scripts.compare_runs final-claude-haiku-5-5 final-claude-sonnet-5-6`

```text
                 issues     old     new     gap   95% interval
type accuracy      1500   0.889   0.905  +0.016   +0.006 to +0.026
type macro-f1      1500   0.672   0.742  +0.070   +0.028 to +0.112
  type: 42 fixed, 18 newly wrong
area accuracy      1077   0.787   0.852  +0.065   +0.044 to +0.086
area macro-f1      1077   0.791   0.853  +0.062   +0.034 to +0.090
  area: 104 fixed, 34 newly wrong

old (claude-haiku-5-5): $0.246 per 1,000 issues, median 1.63s, p95 4.19s, 2,335 tokens in, 24 out, 0 without a usable answer
new (claude-sonnet-5-6): $5.385 per 1,000 issues, median 1.01s, p95 3.33s, 2,357 tokens in, 67 out, 0 without a usable answer
```

### Haiku 5.5 (old) vs. Sonnet 5.6 (new) on dev

`python -m scripts.compare_runs dev-claude-haiku-5-5-bfc525bf dev-claude-sonnet-5-6-bfc525bf`

```text
                 issues     old     new     gap   95% interval
type accuracy       500   0.914   0.922  +0.008   -0.010 to +0.026
type macro-f1       500   0.679   0.758  +0.079   +0.003 to +0.167
  type: 12 fixed, 8 newly wrong
area accuracy       364   0.838   0.890  +0.052   +0.022 to +0.082
area macro-f1       364   0.818   0.879  +0.061   +0.021 to +0.109
  area: 27 fixed, 8 newly wrong

old (claude-haiku-5-5): $0.249 per 1,000 issues, median 0.60s, p95 4.17s, 2,369 tokens in, 25 out, 0 without a usable answer
new (claude-sonnet-5-6): $5.403 per 1,000 issues, median 0.97s, p95 4.25s, 2,391 tokens in, 62 out, 0 without a usable answer
```
