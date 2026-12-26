# Status

Last updated: 2026-12-25. v1 is ready for the test run. **The test set has not been run.**

## Done

- **Data:** pulled 8,765 closed `microsoft/vscode` issues and sampled 2,000, split into 500 dev and 1,500 test. Another 187 questions are split into 40 for tuning and 147 for scoring only.
- **Classifier:** predicts one type and one area from the title and body. Prompt v2 (`bfc525bf`) is final, and the area groups are locked.
- **Model:** Claude Sonnet 5.6 is the headline. Claude Haiku 5.5 is a secondary comparison.
- **Test plan:** written in `SPEC.md` before any test run.

Dev results with prompt v2. These are not the final numbers, because the prompt was tuned on dev:

| | Sonnet 5.6 | Haiku 5.5 | Baseline |
|---|---|---|---|
| Type accuracy (500 issues) | 92.2% | 91.4% | 82.0% (template rules) |
| Area accuracy (364 issues) | 89.0% | 83.8% | 27.2% (always guess `agents`) |

## Where things are saved

Everything in `data/` is gitignored, so **it exists only on this computer**. Back it up before the test run: labels on GitHub change, so pulling again would not give the same dataset.

| What | Where |
|---|---|
| Raw pull | `data/raw/` |
| Splits | `data/dev.jsonl`, `data/test.jsonl`, `data/questions_tuning.jsonl`, `data/questions_extra.jsonl` |
| Haiku, prompt v1, dev | `data/runs/dev-claude-haiku-5-5-1bf23777/` |
| Haiku, prompt v2, dev | `data/runs/dev-claude-haiku-5-5-bfc525bf/` |
| Sonnet, prompt v2, dev | `data/runs/dev-claude-sonnet-5-6-bfc525bf/` |
| Haiku, prompt v1, 20-issue pilot | `data/runs/pilot-claude-haiku-5-5-1bf23777/` |
| Final runs (not run yet) | `data/runs/final-claude-sonnet-5-6/`, `data/runs/final-claude-haiku-5-5/` |

Dev scores for every prompt version are in the prompt log at the end of `DECISIONS.md`.

## Final runs

Run these from the repo root in Git Bash. They spend real money, and **each model gets one run**.

```bash
export PYTHONUTF8=1

# Headline: Sonnet 5.6, about $8.90
.venv/Scripts/python -m scripts.run_classifier --final --model claude-sonnet-5-6 --max-cost 11

# Secondary: Haiku 5.5, about $0.41
.venv/Scripts/python -m scripts.run_classifier --final --model claude-haiku-5-5 --max-cost 1
```

If a run stops early, run the same command again. It continues where it left off and doesn't pay for finished issues again. **Don't commit anything until an interrupted run is finished:** it can only resume on the commit it started from.

## Reports

These make no API calls and can be repeated.

```bash
export PYTHONUTF8=1

.venv/Scripts/python -m scripts.report_run final-claude-sonnet-5-6
.venv/Scripts/python -m scripts.report_run final-claude-haiku-5-5
.venv/Scripts/python -m scripts.compare_runs final-claude-haiku-5-5 final-claude-sonnet-5-6
```

Add `--errors` to `report_run` to list every wrong answer. Tests: `.venv/Scripts/python -m pytest -q`.

## Spend so far

| Run | Cost |
|---|---|
| Haiku pilot, prompt v1 | $0.003 |
| Haiku dev, prompt v1 | $0.113 |
| Haiku dev, prompt v2 | $0.135 |
| Sonnet dev, prompt v2 | $2.918 |
| **Total** | **$3.17** |

The two final runs should add about $9.30.

## Left for v1

1. Back up `data/`.
2. Run both final runs and the reports above.
3. Save the results as a markdown report in `eval/`, as `SPEC.md` calls for. The report scripts only print to the terminal today.
4. Write the README: real test numbers with intervals, setup steps, and the known limits listed in `SPEC.md`. It must say that the eval only covers issues maintainers gave a type label, about 24% of the 500-issue sample.
5. Don't change the prompt, area groups, or model after the test run, whatever it shows.
