"""Split the pulled issues into dev and test, and set aside questions for tuning.

    python -m scripts.split_data

Reads data/issues.jsonl and data/questions_extra.jsonl, then writes:
    data/dev.jsonl                500 issues for tuning the prompt
    data/test.jsonl               1,500 issues, scored once at the end
    data/questions_tuning.jsonl   40 extra questions for tuning
    data/questions_extra.jsonl    the other extra questions, for scoring only

It runs once. Splitting again after tuning could move test issues into dev.
"""

import random
from collections import Counter
from pathlib import Path

from scripts.pull_issues import ROOT, Issue, write_jsonl

DEV_SIZE = 500
TUNING_QUESTIONS = 40
SEED = 42


def read_jsonl(path: Path) -> list[Issue]:
    with path.open(encoding="utf-8") as file:
        return [Issue.model_validate_json(line) for line in file]


def stratified_split(
    issues: list[Issue], dev_size: int, seed: int
) -> tuple[list[Issue], list[Issue]]:
    """Split into (dev, test), giving both the same mix of types."""
    by_type: dict[str, list[Issue]] = {}
    for issue in issues:
        by_type.setdefault(issue.type, []).append(issue)

    # Each type's exact share is rarely a whole number. Round down, then give the
    # leftover places to the types that lost the most (ties go to the rarer type).
    exact = {name: len(group) * dev_size / len(issues) for name, group in by_type.items()}
    counts = {name: int(share) for name, share in exact.items()}
    leftover = dev_size - sum(counts.values())
    neediest = sorted(by_type, key=lambda name: (counts[name] - exact[name], len(by_type[name])))
    for name in neediest[:leftover]:
        counts[name] += 1

    rng = random.Random(seed)
    dev_numbers = set()
    for name in sorted(by_type):
        dev_numbers |= {issue.number for issue in rng.sample(by_type[name], counts[name])}
    dev = [issue for issue in issues if issue.number in dev_numbers]
    test = [issue for issue in issues if issue.number not in dev_numbers]
    return dev, test


def split_questions(
    questions: list[Issue], tuning_size: int, seed: int
) -> tuple[list[Issue], list[Issue]]:
    """Split the extra questions into (tuning, scoring-only)."""
    chosen = {issue.number for issue in random.Random(seed).sample(questions, tuning_size)}
    tuning = [issue for issue in questions if issue.number in chosen]
    scoring = [issue for issue in questions if issue.number not in chosen]
    return tuning, scoring


def split_files(data_dir: Path, dev_size: int, tuning_size: int, seed: int) -> dict[str, list]:
    outputs = [data_dir / f"{name}.jsonl" for name in ("dev", "test", "questions_tuning")]
    existing = [path.name for path in outputs if path.exists()]
    if existing:
        raise SystemExit(f"Already split: {', '.join(existing)} exists. Nothing was changed.")

    dev, test = stratified_split(read_jsonl(data_dir / "issues.jsonl"), dev_size, seed)
    tuning, scoring = split_questions(
        read_jsonl(data_dir / "questions_extra.jsonl"), tuning_size, seed
    )
    parts = {"dev": dev, "test": test, "questions_tuning": tuning, "questions_extra": scoring}
    for name, issues in parts.items():
        write_jsonl(data_dir / f"{name}.jsonl", issues)
    return parts


def main() -> None:
    parts = split_files(ROOT / "data", DEV_SIZE, TUNING_QUESTIONS, SEED)
    for name, issues in parts.items():
        print(f"{name:<18}{len(issues):>5}  {dict(Counter(i.type for i in issues).most_common())}")


if __name__ == "__main__":
    main()
