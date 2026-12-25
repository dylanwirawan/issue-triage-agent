"""Scoring for type and area predictions. Pure functions: no files, no network."""

import math
import random
from collections import Counter
from collections.abc import Callable, Sequence


def ratio(part: int, whole: int) -> float:
    return part / whole if whole else 0.0


def label_scores(truths: Sequence[set[str]], predictions: Sequence[str | None]) -> dict:
    """Accuracy, macro-F1, and per-label precision, recall, and F1.

    Each truth is a set, because an issue can have several area groups. A prediction is
    correct if it's in the set. A match counts as a hit for the predicted label only, and the
    issue's other labels don't count as missed. With one-label sets this is ordinary scoring.
    A prediction of None (no usable answer) is wrong.

    Macro-F1 is the plain average over labels that appear in the truths.
    """
    hits: dict[str, int] = {}
    false_alarms: dict[str, int] = {}
    misses: dict[str, int] = {}
    support: dict[str, int] = {}
    for truth, prediction in zip(truths, predictions, strict=True):
        for label in truth:
            support[label] = support.get(label, 0) + 1
        if prediction in truth:
            hits[prediction] = hits.get(prediction, 0) + 1
            continue
        if prediction is not None:
            false_alarms[prediction] = false_alarms.get(prediction, 0) + 1
        for label in truth:
            misses[label] = misses.get(label, 0) + 1

    labels = {}
    for label in sorted(support, key=lambda name: (-support[name], name)):
        hit = hits.get(label, 0)
        # Leaves out issues where the prediction matched another of the issue's labels.
        recall_of = hit + misses.get(label, 0)
        precision = ratio(hit, hit + false_alarms.get(label, 0))
        recall = ratio(hit, recall_of)
        f1 = 2 * precision * recall / (precision + recall) if hit else 0.0
        labels[label] = {
            "count": support[label],
            "recall_of": recall_of,
            "precision": precision,
            "recall": recall,
            "f1": f1,
        }
    return {
        "count": len(truths),
        "accuracy": ratio(sum(hits.values()), len(truths)),
        "macro_f1": ratio(sum(s["f1"] for s in labels.values()), len(labels)),
        "labels": labels,
    }


def bootstrap_interval(
    count: int, measure: Callable[[list[int]], float], rounds: int = 2000, seed: int = 0
) -> tuple[float, float]:
    """A 95% interval for any score, from re-drawing the issues with replacement.

    `measure` gets a list of issue positions and returns the score for those issues. To compare
    two classifiers, have it return their difference: both are then scored on the same re-drawn
    issues, which makes it a paired comparison.
    """
    rng = random.Random(seed)
    results = sorted(measure(rng.choices(range(count), k=count)) for _ in range(rounds))
    return results[int(rounds * 0.025)], results[int(rounds * 0.975) - 1]


def wilson_interval(part: int, whole: int) -> tuple[float, float]:
    """A 95% interval for a simple share. Unlike the bootstrap, it works for tiny counts."""
    if not whole:
        return 0.0, 1.0
    z = 1.96
    share = part / whole
    center = share + z**2 / (2 * whole)
    spread = z * math.sqrt(share * (1 - share) / whole + z**2 / (4 * whole**2))
    scale = 1 + z**2 / whole
    return max(0.0, (center - spread) / scale), min(1.0, (center + spread) / scale)


def confusion(truths: Sequence[str], predictions: Sequence[str | None]) -> Counter:
    """How often each (true label, predicted label) pair occurs."""
    return Counter(zip(truths, predictions, strict=True))
