"""Classify one GitHub issue with Claude: one type and one area, from its title and body only."""

import hashlib
import json
import time
from dataclasses import dataclass
from pathlib import Path

import anthropic

from service.labels import AREAS, TYPES

PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "classify.md"

DEFAULT_MODEL = "claude-sonnet-5-6"  # chosen on dev, see DECISIONS.md
EFFORT = "low"
MAX_TOKENS = 2048  # leaves room for thinking, which counts toward this limit
MAX_ANSWERS = 2  # one retry when the answer is refused or invalid

# Dollars per million tokens (input, output), from Anthropic's pricing page on 2026-12-24.
# The Haiku price is for prompts of up to 100,000 tokens. GitHub caps issue bodies well below that.
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-6": (2.00, 10.00),
}

# The API holds the model to this schema, so it can't invent a label.
OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "type": {"type": "string", "enum": list(TYPES)},
        "area": {"type": "string", "enum": list(AREAS)},
    },
    "required": ["type", "area"],
    "additionalProperties": False,
}


@dataclass
class Result:
    """One issue's prediction, plus everything we need to log about the call."""

    type: str | None  # None means there was no usable answer
    area: str | None
    problems: list[str]  # why each unusable answer was rejected
    model: str
    input_tokens: int
    output_tokens: int
    cost: float
    latency: float  # seconds, including any retries


def load_prompt() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


def fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def make_client() -> anthropic.Anthropic:
    """The SDK retries network errors, rate limits, and server errors with growing waits."""
    return anthropic.Anthropic(max_retries=8, timeout=60)


def cost_of(model: str, input_tokens: int, output_tokens: int) -> float:
    input_price, output_price = PRICES[model]
    return (input_tokens * input_price + output_tokens * output_price) / 1_000_000


def format_issue(title: str, body: str) -> str:
    return f"<issue>\n<title>{title}</title>\n<body>\n{body}\n</body>\n</issue>"


def most_it_could_cost(model: str, prompt: str, title: str, body: str) -> float:
    """An upper bound for one issue, used to stay under the spending cap.

    A token is at least one byte, so the byte count can't be lower than the token count.
    The 2,000 covers the schema and message formatting.
    """
    input_bound = len((prompt + format_issue(title, body)).encode("utf-8")) + 2000
    return MAX_ANSWERS * cost_of(model, input_bound, MAX_TOKENS)


def read_answer(response) -> tuple[dict | None, str]:
    """The answer, or None and the reason it can't be used."""
    if response.stop_reason != "end_turn":
        return None, response.stop_reason
    # Thinking blocks can come first, so pick the text block by type, not position.
    text = next((b.text for b in reversed(response.content) if b.type == "text"), "")
    try:
        answer = json.loads(text)
    except json.JSONDecodeError:
        return None, "invalid JSON"
    if (
        not isinstance(answer, dict)
        or answer.get("type") not in TYPES
        or answer.get("area") not in AREAS
    ):
        return None, "unknown label"
    return answer, ""


def classify(client, model: str, prompt: str, title: str, body: str) -> Result:
    """Classify one issue.

    A refused or invalid answer gets one retry, then comes back with no prediction.
    API errors that outlast the SDK's retries are raised, so they never look like wrong answers.
    """
    input_tokens = output_tokens = 0
    problems = []
    answer = None
    start = time.perf_counter()
    while answer is None and len(problems) < MAX_ANSWERS:
        response = client.messages.create(
            model=model,
            max_tokens=MAX_TOKENS,
            system=prompt,
            messages=[{"role": "user", "content": format_issue(title, body)}],
            output_config={
                "effort": EFFORT,
                "format": {"type": "json_schema", "schema": OUTPUT_SCHEMA},
            },
        )
        input_tokens += response.usage.input_tokens
        output_tokens += response.usage.output_tokens
        answer, problem = read_answer(response)
        if answer is None:
            problems.append(problem)

    return Result(
        type=answer["type"] if answer else None,
        area=answer["area"] if answer else None,
        problems=problems,
        model=response.model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cost=cost_of(model, input_tokens, output_tokens),
        latency=time.perf_counter() - start,
    )
