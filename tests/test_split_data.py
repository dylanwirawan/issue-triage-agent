"""Tests for the dev/test split."""

from collections import Counter

import pytest

from scripts import split_data as split
from scripts.pull_issues import Issue, write_jsonl


def make_issues(types, first=1):
    return [
        Issue(
            number=number,
            title=f"Issue {number}",
            body="",
            type=type_name,
            labels=[],
            created_at="2026-01-01T00:00:00Z",
            closed_at="2026-01-02T00:00:00Z",
            url="https://example.com",
        )
        for number, type_name in enumerate(types, first)
    ]


@pytest.fixture
def issues():
    # The real mix of types.
    return make_issues(["bug"] * 1434 + ["feature-request"] * 512 + ["question"] * 54)


def test_split_has_the_right_sizes_and_no_overlap(issues):
    dev, test = split.stratified_split(issues, 500, seed=1)
    assert (len(dev), len(test)) == (500, 1500)
    assert sorted(i.number for i in dev + test) == [i.number for i in issues]


def test_split_keeps_the_mix_of_types(issues):
    dev, _ = split.stratified_split(issues, 500, seed=1)
    # Exact shares are 358.5, 128, and 13.5. The tie goes to the rarer type.
    assert Counter(i.type for i in dev) == {"bug": 358, "feature-request": 128, "question": 14}


def test_split_depends_only_on_the_seed(issues):
    first = split.stratified_split(issues, 500, seed=1)
    assert split.stratified_split(issues, 500, seed=1) == first
    assert split.stratified_split(issues, 500, seed=2) != first


def test_split_files_moves_questions_and_refuses_to_run_twice(tmp_path, issues):
    write_jsonl(tmp_path / "issues.jsonl", issues)
    questions = make_issues(["question"] * 187, first=5000)
    write_jsonl(tmp_path / "questions_extra.jsonl", questions)

    split.split_files(tmp_path, 500, 40, seed=1)

    tuning = split.read_jsonl(tmp_path / "questions_tuning.jsonl")
    scoring = split.read_jsonl(tmp_path / "questions_extra.jsonl")
    assert (len(tuning), len(scoring)) == (40, 147)
    assert sorted(i.number for i in tuning + scoring) == [i.number for i in questions]

    before = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    with pytest.raises(SystemExit, match="Already split"):
        split.split_files(tmp_path, 500, 40, seed=2)
    assert {path.name: path.read_bytes() for path in tmp_path.iterdir()} == before
