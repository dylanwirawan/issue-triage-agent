"""Tests for the issue pull. A fake GitHub stands in for the API, so nothing touches the network."""

import json
import re
from datetime import date, timedelta

import httpx
import pytest

from scripts import pull_issues as pull


def raw_issue(number, labels=("bug",), day="2026-01-15", body="It broke"):
    return {
        "number": number,
        "title": f"Issue {number}",
        "body": body,
        "labels": [{"name": label} for label in labels],
        "created_at": f"{day}T12:00:00Z",
        "closed_at": "2026-10-01T00:00:00Z",
        "html_url": f"https://github.com/microsoft/vscode/issues/{number}",
    }


def ok(items, total=None, incomplete=False):
    total = len(items) if total is None else total
    return httpx.Response(
        200, json={"total_count": total, "incomplete_results": incomplete, "items": items}
    )


def make_search(handler, now=1000.0):
    """A GitHubSearch wired to a fake API. Returns it with the list of waits it asked for."""
    waits = []
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return pull.GitHubSearch(client, sleep=waits.append, now=lambda: now), waits


def replies(*responses):
    """A fake API that gives these responses in order. Exceptions are raised."""
    queue = list(responses)

    def handler(request):
        response = queue.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    return handler


def fake_github(issues, queries=None):
    """A fake API that applies the date filter, paging, and the 1,000-result cap."""

    def handler(request):
        params = request.url.params
        start, end = re.search(r"created:(\S+)\.\.(\S+)", params["q"]).groups()
        if queries is not None:
            queries.append((start, end, int(params["page"])))
        matches = [i for i in issues if start <= i["created_at"][:10] <= end]
        size, page = int(params["per_page"]), int(params["page"])
        if page * size > 1000:
            return httpx.Response(422, text="Only the first 1000 search results are available")
        return ok(matches[(page - 1) * size : page * size], total=len(matches))

    return handler


# --- Windows ---


def test_month_windows_cover_every_day_once():
    windows = pull.month_windows(date(2025, 10, 1), date(2026, 9, 30))
    assert len(windows) == 12
    assert windows[0] == (date(2025, 10, 1), date(2025, 10, 31))
    assert (date(2026, 2, 1), date(2026, 2, 28)) in windows
    assert windows[-1] == (date(2026, 9, 1), date(2026, 9, 30))
    for (_, end), (start, _) in zip(windows, windows[1:]):
        assert start == end + timedelta(days=1)


def test_query_asks_for_closed_issues_with_any_type_label():
    query = pull.build_query(date(2026, 1, 1), date(2026, 1, 31))
    assert query == (
        "repo:microsoft/vscode is:issue is:closed "
        'label:"bug","feature-request","*question" created:2026-01-01..2026-01-31'
    )


def test_fetch_window_reads_every_page():
    search, _ = make_search(fake_github([raw_issue(n) for n in range(250)]))
    items = pull.fetch_window(search, date(2026, 1, 1), date(2026, 1, 31))
    assert [item["number"] for item in items] == list(range(250))


def test_window_at_the_cap_is_not_split():
    queries = []
    search, _ = make_search(fake_github([raw_issue(n) for n in range(1000)], queries))
    assert len(pull.fetch_window(search, date(2026, 1, 1), date(2026, 1, 31))) == 1000
    assert {(start, end) for start, end, _ in queries} == {("2026-01-01", "2026-01-31")}


def test_window_over_the_cap_is_split_without_losing_or_repeating_issues():
    issues = [raw_issue(n, day=f"2026-01-{n % 31 + 1:02d}") for n in range(2500)]
    search, _ = make_search(fake_github(issues))
    items = pull.fetch_window(search, date(2026, 1, 1), date(2026, 1, 31))
    assert sorted(item["number"] for item in items) == list(range(2500))


def test_single_day_over_the_cap_is_an_error():
    search, _ = make_search(fake_github([raw_issue(n) for n in range(1001)]))
    with pytest.raises(pull.PullError, match="over the 1000 cap"):
        pull.fetch_window(search, date(2026, 1, 15), date(2026, 1, 15))


def test_missing_issues_are_an_error():
    search, _ = make_search(replies(ok([raw_issue(1), raw_issue(1)], total=2)))
    with pytest.raises(pull.PullError, match="expected 2 issues but got 1"):
        pull.fetch_window(search, date(2026, 1, 1), date(2026, 1, 31))


# --- Rate limits and retries ---


@pytest.mark.parametrize(
    "response, expected_wait",
    [
        (httpx.Response(429, headers={"retry-after": "17"}), 17),
        (
            httpx.Response(
                403, headers={"x-ratelimit-remaining": "0", "x-ratelimit-reset": "1030"}
            ),
            31,
        ),
        (httpx.Response(403, text="You have exceeded a secondary rate limit"), 60),
    ],
    ids=["retry-after", "reset-time", "no-headers"],
)
def test_rate_limit_waits_as_long_as_github_asks(response, expected_wait):
    search, waits = make_search(replies(response, ok([raw_issue(1)])), now=1000.0)
    assert search.page("q", 1)["total_count"] == 1
    assert waits == [expected_wait]


def test_temporary_failures_are_retried_with_growing_waits():
    search, waits = make_search(
        replies(
            httpx.Response(502),
            httpx.ConnectError("no network"),
            ok([], incomplete=True),
            ok([raw_issue(1)]),
        )
    )
    assert search.page("q", 1)["total_count"] == 1
    assert waits == [1, 2, 4]


def test_gives_up_after_repeated_failures():
    search, waits = make_search(lambda request: httpx.Response(500))
    with pytest.raises(pull.PullError, match="Gave up after 6 attempts"):
        search.page("q", 1)
    assert len(waits) == 5


@pytest.mark.parametrize("status", [401, 403, 422])
def test_permanent_errors_are_not_retried(status):
    search, waits = make_search(replies(httpx.Response(status, text="nope")))
    with pytest.raises(pull.PullError, match=str(status)):
        search.page("q", 1)
    assert waits == []


# --- Resuming ---


def test_rerun_only_fetches_windows_that_are_not_saved(tmp_path):
    january = (date(2026, 1, 1), date(2026, 1, 31))
    february = (date(2026, 2, 1), date(2026, 2, 28))
    issues = [raw_issue(1, day="2026-01-10"), raw_issue(2, day="2026-02-10")]
    queries = []
    search, _ = make_search(fake_github(issues, queries))

    pull.pull_pool(search, tmp_path, [january])
    pool = pull.pull_pool(search, tmp_path, [january, february])

    assert [item["number"] for item in pool] == [1, 2]
    assert [start for start, _, _ in queries] == ["2026-01-01", "2026-02-01"]


def test_failed_window_is_not_saved(tmp_path):
    search, _ = make_search(lambda request: httpx.Response(401))
    with pytest.raises(pull.PullError):
        pull.pull_pool(search, tmp_path, [(date(2026, 1, 1), date(2026, 1, 31))])
    assert list(tmp_path.iterdir()) == []


# --- Cleaning and sampling ---


def test_clean_keeps_only_issues_with_exactly_one_type_label():
    issues = pull.clean(
        [
            raw_issue(3, labels=["*question", "terminal"]),
            raw_issue(1, labels=["bug", "verified"]),
            raw_issue(2, labels=["bug", "feature-request"]),
            raw_issue(4, labels=["info-needed"]),
            raw_issue(1, labels=["bug", "verified"]),
        ]
    )
    assert [(i.number, i.type) for i in issues] == [(1, "bug"), (3, "question")]
    assert issues[1].labels == ["*question", "terminal"]


def test_clean_turns_a_missing_body_into_an_empty_string():
    assert pull.clean([raw_issue(1, body=None)])[0].body == ""


@pytest.fixture
def pool():
    labels = ["bug"] * 70 + ["feature-request"] * 20 + ["*question"] * 10
    return pull.clean(raw_issue(n, labels=[label]) for n, label in enumerate(labels))


def test_sample_splits_the_pool_with_no_overlap(pool):
    main, extra, unused = pull.draw_sample(pool, 40, seed=1)
    assert len(main) == 40
    numbers = [i.number for i in main + extra + unused]
    assert sorted(numbers) == [i.number for i in pool]
    assert {i.type for i in extra} == {"question"}
    assert "question" not in {i.type for i in unused}


def test_sample_depends_only_on_the_seed(pool):
    first = pull.draw_sample(pool, 40, seed=1)
    assert pull.draw_sample(pool, 40, seed=1) == first
    assert pull.draw_sample(pool, 40, seed=2) != first


def test_pool_smaller_than_the_sample_is_an_error(pool):
    with pytest.raises(pull.PullError, match="only has 100"):
        pull.draw_sample(pool, 101, seed=1)


def test_jsonl_round_trip(tmp_path):
    issues = pull.clean([raw_issue(1, body="line one\nline two \u2028 caf\u00e9 \U0001f41b")])
    path = tmp_path / "issues.jsonl"
    pull.write_jsonl(path, issues)
    with path.open(encoding="utf-8") as file:
        assert [pull.Issue(**json.loads(line)) for line in file] == issues
