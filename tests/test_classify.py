"""Tests for the classifier. The real SDK talks to a fake API, so nothing is billed."""

import json

import anthropic
import httpx2
import pytest

from service import classify as c

GOOD = '{"type": "bug", "area": "chat"}'


def reply(text=GOOD, stop_reason="end_turn", input_tokens=1000, output_tokens=100):
    return httpx2.Response(
        200,
        json={
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": "claude-haiku-5-5",
            "content": [
                {"type": "thinking", "thinking": "", "signature": "s"},
                {"type": "text", "text": text},
            ],
            "stop_reason": stop_reason,
            "stop_sequence": None,
            "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens},
        },
    )


def error(status):
    return httpx2.Response(status, json={"type": "error", "error": {"type": "x", "message": "no"}})


@pytest.fixture
def fake_api(monkeypatch):
    """Returns a function that classifies one issue against a list of replies."""
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    requests = []

    def classify(*replies, title="Title", body="Body", retries=8):
        queue = list(replies)

        def handler(request):
            requests.append(json.loads(request.content))
            response = queue.pop(0)
            if isinstance(response, Exception):
                raise response
            return response

        client = anthropic.Anthropic(
            api_key="test",
            max_retries=retries,
            http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handler)),
        )
        return c.classify(client, "claude-haiku-5-5", "PROMPT", title, body)

    classify.requests = requests
    return classify


def test_good_answer_is_returned_with_its_usage(fake_api):
    result = fake_api(reply())
    assert (result.type, result.area, result.problems) == ("bug", "chat", [])
    assert (result.input_tokens, result.output_tokens) == (1000, 100)
    assert result.cost == pytest.approx(1000 * 0.10 / 1e6 + 100 * 0.50 / 1e6)


def test_request_has_the_title_and_full_body_and_allows_only_known_labels(fake_api):
    body = "long " * 10_000
    fake_api(reply(), title="It broke", body=body)
    request = fake_api.requests[0]
    content = request["messages"][0]["content"]
    assert "It broke" in content and body in content
    assert request["system"] == "PROMPT"
    properties = request["output_config"]["format"]["schema"]["properties"]
    assert properties["type"]["enum"] == list(c.TYPES)
    assert properties["area"]["enum"] == list(c.AREAS)


@pytest.mark.parametrize(
    "bad, problem",
    [
        (reply(stop_reason="refusal"), "refusal"),
        (reply(stop_reason="max_tokens"), "max_tokens"),
        (reply(text="not json"), "invalid JSON"),
        (reply(text='{"type": "docs", "area": "chat"}'), "unknown label"),
        (reply(text="[]"), "unknown label"),
    ],
)
def test_unusable_answer_is_retried_once_and_both_calls_are_paid_for(fake_api, bad, problem):
    result = fake_api(bad, reply())
    assert (result.type, result.problems) == ("bug", [problem])
    assert result.input_tokens == 2000


def test_two_unusable_answers_give_no_prediction(fake_api):
    result = fake_api(reply(text="no"), reply(stop_reason="refusal"))
    assert (result.type, result.area) == (None, None)
    assert result.problems == ["invalid JSON", "refusal"]


def test_network_and_rate_limit_errors_are_retried_and_not_counted_as_answers(fake_api):
    result = fake_api(error(429), httpx2.ConnectError("offline"), error(529), reply())
    assert (result.type, result.problems) == ("bug", [])


def test_errors_that_persist_are_raised_instead_of_scored(fake_api):
    with pytest.raises(anthropic.RateLimitError):
        fake_api(error(429), error(429), error(429), retries=2)


def test_worst_case_cost_is_above_the_real_cost():
    worst = c.most_it_could_cost("claude-haiku-5-5", "p" * 4000, "title", "b" * 2000)
    assert worst > c.MAX_ANSWERS * c.cost_of("claude-haiku-5-5", 2000, c.MAX_TOKENS)
