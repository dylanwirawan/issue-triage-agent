"""Pull closed microsoft/vscode issues that have a type label, then draw the eval sample.

Read-only: the only network calls are GET requests to GitHub's search endpoint.

    python scripts/pull_issues.py

Outputs:
    data/raw/<start>_<end>.json   every search match, one file per month
    data/issues.jsonl             the main sample, in the pool's natural mix of types
    data/questions_extra.jsonl    questions that were not drawn for the main sample
"""

import argparse
import json
import os
import random
import time
from collections import Counter
from collections.abc import Callable, Iterable
from datetime import date, datetime, timedelta
from pathlib import Path

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
SEARCH_URL = "https://api.github.com/search/issues"
REPO = "microsoft/vscode"

# GitHub label -> the type name we predict.
TYPE_LABELS = {"bug": "bug", "feature-request": "feature-request", "*question": "question"}

FIRST_DAY = date(2025, 10, 1)
LAST_DAY = date(2026, 9, 30)

PAGE_SIZE = 100
SEARCH_CAP = 1000  # GitHub never returns more than this many results per query
MAX_ATTEMPTS = 6


class PullError(RuntimeError):
    """The pull can't continue without risking missing or wrong data."""


class Issue(BaseModel):
    number: int
    title: str
    body: str
    type: str
    labels: list[str]  # the answer key: never show these to the classifier
    created_at: datetime
    closed_at: datetime
    url: str


# --- Fetching ---------------------------------------------------------------


class GitHubSearch:
    """GitHub issue search with rate-limit waits and retries.

    `sleep` and `now` are parameters so tests can run without really waiting.
    """

    def __init__(
        self,
        client: httpx.Client,
        sleep: Callable[[float], None] = time.sleep,
        now: Callable[[], float] = time.time,
    ):
        self.client = client
        self.sleep = sleep
        self.now = now

    def page(self, query: str, page: int) -> dict:
        """Fetch one page of results, waiting and retrying as needed."""
        params = {
            "q": query,
            "sort": "created",
            "order": "asc",
            "per_page": PAGE_SIZE,
            "page": page,
        }
        problem = ""
        for attempt in range(MAX_ATTEMPTS):
            wait = 2.0**attempt
            try:
                response = self.client.get(SEARCH_URL, params=params)
            except httpx.TransportError as error:
                problem = f"network error: {error!r}"
            else:
                if response.status_code == 200:
                    data = response.json()
                    if not data["incomplete_results"]:
                        return data
                    problem = "GitHub timed out and returned incomplete results"
                elif is_rate_limited(response):
                    problem = "rate limited"
                    wait = self.rate_limit_wait(response)
                elif response.status_code >= 500:
                    problem = f"server error {response.status_code}"
                else:
                    # A bad token or bad query fails the same way every time.
                    raise PullError(f"GitHub returned {response.status_code}: {response.text[:300]}")

            if attempt < MAX_ATTEMPTS - 1:
                print(f"  {problem}; waiting {wait:.0f}s", flush=True)
                self.sleep(wait)
        raise PullError(f"Gave up after {MAX_ATTEMPTS} attempts: {problem}")

    def rate_limit_wait(self, response: httpx.Response) -> float:
        """Seconds to wait, using whichever header GitHub sent."""
        if "retry-after" in response.headers:
            return float(response.headers["retry-after"])
        if response.headers.get("x-ratelimit-remaining") == "0":
            reset = float(response.headers["x-ratelimit-reset"])
            return max(reset - self.now(), 0) + 1  # +1 in case the clocks differ slightly
        return 60  # GitHub's advice when neither header is present


def is_rate_limited(response: httpx.Response) -> bool:
    """GitHub uses 403 for both rate limits and permission errors, so check which it is."""
    if response.status_code == 429:
        return True
    return response.status_code == 403 and (
        "retry-after" in response.headers
        or response.headers.get("x-ratelimit-remaining") == "0"
        or "rate limit" in response.text.lower()
    )


def build_query(start: date, end: date) -> str:
    labels = ",".join(f'"{label}"' for label in TYPE_LABELS)  # a comma means OR
    return f"repo:{REPO} is:issue is:closed label:{labels} created:{start}..{end}"


def month_windows(first: date, last: date) -> list[tuple[date, date]]:
    """Split a date range into calendar months. Both ends are inclusive."""
    windows = []
    start = first
    while start <= last:
        next_month = (start.replace(day=1) + timedelta(days=32)).replace(day=1)
        windows.append((start, min(next_month - timedelta(days=1), last)))
        start = next_month
    return windows


def fetch_window(search: GitHubSearch, start: date, end: date) -> list[dict]:
    """Fetch every match in a date window, halving it if it exceeds the search cap."""
    query = build_query(start, end)
    first_page = search.page(query, 1)
    total = first_page["total_count"]

    if total > SEARCH_CAP:
        if start == end:
            raise PullError(f"{start} alone has {total} matches, over the {SEARCH_CAP} cap")
        middle = start + (end - start) // 2
        return fetch_window(search, start, middle) + fetch_window(
            search, middle + timedelta(days=1), end
        )

    items = list(first_page["items"])
    for page in range(2, (total + PAGE_SIZE - 1) // PAGE_SIZE + 1):
        items += search.page(query, page)["items"]

    # Results can shift between pages, which would repeat some issues and skip others.
    found = len({item["number"] for item in items})
    if found != total:
        raise PullError(f"{start}..{end}: expected {total} issues but got {found}. Run it again.")
    return items


def pull_pool(search: GitHubSearch, raw_dir: Path, windows: list[tuple[date, date]]) -> list[dict]:
    """Fetch each window, saving as we go. Windows already on disk are not fetched again."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    pool = []
    for start, end in windows:
        path = raw_dir / f"{start}_{end}.json"
        if path.exists():
            items = json.loads(path.read_text(encoding="utf-8"))
            print(f"{start}..{end}: {len(items)} issues (already saved)", flush=True)
        else:
            items = fetch_window(search, start, end)
            write_atomic(path, json.dumps(items))
            print(f"{start}..{end}: {len(items)} issues", flush=True)
        pool += items
    return pool


# --- Cleaning and sampling --------------------------------------------------


def clean(items: Iterable[dict]) -> list[Issue]:
    """Drop repeats and anything without exactly one type label. Sorted by issue number."""
    issues = {}
    for item in items:
        labels = [label["name"] for label in item["labels"]]
        types = [TYPE_LABELS[label] for label in labels if label in TYPE_LABELS]
        if len(types) != 1:
            continue
        issues[item["number"]] = Issue(
            number=item["number"],
            title=item["title"],
            body=item["body"] or "",  # GitHub sends null for an empty body
            type=types[0],
            labels=labels,
            created_at=item["created_at"],
            closed_at=item["closed_at"],
            url=item["html_url"],
        )
    return [issues[number] for number in sorted(issues)]


def draw_sample(
    pool: list[Issue], size: int, seed: int
) -> tuple[list[Issue], list[Issue], list[Issue]]:
    """Split the pool into (main sample, extra questions, everything else).

    The same pool, size, and seed always give the same split.
    """
    if len(pool) < size:
        raise PullError(f"Need {size} issues but the pool only has {len(pool)}")
    chosen = {issue.number for issue in random.Random(seed).sample(pool, size)}
    main = [issue for issue in pool if issue.number in chosen]
    rest = [issue for issue in pool if issue.number not in chosen]
    extra_questions = [issue for issue in rest if issue.type == "question"]
    unused = [issue for issue in rest if issue.type != "question"]
    return main, extra_questions, unused


# --- Output -----------------------------------------------------------------


def write_atomic(path: Path, text: str) -> None:
    """Write to a temp file, then rename, so a crash can't leave a half-written file."""
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(text, encoding="utf-8", newline="\n")
    temp.replace(path)


def write_jsonl(path: Path, issues: list[Issue]) -> None:
    write_atomic(path, "".join(issue.model_dump_json() + "\n" for issue in issues))


def print_types(name: str, issues: list[Issue]) -> None:
    print(f"\n{name}: {len(issues)} issues")
    for type_name, count in Counter(issue.type for issue in issues).most_common():
        print(f"  {type_name:<16} {count:>5}  {count / len(issues):.1%}")


def print_labels(issues: list[Issue], top: int = 60) -> None:
    """Show other labels, using only issues that will never be scored.

    The area list gets chosen from this, so looking at scored issues would leak the test set.
    """
    counts = Counter(
        label for issue in issues for label in issue.labels if label not in TYPE_LABELS
    )
    print(f"\nTop {top} other labels, from the {len(issues)} issues that won't be scored")
    for label, count in counts.most_common(top):
        print(f"  {label:<40} {count:>5}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Pull vscode issues and draw the eval sample.")
    parser.add_argument("--size", type=int, default=2000, help="issues in the main sample")
    parser.add_argument("--seed", type=int, default=42, help="random seed for the sample")
    args = parser.parse_args()

    load_dotenv(ROOT / ".env")
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    else:
        print("No GITHUB_TOKEN set: this will work, but more slowly.")

    data_dir = ROOT / "data"
    if (data_dir / "dev.jsonl").exists():
        # Rewriting questions_extra.jsonl would mix the tuning questions back into it.
        raise SystemExit("Error: the data is already split. Nothing was changed.")
    try:
        with httpx.Client(headers=headers, timeout=30) as client:
            raw = pull_pool(
                GitHubSearch(client), data_dir / "raw", month_windows(FIRST_DAY, LAST_DAY)
            )
        pool = clean(raw)
        sample, extra_questions, unused = draw_sample(pool, args.size, args.seed)
    except PullError as error:
        raise SystemExit(f"Error: {error}")

    write_jsonl(data_dir / "issues.jsonl", sample)
    write_jsonl(data_dir / "questions_extra.jsonl", extra_questions)

    print(f"\nPulled {len(raw)}, kept {len(pool)} with exactly one type label")
    print_types("Pool", pool)
    print_types("Main sample (data/issues.jsonl)", sample)
    print_types("Extra questions (data/questions_extra.jsonl)", extra_questions)
    print_labels(unused)


if __name__ == "__main__":
    main()
