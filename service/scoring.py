"""Scoring for type and area predictions. Pure functions: no files, no network."""

from collections.abc import Sequence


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
        precision = ratio(hit, hit + false_alarms.get(label, 0))
        recall = ratio(hit, hit + misses.get(label, 0))
        f1 = 2 * precision * recall / (precision + recall) if hit else 0.0
        labels[label] = {
            "count": support[label],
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
