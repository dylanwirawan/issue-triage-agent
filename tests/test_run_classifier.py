"""Tests for running, stopping, and resuming. The classifier is faked throughout."""

import json

import anthropic
import httpx2
import pytest

from scripts import run_classifier as runner
from scripts.pull_issues import write_jsonl
from service.classify import Result
from tests.test_split_data import make_issues


def items(count, source="dev"):
    return [(source, issue) for issue in make_issues(["bug"] * count)]


def result(cost=0.01):
    return Result("bug", "chat", [], "claude-haiku-5-5", 1000, 100, cost, 0.5)


class FakeClassifier:
    """Records which issues were sent. Raises a network error for the ones in `broken`."""

    def __init__(self, broken=()):
        self.sent = []
        self.broken = set(broken)

    def __call__(self, issue):
        self.sent.append(issue.number)
        if issue.number in self.broken:
            raise anthropic.APIConnectionError(request=httpx2.Request("POST", "https://x"))
        return result()


def do_run(todo, classifier, path, max_cost=100.0, workers=1):
    return runner.run(todo, classifier, lambda issue: 0.01, path, max_cost, workers)


def saved(path):
    return [record["number"] for record in runner.load_finished(path)]


def test_every_issue_is_saved_with_its_source(tmp_path):
    path = tmp_path / "p.jsonl"
    todo = items(20) + [("questions_tuning", i) for i in make_issues(["question"], first=99)]
    records = do_run(todo, FakeClassifier(), path, workers=4)
    assert sorted(saved(path)) == [*range(1, 21), 99]
    assert {r["number"]: r["source"] for r in records}[99] == "questions_tuning"


def test_network_failure_stops_the_run_and_resume_skips_finished_issues(tmp_path):
    path = tmp_path / "p.jsonl"
    with pytest.raises(runner.RunError, match="Run the same command again"):
        do_run(items(5), FakeClassifier(broken=[3]), path)
    assert saved(path) == [1, 2]  # the failed issue isn't saved as a wrong answer

    second = FakeClassifier()
    do_run(items(5), second, path)
    assert second.sent == [3, 4, 5]
    assert saved(path) == [1, 2, 3, 4, 5]


def test_a_line_cut_off_by_a_crash_is_redone(tmp_path):
    path = tmp_path / "p.jsonl"
    do_run(items(2), FakeClassifier(), path)
    path.write_text(path.read_text() + '{"number": 3, "ty')
    again = FakeClassifier()
    do_run(items(3), again, path)
    assert again.sent == [3]
    assert saved(path) == [1, 2, 3]


@pytest.mark.parametrize("workers", [1, 4])
def test_spending_cap_is_never_passed_and_counts_earlier_spending(tmp_path, workers):
    path = tmp_path / "p.jsonl"
    for _ in range(2):
        with pytest.raises(runner.RunError, match="spending cap"):
            do_run(items(10), FakeClassifier(), path, max_cost=0.035, workers=workers)
        assert len(saved(path)) == 3


def test_run_can_only_resume_with_the_same_details(tmp_path):
    runner.open_run(tmp_path / "final", {"model": "a", "commit": "1"})
    runner.open_run(tmp_path / "final", {"model": "a", "commit": "1"})
    with pytest.raises(runner.RunError, match="these changed: model, commit"):
        runner.open_run(tmp_path / "final", {"model": "b", "commit": "2"})


def test_run_details_cover_model_prompt_and_data():
    base = runner.describe_run("dev", "m", "prompt", items(3))
    assert runner.describe_run("dev", "m", "prompt", items(3)) == base
    for other in (("n", "prompt", 3), ("m", "new prompt", 3), ("m", "prompt", 2)):
        assert runner.describe_run("dev", *other[:2], items(other[2])) != base


def test_final_run_needs_committed_code_and_records_the_commit(monkeypatch):
    monkeypatch.setattr(runner, "FINAL_PROMPT", runner.c.fingerprint("prompt")[:8])
    monkeypatch.setattr(runner, "git", lambda *args: " M prompts/classify.md")
    with pytest.raises(runner.RunError, match="Commit these"):
        runner.describe_run("final", "m", "prompt", items(1))
    monkeypatch.setattr(runner, "git", lambda *a: "" if a[0] == "status" else "abc123")
    assert runner.describe_run("final", "m", "prompt", items(1))["commit"] == "abc123"


def test_final_run_needs_the_final_prompt(monkeypatch):
    monkeypatch.setattr(runner, "git", lambda *a: "" if a[0] == "status" else "abc123")
    with pytest.raises(runner.RunError, match="must use prompt"):
        runner.describe_run("final", "m", "a different prompt", items(1))
    assert runner.describe_run("final", "m", runner.c.load_prompt(), items(1))


def test_each_model_gets_exactly_one_final_folder():
    first = runner.run_name("final", "sonnet", "prompt-1")
    assert runner.run_name("final", "sonnet", "prompt-2") == first
    assert runner.run_name("final", "haiku", "prompt-1") != first
    # Dev runs can be repeated with new prompts.
    assert runner.run_name("dev", "haiku", "aaaaaaaa1") != runner.run_name("dev", "haiku", "bbbbbbbb1")


def test_running_a_finished_run_again_sends_nothing(tmp_path):
    path = tmp_path / "p.jsonl"
    do_run(items(3), FakeClassifier(), path)
    again = FakeClassifier()
    assert len(do_run(items(3), again, path)) == 3
    assert again.sent == []


@pytest.fixture
def data_dir(tmp_path):
    first = 1
    for name, count in [("dev", 30), ("questions_tuning", 4), ("test", 50), ("questions_extra", 6)]:
        write_jsonl(tmp_path / f"{name}.jsonl", make_issues(["question"] * count, first))
        first += count
    return tmp_path


def test_each_run_uses_only_its_own_files(data_dir):
    def sources(name):
        return {source for source, _ in runner.load_items(name, data_dir)}

    assert sources("pilot") == {"dev"}
    assert sources("dev") == {"dev", "questions_tuning"}
    assert sources("final") == {"test", "questions_extra"}
    assert len(runner.load_items("pilot", data_dir)) == 20
    assert runner.load_items("pilot", data_dir) == runner.load_items("pilot", data_dir)


def test_final_run_refuses_issues_used_for_tuning(data_dir):
    write_jsonl(data_dir / "questions_extra.jsonl", make_issues(["question"], first=31))
    with pytest.raises(runner.RunError, match="1 scored issues were also used for tuning"):
        runner.load_items("final", data_dir)
