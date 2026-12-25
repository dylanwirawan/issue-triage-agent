"""Score a saved run against the maintainer labels. Makes no API calls.

    python -m scripts.report_run <run folder name>
    python -m scripts.report_run <run folder name> --errors    also list every wrong answer
"""

import argparse
import json
import statistics
from collections import Counter

from scripts.pull_issues import Issue
from scripts.run_classifier import DATA_DIR, SOURCES, load_finished, load_items
from service.labels import area_groups, template_rules_type, type_hint
from service.scoring import label_scores, ratio

# The most common area group among unscored issues, so no scored issue influenced it.
COMMON_AREA = "agents"
MAIN_SOURCES = {"dev", "test"}

Row = tuple[Issue, dict]


def type_scores(rows: list[Row], predictions: list[str | None]) -> dict:
    return label_scores([{issue.type} for issue, _ in rows], predictions)


def print_scores(name: str, scores: dict) -> None:
    print(f"\n{name}: accuracy {scores['accuracy']:.1%}, macro-F1 {scores['macro_f1']:.3f}")
    print(f"  {'':<21}{'count':>6}{'precision':>11}{'recall':>8}{'F1':>7}")
    for label, s in scores["labels"].items():
        print(
            f"  {label:<21}{s['count']:>6}{s['precision']:>11.1%}{s['recall']:>8.1%}{s['f1']:>7.3f}"
        )


def print_type(title: str, rows: list[Row]) -> None:
    print(f"\n=== Type, {title} ({len(rows)} issues)")
    if not rows:
        return
    print_scores("Claude", type_scores(rows, [r["type"] for _, r in rows]))
    print_scores(
        "Template rules", type_scores(rows, [template_rules_type(i.title, i.body) for i, _ in rows])
    )
    print_scores("Always guess bug", type_scores(rows, ["bug"] * len(rows)))


def print_area(rows: list[Row]) -> None:
    labeled = [(area_groups(issue.labels), record["area"]) for issue, record in rows]
    scored = [(truth, area) for truth, area in labeled if truth]
    single = [(truth, area) for truth, area in scored if len(truth) == 1]
    print(f"\n=== Area ({len(scored)} issues, {len(rows) - len(scored)} skipped: no area label)")
    if not scored:
        return
    truths = [truth for truth, _ in scored]
    print_scores("Claude", label_scores(truths, [area for _, area in scored]))
    baseline = label_scores(truths, [COMMON_AREA] * len(scored))
    print(
        f"\nAlways guess {COMMON_AREA}: accuracy {baseline['accuracy']:.1%}, "
        f"macro-F1 {baseline['macro_f1']:.3f}"
    )
    right = sum(area in truth for truth, area in single)
    print(f"Issues with exactly one group: {ratio(right, len(single)):.1%} of {len(single)}")


def print_cost(records: list[dict]) -> None:
    n = len(records)
    inputs = [r["input_tokens"] for r in records]
    outputs = [r["output_tokens"] for r in records]
    latencies = sorted(r["latency"] for r in records)
    cost = sum(r["cost"] for r in records)
    print(f"\n=== Cost ({n} issues, model {', '.join(sorted({r['model'] for r in records}))})")
    print(f"Input tokens   {sum(inputs):>9,}  average {statistics.mean(inputs):,.0f}")
    print(f"Output tokens  {sum(outputs):>9,}  average {statistics.mean(outputs):,.0f}")
    print(f"Cost           ${cost:.5f}  average ${cost / n:.6f}")
    p95 = latencies[min(int(n * 0.95), n - 1)]
    print(f"Latency        median {statistics.median(latencies):.1f}s, p95 {p95:.1f}s")
    problems = Counter(problem for r in records for problem in r["problems"])
    print(f"No usable answer: {sum(r['type'] is None for r in records)}. Retried: {dict(problems)}")


def print_errors(rows: list[Row]) -> None:
    print("\n=== Wrong answers")
    for issue, record in rows:
        areas = area_groups(issue.labels)
        wrong_type = record["type"] != issue.type
        wrong_area = bool(areas) and record["area"] not in areas
        if not (wrong_type or wrong_area):
            continue
        print(f"\n#{issue.number} {issue.title}")
        if wrong_type:
            hint = type_hint(issue.title, issue.body)
            print(f"  type: predicted {record['type']}, label {issue.type} (text hint: {hint})")
        if wrong_area:
            labels = [label for label in issue.labels if area_groups([label])]
            print(
                f"  area: predicted {record['area']}, label {'/'.join(sorted(areas))} "
                f"(GitHub: {', '.join(labels)})"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="Score a saved run.")
    parser.add_argument("name", help="folder name under data/runs")
    parser.add_argument("--errors", action="store_true", help="list every wrong answer")
    args = parser.parse_args()

    run_dir = DATA_DIR / "runs" / args.name
    details = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    records = {r["number"]: r for r in load_finished(run_dir / "predictions.jsonl")}
    items = load_items(details["set"], DATA_DIR)
    missing = [issue.number for _, issue in items if issue.number not in records]
    if missing:
        raise SystemExit(f"Error: the run isn't finished ({len(missing)} issues left)")

    main_rows = [(i, records[i.number]) for source, i in items if source in MAIN_SOURCES]
    questions = [records[i.number] for source, i in items if source not in MAIN_SOURCES]

    print_type("all", main_rows)
    print_type(
        "no hints in the text", [r for r in main_rows if not type_hint(r[0].title, r[0].body)]
    )
    if questions:
        found = sum(r["type"] == "question" for r in questions)
        source = SOURCES[details["set"]][-1]
        print(f"\n=== Extra questions ({source}.jsonl), recall only")
        print(f"{ratio(found, len(questions)):.1%} ({found} of {len(questions)})")
    print_area(main_rows)
    print_cost(list(records.values()))
    if args.errors:
        print_errors(main_rows)


if __name__ == "__main__":
    main()
