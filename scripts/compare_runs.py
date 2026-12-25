"""Compare two saved runs on the same issues, with paired bootstrap intervals. No API calls.

    python -m scripts.compare_runs <old run> <new run>

Uses the natural dev or test issues only, never the extra questions. Both runs are scored with
the current area groups. An interval that excludes zero means the gap is unlikely to be luck.
"""

import argparse
import json
import statistics

from scripts.report_run import MAIN_SOURCES
from scripts.run_classifier import DATA_DIR, load_finished, load_items
from service.labels import area_groups
from service.scoring import bootstrap_interval, label_scores


def paired_gap(
    truths: list[set[str]], old: list[str | None], new: list[str | None], key: str
) -> tuple[float, float, float, float, float]:
    """(old score, new score, gap, low, high). Each resample scores both runs on the same issues."""

    def gap(rows) -> float:
        picked = [truths[i] for i in rows]
        return (
            label_scores(picked, [new[i] for i in rows])[key]
            - label_scores(picked, [old[i] for i in rows])[key]
        )

    everything = range(len(truths))
    low, high = bootstrap_interval(len(truths), gap)
    return (
        label_scores(truths, old)[key],
        label_scores(truths, new)[key],
        gap(everything),
        low,
        high,
    )


def load_run(name: str) -> tuple[dict, dict[int, dict]]:
    run_dir = DATA_DIR / "runs" / name
    details = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    return details, {r["number"]: r for r in load_finished(run_dir / "predictions.jsonl")}


def print_cost(name: str, records: list[dict]) -> None:
    """Cost and latency over every issue in the run, including extra questions."""
    n = len(records)
    latencies = sorted(r["latency"] for r in records)
    print(
        f"{name}: ${1000 * sum(r['cost'] for r in records) / n:.3f} per 1,000 issues, "
        f"median {statistics.median(latencies):.2f}s, "
        f"p95 {latencies[min(int(n * 0.95), n - 1)]:.2f}s, "
        f"{sum(r['input_tokens'] for r in records) / n:,.0f} tokens in, "
        f"{sum(r['output_tokens'] for r in records) / n:,.0f} out, "
        f"{sum(r['type'] is None for r in records)} without a usable answer"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare two saved runs.")
    parser.add_argument("old")
    parser.add_argument("new")
    args = parser.parse_args()
    (old_details, old), (new_details, new) = load_run(args.old), load_run(args.new)
    if old_details["data"] != new_details["data"]:
        raise SystemExit("Error: these runs used different issues")

    issues = [i for source, i in load_items(old_details["set"], DATA_DIR) if source in MAIN_SOURCES]
    if any(i.number not in old or i.number not in new for i in issues):
        raise SystemExit("Error: both runs must be finished")

    with_area = [i for i in issues if area_groups(i.labels)]
    tasks = {
        "type": (issues, [{i.type} for i in issues]),
        "area": (with_area, [area_groups(i.labels) for i in with_area]),
    }
    print(f"{'':<16}{'issues':>7}{'old':>8}{'new':>8}{'gap':>8}   95% interval")
    for task, (rows, truths) in tasks.items():
        a = [old[i.number][task] for i in rows]
        b = [new[i.number][task] for i in rows]
        for key in ("accuracy", "macro_f1"):
            before, after, gap, low, high = paired_gap(truths, a, b, key)
            name = f"{task} {key.replace('_', '-')}"
            print(
                f"{name:<16}{len(rows):>7}{before:>8.3f}{after:>8.3f}{gap:>+8.3f}"
                f"   {low:+.3f} to {high:+.3f}"
            )
        fixed = sum(x not in t and y in t for t, x, y in zip(truths, a, b, strict=True))
        broken = sum(x in t and y not in t for t, x, y in zip(truths, a, b, strict=True))
        print(f"  {task}: {fixed} fixed, {broken} newly wrong")
    print()
    print_cost(f"old ({old_details['model']})", list(old.values()))
    print_cost(f"new ({new_details['model']})", list(new.values()))


if __name__ == "__main__":
    main()
