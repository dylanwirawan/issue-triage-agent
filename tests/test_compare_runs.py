"""Tests for the paired comparison."""

import pytest

from scripts.compare_runs import paired_gap

TRUTHS = [{"bug"}] * 100 + [{"feature"}] * 100


def test_identical_runs_have_no_gap():
    same = ["bug"] * 200
    assert paired_gap(TRUTHS, same, same, "accuracy") == (0.5, 0.5, 0, 0, 0)


def test_gap_is_new_minus_old_and_swapping_the_runs_flips_it():
    old = ["bug"] * 200
    new = ["bug"] * 170 + ["feature"] * 30
    before, after, gap, low, high = paired_gap(TRUTHS, old, new, "accuracy")
    assert (before, after, gap) == pytest.approx((0.5, 0.65, 0.15))
    assert 0 < low < 0.15 < high
    assert paired_gap(TRUTHS, new, old, "accuracy")[2] == pytest.approx(-0.15)
