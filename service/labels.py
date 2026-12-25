"""What we predict: issue types, area groups, and the rules that map GitHub labels to them.

Everything here was chosen from label descriptions and unscored issues, never the test set.
"""

import re

TYPES = ("bug", "feature-request", "question")

AREAS = (
    "agents",
    "chat",
    "terminal",
    "models",
    "editor",
    "workbench",
    "browser-integration",
    "source-control",
    "accessibility",
    "install-update",
    "other",
)

# --- GitHub label -> area group ---------------------------------------------
# Locked on 2026-12-24 (see DECISIONS.md). Changing this changes the answer key, so scores
# from before and after a change can't be compared. A test fails if the mapping changes.

_GROUP_LABELS = {
    "agents": """agents agents-window agents-bar agents-new-session agents-changes agents-mobile
        agent-host agent-host-protocol agent-host-codex copilot-cli-agent claude-agent codex-agent
        chat-agents-view chat-cloud-agent chat-external-agent chat-claude-agent
        chat-cli-integration automations sessions-list multi-chat-sessions mulit-chat-sessions
        remote-session-tools""",
    "chat": """chat mcp ai-customizations fetch-tool panel-chat quick-chat context-widget
        capi agent-plugins customizations-marketplace github-mcp-server""",
    "terminal": "agent-sandbox",
    "models": """model-picker model-byok model-upgrade chat-lm-management auto-model
        gemini claude gpt xai""",
    "editor": """NES NES-ux NES-extension suggest inline-completions inline-suggestions-quality
        snippets diff-editor multi-diff-editor markdown-editor markdown-ext markdown
        font-token-customization ghost-text bracket-pair-colorization unicode-highlight
        inlay-hints monaco-editor""",
    "workbench": """layout titlebar menus quick-pick quick-open file-explorer settings-editor
        tree-views themes 2026-themes icons-product outline simple-file-dialog native-file-dialog
        dialogs zoom breadcrumbs settings-search keybindings-editor open-editors error-list
        command-center webview-views timeline tree-sticky-scroll list-widget tree-widget
        dropdown grid-widget icons-widget splitview-widget""",
    "browser-integration": "browser-integration simple-browser",
    "source-control": "git scm github pull-requests",
    "accessibility": "accessibility accessibility-signal",
    "install-update": "install-update",
}
_EXACT = {label: group for group, labels in _GROUP_LABELS.items() for label in labels.split()}

# Checked in order, after the exact matches above.
_PREFIXES = (
    ("agents-window-", "agents"),
    ("chat-terminal", "terminal"),
    ("terminal", "terminal"),
    ("chat-", "chat"),
    ("inline-chat", "chat"),
    ("editor-", "editor"),
    ("workbench-", "workbench"),
)

# Labels about status, process, platform, or a cross-cutting concern, not a feature area.
_NOT_AREA = set(
    """bug feature-request
    verified verification-needed verification-found verification-steps-needed
    author-verification-requested insiders-released unreleased on-testplan testplan-item
    testplan-item-for-agent invalid-testplan-item candidate confirmed confirmation-pending
    info-needed repro-steps-needed triage-needed triage-miss under-discussion important
    duplicate invalid wont-fix stale mitigated agent-host-mitigated plan-item iteration-plan
    iteration-plan-draft endgame-plan postponed-during-endgame on-release-notes deferred on-hold
    blocked keep approved spam unc plg debt engineering exploration modernization polish UBB
    team-low-hanging hotspot hackathon live-demo-blocker product-feedback question-discussion
    regression recent-regression stable-anomaly error-telemetry freeze-slow-crash-leak appcenter
    ai-generated ai-analyzed ai-triaged ai-translated automated agent-behavior agent-bakeoff
    human-evals vsc-eval-candidate self-host-qa
    upstream upstream-issue-linked upstream-issue-fixed upstream-issue-pending extension
    accessibility-sla a11ymas a11y-partner security ux ux-feedback-wanted perf performance
    perf-bloat perf-profile dependencies github_actions build-fix flaky-test flaky-test-fix
    unit-test-failure integration-test-failure smoke-test smoke-test-failure test-coverage
    test-disabled windows linux macos wayland android ios-ipados safari firefox edge mojave
    multi-monitor virtual-machine remote-desktop electron chromium nodejs npm deb rpm packaging""".split()
) | {
    "help wanted",
    "good first issue",
    "papercut :drop_of_blood:",
    "new release",
    "help translation",
    "windows 7",
    "windows 11",
}
# "*" and "~" labels trigger bots or record a closing reason, such as "*duplicate".
_NOT_AREA_PATTERN = re.compile(
    r"^[*~]|^electron-|^fixed-in-electron-|^translation-required-|^macos-|^ghcs-|^build-fix-"
    r"|^chat-ext-issue$"
)


def area_group(label: str) -> str | None:
    """The area group for one GitHub label, or None if the label isn't about an area."""
    if label in _NOT_AREA or _NOT_AREA_PATTERN.search(label):
        return None
    if label in _EXACT:
        return _EXACT[label]
    for prefix, group in _PREFIXES:
        if label.startswith(prefix):
            return group
    return "other"


def area_groups(labels: list[str]) -> set[str]:
    """Every area group an issue belongs to. Empty if it has no area label."""
    return {group for label in labels if (group := area_group(label))}


# --- Type hints in the issue text -------------------------------------------

_FLAGS = re.IGNORECASE | re.MULTILINE
_BUG = r"(?:bug|performance issue)"
_FEATURE = r"feature[ -]request"

# (where to look, pattern, type it suggests). The first match wins, so the clearest come first.
_HINTS = [
    (where, re.compile(pattern, _FLAGS), type_name)
    for where, pattern, type_name in (
        # "Type: <b>Bug</b>", written by VS Code's issue reporter.
        ("body", rf"^\W*Type:\W*(?:<b>)?\W*{_FEATURE}", "feature-request"),
        ("body", rf"^\W*Type:\W*(?:<b>)?\W*{_BUG}", "bug"),
        # A "Type of issue" heading with the answer on the next line.
        ("body", rf"^\W*(?:type of issue|issue type)\W*\n\W*{_FEATURE}", "feature-request"),
        ("body", rf"^\W*(?:type of issue|issue type)\W*\n\W*{_BUG}", "bug"),
        # Hidden comments and fixed wording from the GitHub issue templates.
        ("body", r"<!--[^>]*?feature_request_template", "feature-request"),
        ("body", r"<!--[^>]*?bug_report_template", "bug"),
        ("body", r"Describe the feature you'd like", "feature-request"),
        ("body", r"Does this issue occur when all extensions are disabled", "bug"),
        ("body", r"code --disable-extensions", "bug"),
        # Titles such as "[Bug] ..." or "Feature request: ...".
        ("title", r"^\W*(?:feature request|feature|feat|fr)\s*[\]:)\-]", "feature-request"),
        ("title", r"\bfeature request\b", "feature-request"),
        ("title", r"^\W*bug\s*[\]:)\-]", "bug"),
        # A heading such as "## Feature request".
        (
            "body",
            r"^\s*(?:#{1,6}|\*\*)\W*(?:feature request|feature description|feature)\W*$",
            "feature-request",
        ),
        ("body", r"^\s*(?:#{1,6}|\*\*)\W*(?:bug report|bug description|bug)\W*$", "bug"),
        # Error reports generated from telemetry.
        ("body", r"^\W*(?:error bucket|stack trace)\W*$", "bug"),
    )
]


def type_hint(title: str, body: str) -> str | None:
    """The type the issue text gives away, or None if it has no hint."""
    # GitHub bodies use CRLF. "$" only matches before "\n", so normalize first.
    text = {"title": title, "body": body.replace("\r\n", "\n")}
    for where, pattern, type_name in _HINTS:
        if pattern.search(text[where]):
            return type_name
    return None


def template_rules_type(title: str, body: str) -> str:
    """Baseline: trust the hint, and guess bug when there isn't one."""
    return type_hint(title, body) or "bug"
