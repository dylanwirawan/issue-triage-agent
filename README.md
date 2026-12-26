# Issue Triage Agent

Busy open-source projects get more issues than people can sort by hand. This project uses Claude to predict an issue's **type** (bug, feature request, or question) and **feature area** (such as terminal or editor), then measures how often it agrees with the maintainers.

**Version 1 is the classifier and its evaluation on closed issues. It doesn't run on live issues yet.** I tested it once on 1,500 real `microsoft/vscode` issues that were kept out of all prompt tuning.

## Results

| Claude Sonnet 5.6 | Accuracy | Simple baseline | Improvement |
|---|---|---|---|
| **Type** (1,500 issues) | **90.5%** (89.1–91.9) | 81.2% (79.1–83.3), rules that read the issue template | **+9.3 points** (7.1–11.3) |
| **Area** (1,077 issues) | **85.2%** (83.1–87.3) | 27.1% (24.5–29.7), always guess the most common area | **+58.1 points** (54.7–61.4) |

Parentheses show 95% intervals. Always guessing "bug" gets 71.7% on type. It costs about **$5.38 per 1,000 issues**.

[Full test report](eval/test-report.md) · Every prediction: [Sonnet](eval/predictions-claude-sonnet-5-6.csv), [Haiku](eval/predictions-claude-haiku-5-5.csv)

## How it works

```mermaid
flowchart LR
    A[GitHub issues] --> B[Dev / test split]
    B --> C[Claude picks<br/>type and area]
    C --> D[Compare with<br/>maintainer labels]
    D --> E[Test report]
```

Claude sees only the title and body, never the labels. A fixed schema keeps it from inventing labels. Every call logs its tokens, cost, and latency.

## Key decisions

- **Sonnet over Haiku.** Sonnet met a bar I set before comparing the two on dev. On the test set it beat Haiku by 6.5 points on area (4.4–8.6) but only 1.6 on type (0.6–2.6), at 22 times the cost. If you only need the type, Haiku is the better value.
- **Area groups locked before testing.** VS Code's many overlapping area labels are mapped to 11 groups. I fixed the mapping before the test run, so the answer key couldn't drift toward the model's guesses.
- **Template hints tested separately.** Some issues give away their type, for example with a "Type: Bug" line. A baseline that reads those hints shows what Claude adds. On the 871 issues with no hint, Claude scores 90.2% and the baseline 77.0%.

The reasoning and alternatives are in [DECISIONS.md](DECISIONS.md). The test plan in [SPEC.md](SPEC.md) was committed before the test run.

## Limitations

- **It misses most questions.** It found 12 of the 40 questions in the test set (30.0%) and 48 of 147 in a separate set (32.7%). Most of the test questions it missed were labeled as bugs.
- **It was only scored on issues with a maintainer type label.** In an [early check](SPEC.md#data-check-2026-12-23), only 120 of 500 closed issues (24%) had one. Accuracy on the rest is unknown.
- **Area scores skip issues with no area label.** That left out 423 of the 1,500 test issues.
- **Any matching area counts as correct.** Some issues have several areas. On issues with exactly one, accuracy is 84.5%.
- **Some issues were written or triaged by automated tools.** In a check added after the test run, leaving out the 80 issues with labels that suggest this gives 89.9% on type (1,420 issues) and 85.7% on area (1,041 issues).
- **The test runs were interrupted by API rate limits.** They resumed where they stopped, and no finished issue was sent again. The recorded latency includes retry waits, so it isn't a fair speed comparison between the models.
- **Test scores were lower than dev scores**, by 1.7 points on type and 3.8 on area. The prompt was tuned on dev.

## Setup

You need Python 3.11+ and an [Anthropic API key](https://platform.claude.com/). A GitHub token is optional and makes the issue pull faster.

```bash
git clone https://github.com/dylanwirawan/issue-triage-agent.git
cd issue-triage-agent
python -m venv .venv
source .venv/Scripts/activate      # Windows Git Bash; on macOS or Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env               # then add your keys
export PYTHONUTF8=1

python -m pytest -q                # no API calls

python -m scripts.pull_issues      # read-only pull from GitHub
python -m scripts.split_data

# Classify 20 issues, then score them. This calls the Claude API and costs money.
python -m scripts.run_classifier pilot --model claude-haiku-5-5
python -m scripts.report_run pilot-claude-haiku-5-5-bfc525bf
```

Issue text isn't included in this repo. Labels on GitHub change over time, so a new pull won't match my dataset exactly.

## Next (v2)

- Find likely duplicates
- Ask for missing details, such as version or steps to reproduce
- Send low-confidence issues to a person for review in Slack
- Run it as an automated workflow with n8n, FastAPI, and Postgres

It will never post to the real VS Code repo.

## License

[MIT](LICENSE)
