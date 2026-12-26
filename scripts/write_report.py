"""Write the published test report and per-issue results from the saved runs. No API calls.

    python -m scripts.write_report

Outputs:
    eval/test-report.md            summary tables, then the full output of the report scripts
    eval/predictions-<model>.csv   issue numbers, maintainer labels, and predictions (no issue text)

The scores come from the same functions and commands that print the terminal reports.
"""

import csv
import io
import os
import subprocess
import sys
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

from scripts.compare_runs import load_run, paired_gap
from scripts.pull_issues import ROOT, Issue, write_atomic
from scripts.report_run import COMMON_AREA, MAIN_SOURCES
from scripts.run_classifier import DATA_DIR, FINAL_PROMPT, load_items, run_name
from service.labels import area_groups, template_rules_type
from service.scoring import bootstrap_interval, label_scores

EVAL_DIR = ROOT / "eval"
HEADLINE = "claude-sonnet-5-6"
SECONDARY = "claude-haiku-5-5"
MODELS = (HEADLINE, SECONDARY)

# Labels that suggest a tool wrote or triaged the issue. Used only for a check added after the test
# run. The headline scores include these issues.
AUTOMATION_LABELS = {"error-telemetry", "ai-generated", "ai-analyzed", "ai-triaged"}

CSV_COLUMNS = [
    "issue",
    "set",
    "maintainer_type",
    "maintainer_areas",
    "github_labels",
    "predicted_type",
    "predicted_area",
]

NOTES = """\
## How to read this

- **Only issues that maintainers gave exactly one type label are included.** Accuracy on other
  issues is unknown.
- **Area scores skip issues with no area label.** An issue can have several area groups, and a
  prediction counts as correct if it matches any of them.
- **Extra questions** only measure question recall. They are never mixed into the other scores.
- **Intervals** are 95%: bootstrap over issues, or Wilson for simple shares.
- **Don't use the latency figures to compare the models' speed.** They include waiting for
  automatic retries, and both runs were interrupted by the API's rate limit and resumed.
"""


def run_command(module: str, *args: str) -> str:
    """The printed output of one of the report scripts."""
    env = {**os.environ, "PYTHONUTF8": "1"}
    return subprocess.run(
        [sys.executable, "-m", module, *args],
        cwd=ROOT,
        env=env,
        capture_output=True,
        encoding="utf-8",
        check=True,
    ).stdout.strip("\n")


def table(header: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join("| " + " | ".join(line) + " |" for line in lines) + "\n"


def share(value: float, interval: tuple[float, float]) -> str:
    return f"{value:.1%} ({interval[0]:.1%} to {interval[1]:.1%})"


def points(gap: float, low: float, high: float) -> str:
    return f"{100 * gap:+.1f} points ({100 * low:.1f} to {100 * high:.1f})"


def tasks(issues: list[Issue]) -> dict[str, tuple[list[Issue], list[set[str]], list[str]]]:
    """For type and area: the scored issues, their right answers, and the baseline's guesses."""
    with_area = [i for i in issues if area_groups(i.labels)]
    return {
        "type": (
            issues,
            [{i.type} for i in issues],
            [template_rules_type(i.title, i.body) for i in issues],
        ),
        "area": (
            with_area,
            [area_groups(i.labels) for i in with_area],
            [COMMON_AREA] * len(with_area),
        ),
    }


def accuracy_interval(truths: list[set[str]], guesses: list[str | None]) -> tuple[float, float]:
    return bootstrap_interval(
        len(truths),
        lambda rows: label_scores([truths[i] for i in rows], [guesses[i] for i in rows])[
            "accuracy"
        ],
    )


def headline_table(issues: list[Issue], records: dict[int, dict]) -> str:
    rows = []
    names = {"type": "Template rules", "area": f"Always guess `{COMMON_AREA}`"}
    for task, (scored, truths, baseline) in tasks(issues).items():
        guesses = [records[i.number][task] for i in scored]
        base, score, *gap = paired_gap(truths, baseline, guesses, "accuracy")
        rows.append(
            [
                f"{task.capitalize()} accuracy",
                f"{len(scored):,}",
                share(score, accuracy_interval(truths, guesses)),
                f"{names[task]}: {share(base, accuracy_interval(truths, baseline))}",
                points(*gap),
            ]
        )
    return table(["Metric", "Issues", "Sonnet 5.6", "Baseline", "Gap"], rows)


def without_automation(issues: list[Issue]) -> list[Issue]:
    return [issue for issue in issues if not AUTOMATION_LABELS & set(issue.labels)]


def cost_per_thousand(records: dict[int, dict]) -> float:
    return 1000 * sum(r["cost"] for r in records.values()) / len(records)


def model_table(issues: list[Issue], sonnet: dict[int, dict], haiku: dict[int, dict]) -> str:
    rows = []
    for task, (scored, truths, _) in tasks(issues).items():
        old = [haiku[i.number][task] for i in scored]
        new = [sonnet[i.number][task] for i in scored]
        before, after, *gap = paired_gap(truths, old, new, "accuracy")
        rows.append(
            [f"{task.capitalize()} accuracy", f"{after:.1%}", f"{before:.1%}", points(*gap)]
        )
        before, after, gap_size, low, high = paired_gap(truths, old, new, "macro_f1")
        rows.append(
            [
                f"{task.capitalize()} macro-F1",
                f"{after:.3f}",
                f"{before:.3f}",
                f"{gap_size:+.3f} ({low:.3f} to {high:.3f})",
            ]
        )
    costs = cost_per_thousand(sonnet), cost_per_thousand(haiku)
    rows.append(
        [
            "Cost per 1,000 issues",
            f"${costs[0]:.2f}",
            f"${costs[1]:.2f}",
            f"{costs[0] / costs[1]:.0f} times as much",
        ]
    )
    return table(["Metric", "Sonnet 5.6", "Haiku 5.5", "Gap (paired)"], rows)


def dev_table(
    dev: list[Issue], test: list[Issue], runs: dict[str, tuple[dict[int, dict], dict[int, dict]]]
) -> str:
    """`runs` maps each model to its (dev, test) predictions."""
    rows = []
    for model, saved in runs.items():
        for task in ("type", "area"):
            scores = []
            for issues, records in zip((dev, test), saved, strict=True):
                scored, truths, _ = tasks(issues)[task]
                scores.append(label_scores(truths, [records[i.number][task] for i in scored]))
            before, after = (s["accuracy"] for s in scores)
            rows.append(
                [
                    model,
                    f"{task.capitalize()} accuracy",
                    f"{before:.1%} of {scores[0]['count']:,}",
                    f"{after:.1%} of {scores[1]['count']:,}",
                    f"{100 * (after - before):+.1f} points",
                ]
            )
    return table(["Model", "Metric", "Dev", "Test", "Change"], rows)


def predictions_csv(items: list[tuple[str, Issue]], records: dict[int, dict]) -> str:
    """One row per issue. Leaves out titles and bodies: the text belongs to its authors."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(CSV_COLUMNS)
    for source, issue in sorted(items, key=lambda item: item[1].number):
        record = records[issue.number]
        writer.writerow(
            [
                issue.number,
                source,
                issue.type,
                ";".join(sorted(area_groups(issue.labels))),
                ";".join(issue.labels),
                record["type"] or "",
                record["area"] or "",
            ]
        )
    return out.getvalue()


def main() -> None:
    final = {model: run_name("final", model, FINAL_PROMPT) for model in MODELS}
    dev = {model: run_name("dev", model, FINAL_PROMPT) for model in MODELS}
    commands = [
        ("Sonnet 5.6 on the test set", "scripts.report_run", final[HEADLINE]),
        ("Haiku 5.5 on the test set", "scripts.report_run", final[SECONDARY]),
        (
            "Haiku 5.5 (old) vs. Sonnet 5.6 (new) on the test set",
            "scripts.compare_runs",
            final[SECONDARY],
            final[HEADLINE],
        ),
        (
            "Haiku 5.5 (old) vs. Sonnet 5.6 (new) on dev",
            "scripts.compare_runs",
            dev[SECONDARY],
            dev[HEADLINE],
        ),
    ]
    items = load_items("final", DATA_DIR)
    test = [issue for source, issue in items if source in MAIN_SOURCES]
    dev_issues = [i for source, i in load_items("dev", DATA_DIR) if source in MAIN_SOURCES]
    saved = {model: load_run(final[model]) for model in MODELS}
    details = saved[HEADLINE][0]
    records = {model: run[1] for model, run in saved.items()}
    dates = sorted(issue.created_at.date() for issue in test)

    kept = without_automation(test)

    # The intervals are slow to compute, so work on every part at once.
    with ThreadPoolExecutor(len(commands)) as threads, ProcessPoolExecutor(3) as processes:
        printed = [threads.submit(run_command, *command[1:]) for command in commands]
        headline = processes.submit(headline_table, test, records[HEADLINE])
        check = processes.submit(headline_table, kept, records[HEADLINE])
        comparison = processes.submit(model_table, test, records[HEADLINE], records[SECONDARY])
        outputs = [job.result() for job in printed]
        headline, check, comparison = headline.result(), check.result(), comparison.result()

    parts = [
        "# Test report\n",
        "Generated from the saved runs by `python -m scripts.write_report`. Don't edit by hand.\n",
        f"- **Test set:** {len(test):,} closed `microsoft/vscode` issues, created {dates[0]} to "
        f"{dates[-1]}, plus {len(items) - len(test)} extra questions",
        f"- **Runs:** one per model, both on commit `{details['commit'][:7]}` with prompt "
        f"`{details['prompt'][:8]}` at {details['effort']} effort\n",
        "## Headline results\n",
        headline,
        "## Sonnet 5.6 vs. Haiku 5.5\n",
        comparison,
        "## Dev vs. test\n",
        "The prompt was tuned on dev, so the test scores are the ones to quote.\n",
        dev_table(dev_issues, test, {m: (load_run(dev[m])[1], records[m]) for m in MODELS}),
        "## Check added after the test run: without automated issues\n",
        "This check wasn't in the test plan, and the headline results don't change. It leaves out "
        f"the {len(test) - len(kept)} test issues labeled "
        f"{', '.join(f'`{label}`' for label in sorted(AUTOMATION_LABELS))}, which suggest that a "
        "tool wrote or triaged the issue.\n",
        check,
        NOTES,
        "## Full output\n",
    ]
    for (title, module, *args), output in zip(commands, outputs, strict=True):
        parts.append(f"### {title}\n")
        parts.append(f"`python -m {module} {' '.join(args)}`\n")
        parts.append(f"```text\n{output}\n```\n")

    EVAL_DIR.mkdir(exist_ok=True)
    write_atomic(EVAL_DIR / "test-report.md", "\n".join(parts))
    for model in MODELS:
        write_atomic(EVAL_DIR / f"predictions-{model}.csv", predictions_csv(items, records[model]))
    print(f"Wrote the report and {len(MODELS)} CSV files to {EVAL_DIR.name}/")


if __name__ == "__main__":
    main()
