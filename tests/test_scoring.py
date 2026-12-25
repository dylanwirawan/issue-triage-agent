"""Tests for scoring, checked against results worked out by hand."""

import pytest

from service.scoring import bootstrap_interval, confusion, label_scores, wilson_interval


def test_single_label_scores():
    truths = [{"bug"}, {"bug"}, {"bug"}, {"feature"}, {"question"}]
    scores = label_scores(truths, ["bug", "bug", "feature", "feature", "bug"])
    assert scores["accuracy"] == pytest.approx(3 / 5)
    assert scores["labels"]["bug"] == pytest.approx(
        {"count": 3, "recall_of": 3, "precision": 2 / 3, "recall": 2 / 3, "f1": 2 / 3}
    )
    assert scores["labels"]["feature"] == pytest.approx(
        {"count": 1, "recall_of": 1, "precision": 1 / 2, "recall": 1, "f1": 2 / 3}
    )
    assert scores["labels"]["question"]["f1"] == 0
    assert scores["macro_f1"] == pytest.approx((2 / 3 + 2 / 3 + 0) / 3)


def test_matching_any_of_several_groups_is_fully_correct():
    scores = label_scores([{"chat", "agents"}, {"chat"}], ["agents", "chat"])
    assert scores["accuracy"] == 1
    assert scores["labels"]["chat"]["recall"] == 1
    # Both issues have "chat", but the first was matched as "agents", so recall is out of 1.
    assert (scores["labels"]["chat"]["count"], scores["labels"]["chat"]["recall_of"]) == (2, 1)


def test_missing_every_group_counts_against_each_of_them():
    scores = label_scores([{"chat", "agents"}, {"chat"}], ["editor", "chat"])
    assert scores["accuracy"] == 1 / 2
    assert scores["labels"]["chat"]["recall"] == 1 / 2
    assert scores["labels"]["agents"]["recall"] == 0


def test_no_usable_answer_is_wrong_but_not_a_false_alarm():
    scores = label_scores([{"bug"}, {"bug"}], [None, "bug"])
    assert scores["accuracy"] == 1 / 2
    assert scores["labels"]["bug"]["precision"] == 1
    assert scores["labels"]["bug"]["recall"] == 1 / 2


def test_empty_input():
    assert label_scores([], [])["accuracy"] == 0


def test_wilson_interval_matches_known_values():
    assert wilson_interval(2, 14) == pytest.approx((0.040, 0.399), abs=0.001)
    assert wilson_interval(0, 10) == pytest.approx((0, 0.278), abs=0.001)


def test_bootstrap_interval_is_repeatable_and_close_to_the_formula():
    right = [1] * 450 + [0] * 50

    def accuracy(rows):
        return sum(right[i] for i in rows) / len(rows)

    interval = bootstrap_interval(500, accuracy)
    assert interval == bootstrap_interval(500, accuracy)
    assert interval == pytest.approx((0.874, 0.926), abs=0.006)  # 90% +/- 1.96 standard errors


def test_paired_bootstrap_ignores_issues_both_get_the_same():
    # Classifier A beats B on 20 of 500 issues and never loses, so the gap must stay above 0.
    a_better = [1] * 20 + [0] * 480
    low, high = bootstrap_interval(500, lambda rows: sum(a_better[i] for i in rows) / 500)
    assert 0 < low < 0.04 < high


def test_confusion_counts_each_pair():
    pairs = confusion(["bug", "bug", "question"], ["bug", "question", None])
    assert pairs["bug", "bug"] == pairs["bug", "question"] == pairs["question", None] == 1
