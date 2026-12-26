"""Tests for the published report and CSV files."""

import csv
import io

from scripts.write_report import (
    CSV_COLUMNS,
    headline_table,
    predictions_csv,
    without_automation,
)
from tests.test_split_data import make_issues


def prediction(type_name="bug", area="chat"):
    return {"type": type_name, "area": area}


def test_csv_has_labels_and_predictions_but_no_issue_text():
    issue = make_issues(["bug"])[0].model_copy(
        update={
            "title": "SECRET TITLE",
            "body": "SECRET BODY",
            "labels": ["bug", "terminal", "chat"],
        }
    )
    text = predictions_csv([("test", issue)], {issue.number: prediction()})
    assert "SECRET" not in text
    header, row = csv.reader(io.StringIO(text))
    assert header == CSV_COLUMNS
    assert row == [
        str(issue.number), "test", "bug", "chat;terminal", "bug;terminal;chat", "bug", "chat",
    ]  # fmt: skip


def test_csv_leaves_missing_answers_blank():
    issue = make_issues(["bug"])[0].model_copy(update={"labels": ["bug"]})
    text = predictions_csv([("test", issue)], {issue.number: prediction(None, None)})
    assert text.splitlines()[1] == f"{issue.number},test,bug,,bug,,"


def test_headline_skips_issues_without_an_area_label():
    first, second = make_issues(["bug", "bug"])
    issues = [
        first.model_copy(update={"labels": ["bug", "terminal"]}),
        second.model_copy(update={"labels": ["bug"]}),
    ]
    text = headline_table(issues, {i.number: prediction(area="terminal") for i in issues})
    assert "| Type accuracy | 2 | 100.0%" in text
    assert "| Area accuracy | 1 | 100.0%" in text


def test_check_leaves_out_only_issues_with_an_automation_label():
    labels = [["bug"], ["bug", "error-telemetry"], ["ai-triaged"], ["bug", "agents"]]
    issues = [
        issue.model_copy(update={"labels": names})
        for issue, names in zip(make_issues(["bug"] * 4), labels, strict=True)
    ]
    assert [issue.number for issue in without_automation(issues)] == [1, 4]
