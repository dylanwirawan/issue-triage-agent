"""Run the classifier on a set of issues and save every prediction. This spends money.

    python -m scripts.run_classifier pilot      20 dev issues
    python -m scripts.run_classifier dev        500 dev issues + 40 tuning questions
    python -m scripts.run_classifier --final    1,500 test issues + 147 scoring-only questions

Results go to data/runs/<name>/. Run the same command again to resume an interrupted run:
finished issues are not sent again. --final needs committed code and the final prompt, and
each model gets one run.
"""

import argparse
import json
import random
import subprocess
from collections.abc import Callable
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import asdict
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from scripts.pull_issues import ROOT, Issue, write_atomic
from scripts.split_data import read_jsonl
from service import classify as c

DATA_DIR = ROOT / "data"
PILOT_SIZE = 20
PILOT_SEED = 42
WORKERS = 8
CODE_PATHS = ["prompts", "service", "scripts"]
FINAL_PROMPT = "bfc525bf"  # prompt v2, fixed in the test plan in SPEC.md

# Which files each run uses. Each prediction records its file, so scoring can keep them apart.
SOURCES = {
    "pilot": ["dev"],
    "dev": ["dev", "questions_tuning"],
    "final": ["test", "questions_extra"],
}


class RunError(RuntimeError):
    """The run stopped early. What it finished is saved."""


def load_items(run_set: str, data_dir: Path) -> list[tuple[str, Issue]]:
    """The (source file, issue) pairs for a run."""
    items = [
        (source, issue)
        for source in SOURCES[run_set]
        for issue in read_jsonl(data_dir / f"{source}.jsonl")
    ]
    if run_set == "pilot":
        items = random.Random(PILOT_SEED).sample(items, PILOT_SIZE)
    if run_set == "final":
        tuned_on = {
            issue.number
            for source in SOURCES["dev"]
            for issue in read_jsonl(data_dir / f"{source}.jsonl")
        }
        if overlap := tuned_on & {issue.number for _, issue in items}:
            raise RunError(f"{len(overlap)} scored issues were also used for tuning")
    return items


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()


def describe_run(run_set: str, model: str, prompt: str, items: list[tuple[str, Issue]]) -> dict:
    """Everything that must stay the same for a resumed run to count as the same run."""
    data = "".join(issue.model_dump_json() for _, issue in items)
    details = {
        "set": run_set,
        "model": model,
        "effort": c.EFFORT,
        "max_tokens": c.MAX_TOKENS,
        "prompt": c.fingerprint(prompt),
        "data": c.fingerprint(data),
        "issues": len(items),
    }
    if run_set == "final":
        if not details["prompt"].startswith(FINAL_PROMPT):
            raise RunError(f"The final run must use prompt {FINAL_PROMPT}, but the file changed")
        if changes := git("status", "--porcelain", "--", *CODE_PATHS):
            raise RunError(f"Commit these before the final run:\n{changes}")
        details["commit"] = git("rev-parse", "HEAD")
    return details


def run_name(run_set: str, model: str, prompt_id: str) -> str:
    """The run's folder name.

    A final run's name leaves out the prompt, so each model has exactly one final folder.
    """
    if run_set == "final":
        return f"final-{model}"
    return f"{run_set}-{model}-{prompt_id[:8]}"


def open_run(run_dir: Path, details: dict) -> None:
    """Start a run, or check that an existing one is the same run."""
    path = run_dir / "run.json"
    if not path.exists():
        run_dir.mkdir(parents=True, exist_ok=True)
        write_atomic(path, json.dumps(details, indent=2) + "\n")
        return
    saved = json.loads(path.read_text(encoding="utf-8"))
    changed = [key for key in saved | details if saved.get(key) != details.get(key)]
    if changed:
        raise RunError(f"Can't resume {run_dir.name}: these changed: {', '.join(changed)}")


def load_finished(path: Path) -> list[dict]:
    """Read saved predictions. A crash can cut off the last line, so drop it if incomplete."""
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    complete = text[: text.rfind("\n") + 1]
    if complete != text:
        write_atomic(path, complete)
    # Split on "\n" only: splitlines() also splits on characters that can appear inside text.
    return [json.loads(line) for line in complete.split("\n") if line]


def run(
    items: list[tuple[str, Issue]],
    classify_issue: Callable[[Issue], c.Result],
    worst_cost: Callable[[Issue], float],
    path: Path,
    max_cost: float,
    workers: int = WORKERS,
) -> list[dict]:
    """Classify every unfinished issue, saving each result as it arrives.

    A new issue is sent only if the cap still holds when every request in flight costs the
    most it could. On an API error, requests in flight finish and are saved, then it stops.
    """
    records = load_finished(path)
    finished = {record["number"] for record in records}
    todo = [item for item in items if item[1].number not in finished]
    if records:
        print(f"Resuming: {len(records)} done, {len(todo)} to go")
    spent = sum(record["cost"] for record in records)
    stopped: Exception | None = None
    in_flight = {}

    with ThreadPoolExecutor(workers) as pool, path.open("a", encoding="utf-8", newline="\n") as out:
        while in_flight or (todo and not stopped):
            while todo and not stopped and len(in_flight) < workers:
                source, issue = todo[0]
                reserved = sum(cost for _, _, cost in in_flight.values())
                if spent + reserved + worst_cost(issue) > max_cost:
                    if not in_flight:
                        stopped = RunError(f"the ${max_cost:.2f} spending cap was reached")
                    break
                todo.pop(0)
                future = pool.submit(classify_issue, issue)
                in_flight[future] = (source, issue, worst_cost(issue))

            done, _ = wait(in_flight, return_when=FIRST_COMPLETED) if in_flight else ((), ())
            for future in done:
                source, issue, _ = in_flight.pop(future)
                try:
                    result = future.result()
                except anthropic.APIError as error:
                    stopped = stopped or error
                    continue
                record = {"number": issue.number, "source": source, **asdict(result)}
                out.write(json.dumps(record) + "\n")
                out.flush()
                records.append(record)
                spent += result.cost

    if stopped:
        raise RunError(
            f"Stopped after {len(records)} of {len(items)} issues: {stopped}\n"
            "Finished issues are saved. Run the same command again to continue."
        )
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description="Classify a set of issues with Claude.")
    which = parser.add_mutually_exclusive_group(required=True)
    which.add_argument("set", nargs="?", choices=["pilot", "dev"])
    which.add_argument("--final", action="store_true", help="the test run, once per model")
    parser.add_argument("--model", default=c.DEFAULT_MODEL, choices=list(c.PRICES))
    parser.add_argument("--max-cost", type=float, default=1.0, help="spending cap in dollars")
    args = parser.parse_args()
    run_set = "final" if args.final else args.set

    load_dotenv(ROOT / ".env")
    prompt = c.load_prompt()
    try:
        items = load_items(run_set, DATA_DIR)
        details = describe_run(run_set, args.model, prompt, items)
        name = run_name(run_set, args.model, details["prompt"])
        run_dir = DATA_DIR / "runs" / name
        open_run(run_dir, details)
        client = c.make_client()
        records = run(
            items,
            lambda issue: c.classify(client, args.model, prompt, issue.title, issue.body),
            lambda issue: c.most_it_could_cost(args.model, prompt, issue.title, issue.body),
            run_dir / "predictions.jsonl",
            args.max_cost,
        )
    except RunError as error:
        raise SystemExit(f"Error: {error}")
    print(f"Done: {len(records)} issues, ${sum(r['cost'] for r in records):.4f}")
    print(f"Saved to data/runs/{name}. Next: python -m scripts.report_run {name}")


if __name__ == "__main__":
    main()
