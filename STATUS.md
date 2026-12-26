# Status

Last updated: 2026-12-25. **The test run is finished and the results are final.** v1 is complete.

## Done

- **Data:** pulled 8,765 closed `microsoft/vscode` issues and sampled 2,000, split into 500 dev and 1,500 test. Another 187 questions are split into 40 for tuning and 147 for scoring only.
- **Classifier:** Claude Sonnet 5.6 with prompt v2 (`bfc525bf`) and locked area groups.
- **Test run:** one run each for Sonnet 5.6 (headline) and Haiku 5.5 (comparison), on commit `6a54f64`.
- **Write-up:** `README.md`, `eval/test-report.md`, and a CSV of predictions per model.

## Results

| | Sonnet 5.6 | Haiku 5.5 | Baseline |
|---|---|---|---|
| Type accuracy, test (1,500 issues) | **90.5%** | 88.9% | 81.2% (template rules) |
| Area accuracy, test (1,077 issues) | **85.2%** | 78.7% | 27.1% (always guess `agents`) |
| Type accuracy, dev (500 issues) | 92.2% | 91.4% | 82.0% |
| Area accuracy, dev (364 issues) | 89.0% | 83.8% | 27.2% |

Intervals and all other metrics are in `eval/test-report.md`.

**Don't change the prompt, area groups, or model for v1.** If a scoring bug turns up, fix it, rescore the saved predictions, and say so in the README.

## How the test run went

Both runs hit the API limit of 500,000 input tokens per minute and were resumed with the same command. No finished issue was sent again. These counts come from the terminal output, because the saved runs don't record interruptions.

| Model | Stopped after (of 1,647 issues) |
|---|---|
| Sonnet 5.6 | 708, 1,237, and 1,646 |
| Haiku 5.5 | 1,513 |

Saved latency includes waiting for automatic retries, so it can't be used to compare the models' speed.

## Where things are saved

Everything in `data/` is gitignored, so **it exists only on this computer and in backups**. Labels on GitHub change, so pulling again would not give the same dataset.

| What | Where |
|---|---|
| Raw pull | `data/raw/` |
| Splits | `data/dev.jsonl`, `data/test.jsonl`, `data/questions_tuning.jsonl`, `data/questions_extra.jsonl` |
| Final runs | `data/runs/final-claude-sonnet-5-6/`, `data/runs/final-claude-haiku-5-5/` |
| Dev runs, prompt v2 | `data/runs/dev-claude-sonnet-5-6-bfc525bf/`, `data/runs/dev-claude-haiku-5-5-bfc525bf/` |
| Haiku, prompt v1, dev and pilot | `data/runs/dev-claude-haiku-5-5-1bf23777/`, `data/runs/pilot-claude-haiku-5-5-1bf23777/` |
| Published results | `eval/` (committed) |

Dev scores for every prompt version are in the prompt log at the end of `DECISIONS.md`.

## Rebuild the report

This makes no API calls, takes about a minute and a half, and gives the same files every time. It needs the saved runs in `data/`.

```bash
export PYTHONUTF8=1
.venv/Scripts/python -m scripts.write_report
```

To list every wrong answer, run `.venv/Scripts/python -m scripts.report_run final-claude-sonnet-5-6 --errors`. Tests: `.venv/Scripts/python -m pytest -q`.

## Spend

| Run | Cost |
|---|---|
| Haiku pilot, prompt v1 | $0.003 |
| Haiku dev, prompt v1 | $0.113 |
| Haiku dev, prompt v2 | $0.135 |
| Sonnet dev, prompt v2 | $2.918 |
| Sonnet test | $8.869 |
| Haiku test | $0.404 |
| **Total** | **$12.44** |

## Next

v2 ideas are in `SPEC.md`. Nothing in v2 has been started.
