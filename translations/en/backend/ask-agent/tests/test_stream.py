"""Wiring：Streaming Parsing of Three Protocols（Thinking, Body, Usage, Cache Hit, Reason for Stopping）,Anthropic Cache breakpoint and revert thinking process.HTTP It's fake."""
from __future__ import annotations

import json
import threading

import pytest

from retainpdf_ask_agent_engine import stream as engine


class FakeResponse:
    def __init__(self, lines, status=200, payload=None):
        self.lines = lines
        self.status_code = status
        self.payload = payload or {}
        self.text = json.dumps(self.payload)
        self.encoding = None

    def iter_lines(self, decode_unicode=True):
        yield from self.lines

    def json(self):
        return self.payload

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def sse(*events):
    lines = []
    for name, data in events:
        if name:
            lines.append(f"event: {name}")
        lines.append("data: " + (data if isinstance(data, str) else json.dumps(data)))
        lines.append("")
    return lines


@pytest.fixture
def posts(monkeypatch):
    calls = []
    replies = []

    def fake_post(url, headers=None, json=None, stream=False, timeout=None):
        calls.append({"url": url, "headers": headers, "body": json})
        return replies.pop(0)

    monkeypatch.setattr(engine.requests, "post", fake_post)
    return calls, replies


MESSAGES = [{"role": "system", "content": "Rules"}, {"role": "user", "content": "Question"}]


def run(fn, messages=MESSAGES):
    return list(fn(messages, threading.Event()))


def test_anthropic_thinking_text_usage_and_stop(posts):
    calls, replies = posts
    replies.append(FakeResponse(sse(
        ("message_start", {"type": "message_start", "message": {"usage": {"input_tokens": 20, "cache_read_input_tokens": 900, "cache_creation_input_tokens": 0}}}),
        ("content_block_delta", {"type": "content_block_delta", "delta": {"type": "thinking_delta", "thinking": "Hmm"}}),
        ("content_block_delta", {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "Answer"}}),
        ("message_delta", {"type": "message_delta", "delta": {"stop_reason": "end_turn"}, "usage": {"output_tokens": 42}}),
        ("message_stop", {"type": "message_stop"}),
    )))
    fn = engine.make_stream_fn(model="claude-haiku-5-5", base_url="", api_key="sk-test", protocol="anthropic", thinking="low")
    events = run(fn)
    assert events == [("thought", "Hmm"), ("text", "Answer"), ("stop", "end_turn"),
                      ("usage", {"input_tokens": 920, "cache_read_tokens": 900, "cache_write_tokens": 0, "output_tokens": 42})]
    call = calls[0]
    assert call["url"].startswith("https://api.anthropic.com/v1/messages")
    assert call["body"]["stream"] is True
    # Claude Provide only a summary of the key ideas，To state clearly display=summarized（If you don't write, then omitted，No posts）
    assert call["body"]["thinking"] == {"type": "adaptive", "display": "summarized"}


def test_anthropic_marks_the_previous_answer_for_caching_and_falls_back_on_400(posts):
    calls, replies = posts
    replies.append(FakeResponse([], status=400, payload={"error": {"message": "adaptive thinking not supported"}}))
    replies.append(FakeResponse(sse(("message_delta", {"type": "message_delta", "delta": {"stop_reason": "max_tokens"}, "usage": {"output_tokens": 1}}))))
    history = [*MESSAGES, {"role": "assistant", "content": "Previous responses"}, {"role": "user", "content": "Further inquiry"}]
    fn = engine.make_stream_fn(model="claude-haiku-5-5", base_url="", api_key="sk-test", protocol="anthropic", thinking="high")
    assert ("stop", "max_tokens") in run(fn, history)
    # With display The submission was rejected，Remove display Try again
    assert len(calls) == 2 and calls[0]["body"]["thinking"] == {**calls[1]["body"]["thinking"], "display": "summarized"}
    previous = calls[1]["body"]["messages"][-2]
    assert previous["role"] == "assistant" and previous["content"][-1]["cache_control"] == {"type": "ephemeral"}


@pytest.mark.parametrize(("level", "expected"), [("low", 16384), ("medium", 24576), ("high", 32768), ("xhigh", 49152), ("max", 64000)])
def test_anthropic_higher_efforts_leave_room_for_the_answer(posts, level, expected):
    """max The file was previously fixed 16384，Think about eating everything, answer the empty（2026-11-27 Real device）：Higher gear max_tokens The higher."""
    calls, replies = posts
    replies.append(FakeResponse(sse(("message_delta", {"type": "message_delta", "delta": {"stop_reason": "end_turn"}, "usage": {"output_tokens": 1}}))))
    fn = engine.make_stream_fn(model="claude-haiku-5-5", base_url="", api_key="sk-test", protocol="anthropic", thinking="low")
    list(fn(MESSAGES, threading.Event(), thinking_level=level))
    assert calls[0]["body"]["output_config"] == {"effort": level}
    assert calls[0]["body"]["max_tokens"] == expected


def test_openai_chat_reasoning_content_and_cached_tokens(posts):
    calls, replies = posts
    replies.append(FakeResponse(sse(
        (None, {"choices": [{"delta": {"reasoning_content": "Thinking"}}]}),
        (None, {"choices": [{"delta": {"content": "Reply"}}]}),
        (None, {"choices": [{"delta": {"content": "Answer:"}, "finish_reason": "stop"}]}),
        (None, {"choices": [], "usage": {"prompt_tokens": 300, "completion_tokens": 20, "prompt_tokens_details": {"cached_tokens": 256}}}),
        (None, "[DONE]"),
    )))
    fn = engine.make_stream_fn(model="qwen3.8-flash", base_url="https://dashscope.aliyuncs.com/compatible-mode/v1", api_key="sk-test", protocol="openai")
    events = run(fn)
    assert events[:4] == [("thought", "Thinking"), ("text", "Reply"), ("text", "Answer:"), ("stop", "end_turn")]
    assert events[-1] == ("usage", {"input_tokens": 300, "output_tokens": 20, "cache_read_tokens": 256, "reasoning_tokens": 0})
    body = calls[0]["body"]
    assert body["stream"] is True and body["stream_options"] == {"include_usage": True}
    assert body["messages"][0] == {"role": "system", "content": "Rules"}


def test_openai_responses_summary_and_completed_usage(posts):
    calls, replies = posts
    replies.append(FakeResponse(sse(
        ("response.reasoning_summary_text.delta", {"type": "response.reasoning_summary_text.delta", "delta": "Summary"}),
        ("response.output_text.delta", {"type": "response.output_text.delta", "delta": "Main text"}),
        ("response.completed", {"type": "response.completed", "response": {"usage": {
            "input_tokens": 50, "output_tokens": 10, "input_tokens_details": {"cached_tokens": 32}, "output_tokens_details": {"reasoning_tokens": 4}}}}),
    )))
    fn = engine.make_stream_fn(model="gpt-5.5-mini", base_url="https://api.openai.com/v1", api_key="sk-test", protocol="openai_responses", thinking="low")
    events = run(fn)
    assert events == [("thought", "Summary"), ("text", "Main text"),
                      ("usage", {"input_tokens": 50, "output_tokens": 10, "cache_read_tokens": 32, "reasoning_tokens": 4}),
                      ("stop", "end_turn")]
    assert calls[0]["body"]["reasoning"]["summary"] == "auto" and calls[0]["body"]["stream"] is True


def test_http_errors_and_cancel(posts):
    calls, replies = posts
    replies.append(FakeResponse([], status=401, payload={"error": {"message": "invalid x-api-key"}}))
    fn = engine.make_stream_fn(model="m", base_url="https://api.example.com/v1", api_key="sk-secret-value", protocol="openai")
    with pytest.raises(RuntimeError) as raised:
        run(fn)
    assert "401" in str(raised.value) and "sk-secret-value" not in str(raised.value)
    replies.append(FakeResponse(sse((None, {"choices": [{"delta": {"content": "One"}}]}), (None, {"choices": [{"delta": {"content": "Two"}}]}))))
    cancel = threading.Event()
    events = []
    for event in fn(MESSAGES, cancel):
        events.append(event)
        cancel.set()
    assert events == [("text", "One")]
