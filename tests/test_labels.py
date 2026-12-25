"""Tests for the label rules, and that the prompt covers every label."""

import hashlib
import re

import pytest

from service import labels
from service.classify import load_prompt
from service.labels import AREAS, TYPES, area_group, area_groups, template_rules_type, type_hint


@pytest.mark.parametrize(
    "label, group",
    [
        ("agents-window", "agents"),
        ("chat-agents-view", "agents"),  # exact match beats the "chat-" prefix
        ("chat-terminal", "terminal"),
        ("chat-terminal-output-monitor", "terminal"),
        ("terminal-suggest", "terminal"),
        ("chat-lm-management", "models"),
        ("chat-tools", "chat"),
        ("editor-hover", "editor"),
        ("NES", "editor"),
        ("workbench-tabs", "workbench"),
        ("scm", "source-control"),
        ("agent-sandbox", "terminal"),
        ("agent-plugins", "chat"),
        ("markdown-ext", "editor"),
        ("error-list", "workbench"),
        ("dictation", "other"),
        ("voice-mode", "other"),
        ("keybindings", "other"),
        ("a-label-nobody-has-seen", "other"),
        ("verified", None),
        ("bug", None),
        ("*duplicate", None),
        ("~chat-request-failed", None),
        ("electron-39-update", None),
        ("translation-required-french", None),
        ("papercut :drop_of_blood:", None),
    ],
)
def test_area_group(label, group):
    assert area_group(label) == group


def test_area_groups_are_locked():
    """If this fails, the answer key changed and every saved run needs rescoring."""
    rules = repr(
        [
            sorted(labels._EXACT.items()),
            labels._PREFIXES,
            sorted(labels._NOT_AREA),
            labels._NOT_AREA_PATTERN.pattern,
        ]
    )
    assert hashlib.sha256(rules.encode()).hexdigest()[:12] == "f95277d08a94"


def test_area_groups_ignores_labels_that_are_not_areas():
    assert area_groups(["bug", "verified", "chat", "chat-tools", "git"]) == {
        "chat",
        "source-control",
    }
    assert area_groups(["bug", "verified"]) == set()


@pytest.mark.parametrize(
    "title, body, hint",
    [
        ("x", "Type: <b>Bug</b>\n\nIt broke", "bug"),
        ("x", "\r\nType: <b>Feature Request</b>\r\n", "feature-request"),
        ("x", "Type: <b>Performance Issue</b>", "bug"),
        ("x", "<!-- Do Not Delete This! feature_request_template -->", "feature-request"),
        ("x", "<!-- Do Not Delete This! bug_report_template -->", "bug"),
        ("x", "## Type of issue\r\n\r\nFeature request / data loss", "feature-request"),
        ("x", "## Type of issue\n\nAccessibility", None),
        ("x", "## Feature Request\r\nPlease add this", "feature-request"),
        ("x", "**Stack Trace:**\n```", "bug"),
        ("[Bug] It broke", "", "bug"),
        ("Feature request: add a thing", "", "feature-request"),
        ("Bug tracker extension fails", "This is a bug in search", None),
        # When hints disagree, the reporter's own "Type:" line wins.
        ("x", "<!-- bug_report_template -->\nType: <b>Feature Request</b>", "feature-request"),
    ],
)
def test_type_hint(title, body, hint):
    assert type_hint(title, body) == hint


def test_template_rules_guess_bug_without_a_hint():
    assert template_rules_type("Add dark mode", "please") == "bug"
    assert template_rules_type("Feature request: dark mode", "") == "feature-request"


def test_prompt_describes_every_label_and_no_others():
    described = re.findall(r"^- ([a-z-]+):", load_prompt(), re.MULTILINE)
    assert described == [*TYPES, *AREAS]
