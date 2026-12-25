"""Score a saved run against the maintainer labels. Makes no API calls.

    python -m scripts.report_run <run folder name>
    python -m scripts.report_run <run folder name> --errors    also list every wrong answer
"""

import argparse
import json
import statistics
from collections import Counter

from scripts.pull_issues import Issue
from scripts.run_classifier import DATA_DIR, load_finished, load_items
from service.labels import AREAS, TYPES, area_groups, template_rules_type, type_hint
from service.scoring import bootstrap_interval, confusion, label_scores, ratio, wilson_interval

# The most common area group among unscored issues, so no scored issue influenced it.
COMMON_AREA = "agents"
MAIN_SOURCES = {"dev", "test"}

Row = tuple[Issue, dict]


def pct(interval: tuple[float, float]) -> str:
    return f"{interval[0]:.1%} to {interval[1]:.1%}"


def print_comparison(truths: list[set[str]], guesses: dict[str, list[str | None]]) -> None:
    """Compare the classifier (first entry) with its baselines, then show per-label scores."""

    def score(name: str, key: str, rows: list[int]) -> float:
        picked = guesses[name]
        return label_scores([truths[i] for i in rows], [picked[i] for i in rows])[key]

    n = len(truths)
    print(f"\n  {'':<22}{'accuracy':>9}  {'95% interval':<17}{'macro-F1':>9}  95% interval")
    for name, predictions in guesses.items():
        s = label_scores(truths, predictions)
        accuracy = bootstrap_interval(n, lambda rows: score(name, "accuracy", rows))
        low, high = bootstrap_interval(n, lambda rows: score(name, "macro_f1", rows))
        print(
            f"  {name:<22}{s['accuracy']:>9.1%}  {pct(accuracy):<17}"
            f"{s['macro_f1']:>9.3f}  {low:.3f} to {high:.3f}"
        )

    first, *baselines = guesses
    for name in baselines:
        gap = score(first, "accuracy", range(n)) - score(name, "accuracy", range(n))
        interval = bootstrap_interval(
            n, lambda rows: score(first, "accuracy", rows) - score(name, "accuracy", rows)
        )
        print(f"  {first} minus {name.lower()}: {gap:+.1%} accuracy ({pct(interval)})")

    for name, predictions in guesses.items():
        print(f"\n  {name:<21}{'count':>6}{'precision':>11}{'recall':>8}{'out of':>8}{'F1':>7}")
        for label, s in label_scores(truths, predictions)["labels"].items():
            print(
                f"  {label:<21}{s['count']:>6}{s['precision']:>11.1%}"
                f"{s['recall']:>8.1%}{s['recall_of']:>8}{s['f1']:>7.3f}"
            )


def print_confusion(truths: list[str], predictions: list[str | None], order: tuple) -> None:
    """Rows are maintainer labels and columns are predictions."""
    pairs = confusion(truths, predictions)
    columns = [*order, None] if None in predictions else list(order)
    print("\n  Rows: maintainer label. Columns: prediction.")
    print("  " + " " * 20 + "".join(f"{(name or 'none')[:9]:>10}" for name in columns))
    for truth in order:
        print(f"  {truth:<20}" + "".join(f"{pairs[truth, name] or '.':>10}" for name in columns))


def print_type(title: str, rows: list[Row]) -> None:
    print(f"\n=== Type, {title} ({len(rows)} issues)")
    if not rows:
        return
    guesses = {
        "Claude": [record["type"] for _, record in rows],
        "Template rules": [template_rules_type(i.title, i.body) for i, _ in rows],
        "Always guess bug": ["bug"] * len(rows),
    }
    print_comparison([{issue.type} for issue, _ in rows], guesses)
    print_confusion([issue.type for issue, _ in rows], guesses["Claude"], TYPES)


def print_question_recall(items: list[tuple[str, Issue]], records: dict[int, dict]) -> None:
    print("\n=== Question recall, by file")
    for source in dict.fromkeys(source for source, _ in items):
        found = [
            records[i.number]["type"] == "question"
            for s, i in items
            if s == source and i.type == "question"
        ]
        share = ratio(sum(found), len(found))
        interval = pct(wilson_interval(sum(found), len(found)))
        print(f"  {source + '.jsonl':<24}{share:>6.1%}  {sum(found)} of {len(found)} ({interval})")


def print_area(rows: list[Row]) -> None:
    labeled = [(area_groups(issue.labels), record["area"]) for issue, record in rows]
    scored = [(truth, area) for truth, area in labeled if truth]
    single = [(next(iter(truth)), area) for truth, area in scored if len(truth) == 1]
    print(f"\n=== Area ({len(scored)} issues, {len(rows) - len(scored)} skipped: no area label)")
    if not scored:
        return
    guesses = {
        "Claude": [area for _, area in scored],
        f"Always guess {COMMON_AREA}": [COMMON_AREA] * len(scored),
    }
    print_comparison([truth for truth, _ in scored], guesses)
    right = sum(area == truth for truth, area in single)
    print(
        f"\n  Issues with exactly one group: {ratio(right, len(single)):.1%}, "
        f"{right} of {len(single)} ({pct(wilson_interval(right, len(single)))})"
    )
    print_confusion([truth for truth, _ in single], [area for _, area in single], AREAS)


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

    print_type("all", main_rows)
    print_type("with a hint", [r for r in main_rows if type_hint(r[0].title, r[0].body)])
    print_type("without a hint", [r for r in main_rows if not type_hint(r[0].title, r[0].body)])
    print_question_recall(items, records)
    print_area(main_rows)
    print_cost(list(records.values()))
    if args.errors:
        print_errors(main_rows)


if __name__ == "__main__":
    main()
