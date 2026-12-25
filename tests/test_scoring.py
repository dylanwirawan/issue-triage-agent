"""Tests for scoring, checked against results worked out by hand."""

import pytest

from service.scoring import label_scores


def test_single_label_scores():
    truths = [{"bug"}, {"bug"}, {"bug"}, {"feature"}, {"question"}]
    scores = label_scores(truths, ["bug", "bug", "feature", "feature", "bug"])
    assert scores["accuracy"] == pytest.approx(3 / 5)
    assert scores["labels"]["bug"] == pytest.approx(
        {"count": 3, "precision": 2 / 3, "recall": 2 / 3, "f1": 2 / 3}
    )
    assert scores["labels"]["feature"] == pytest.approx(
        {"count": 1, "precision": 1 / 2, "recall": 1, "f1": 2 / 3}
    )
    assert scores["labels"]["question"]["f1"] == 0
    assert scores["macro_f1"] == pytest.approx((2 / 3 + 2 / 3 + 0) / 3)


def test_matching_any_of_several_groups_is_fully_correct():
    scores = label_scores([{"chat", "agents"}, {"chat"}], ["agents", "chat"])
    assert scores["accuracy"] == 1
    assert scores["labels"]["chat"]["recall"] == 1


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
