"""Cognitive effort（2026-11-26）：`session/new` Report `configOptions`,`session/set_config_option` Change the setting for the next question；Retrieve the corresponding field values based on the switch position table.HTTP It's fake."""
from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import tempfile
import sys
import threading
from http.server import ThreadingHTTPServer

from retainpdf_ask_agent import AskAgent
from retainpdf_ask_agent_engine import stream as engine
from test_entrypoint import FakeModel
from test_entrypoint import _env
from test_stream import FakeResponse
from test_stream import MESSAGES
from test_stream import posts  # noqa: F401 - fixture
from test_stream import sse

THINKING = {"options": [{"value": "off", "name": "off"}, {"value": "on", "name": "on"}], "current": "off"}


def _lines(out: io.StringIO) -> list[dict]:
    return [json.loads(line) for line in out.getvalue().splitlines() if line.strip()]


def _wait(agent: AskAgent) -> None:
    for thread in list(agent._threads):
        thread.join(timeout=5)


def _new(agent: AskAgent) -> dict:
    agent.handle({"jsonrpc": "2.0", "id": 1, "method": "session/new", "params": {"cwd": "/books", "mcpServers": []}})
    return _lines(agent.out)[-1]["result"]


def _set(agent: AskAgent, session: str, value, request_id: int = 2, config_id: str = "thought_level") -> dict:
    agent.handle({"jsonrpc": "2.0", "id": request_id, "method": "session/set_config_option",
                  "params": {"sessionId": session, "configId": config_id, "value": value}})
    return _lines(agent.out)[-1]


def test_session_new_reports_the_thought_level_and_set_config_option_changes_the_next_question() -> None:
    seen: list[dict] = []

    def stream(messages, cancel, **options):
        seen.append(options)
        yield "text", "Answer:"
        yield "stop", "end_turn"

    agent = AskAgent(stream, model="qwen3.8-flash", out=io.StringIO(), thinking=THINKING)
    result = _new(agent)
    session = result["sessionId"]
    assert result["configOptions"] == [{
        "id": "thought_level", "name": "Thinking", "category": "thought_level", "type": "select", "currentValue": "off",
        "options": [{"value": "off", "name": "off"}, {"value": "on", "name": "on"}],
    }]
    # I haven't changed it：Do not spread thinking_level（The depth of thought expressed during handshakes）
    agent.handle({"jsonrpc": "2.0", "id": 3, "method": "session/prompt", "params": {"sessionId": session, "prompt": [{"type": "text", "text": "Question"}]}})
    _wait(agent)
    assert "thinking_level" not in seen[-1]
    assert _lines(agent.out)[-1]["result"]["_meta"]["retainpdf"]["usage"]["thinking_level"] == "off"

    reply = _set(agent, session, "on")
    assert reply["id"] == 2 and reply["result"]["configOptions"][0]["currentValue"] == "on"
    agent.handle({"jsonrpc": "2.0", "id": 4, "method": "session/prompt", "params": {"sessionId": session, "prompt": [{"type": "text", "text": "Ask again"}]}})
    _wait(agent)
    assert seen[-1]["thinking_level"] == "on"
    assert _lines(agent.out)[-1]["result"]["_meta"]["retainpdf"]["usage"]["thinking_level"] == "on"
    # Other conversations are unaffected
    other = _new(agent)
    assert other["configOptions"][0]["currentValue"] == "off"


def test_bad_values_unknown_options_and_sessions_are_acp_errors() -> None:
    agent = AskAgent(lambda messages, cancel, **options: iter(()), out=io.StringIO(), thinking=THINKING)
    session = _new(agent)["sessionId"]
    for value in ("max", "", None, True):
        assert _set(agent, session, value)["error"]["code"] == -32602
    assert _set(agent, session, "on", config_id="model")["error"]["code"] == -32602
    assert _set(agent, "nope", "on")["error"]["code"] == -32002
    # The gear shift does not change, and the transmission remains in the same position
    assert agent.sessions[session].thinking_level is None


def test_config_options_carry_descriptions_and_changes_are_remembered() -> None:
    remembered: list[str] = []
    thinking = {"options": [{"value": "off", "name": "Off", "description": "Direct answer"}, {"value": "on", "name": "On"}],
                "current": "off", "description": "The more deeply you think about it, the more accurate your conclusions will be"}
    agent = AskAgent(lambda messages, cancel, **options: iter(()), out=io.StringIO(), thinking=thinking,
                     remember_thinking=remembered.append)
    result = _new(agent)
    option = result["configOptions"][0]
    assert option["description"] == "The more deeply you think about it, the more accurate your conclusions will be"
    assert option["options"] == [{"value": "off", "name": "Off", "description": "Direct answer"}, {"value": "on", "name": "On"}]
    _set(agent, result["sessionId"], "on")
    _set(agent, result["sessionId"], "bogus", request_id=3)
    assert remembered == ["on"], "only accepted changes are remembered"


def _ask(agent: AskAgent, session: str, request_id: int = 9) -> dict:
    agent.handle({"jsonrpc": "2.0", "id": request_id, "method": "session/prompt",
                  "params": {"sessionId": session, "prompt": [{"type": "text", "text": "Question"}]}})
    _wait(agent)
    return _lines(agent.out)[-1]["result"]["_meta"]["retainpdf"]["usage"]["thinking"]


def test_each_answer_reports_whether_the_model_really_thought() -> None:
    """After answering this question, have you truly considered it?；The gear selection is random, and the user only sees the result without considering the process notice（2026-11-27 Users will "evaluate based on actual use"）."""
    replies: list[list[tuple[str, object]]] = []

    def stream(messages, cancel, **options):
        yield from replies.pop(0)

    guessed = {"options": [{"value": "off", "name": "Off"}, {"value": "on", "name": "On"}], "current": "on",
               "guessed": True, "no_thinking": ["off"]}
    agent = AskAgent(stream, out=io.StringIO(), thinking=guessed)
    session = _new(agent)["sessionId"]
    replies.append([("text", "Answer:"), ("stop", "end_turn")])
    report = _ask(agent, session)
    assert report["level"] == "on" and report["thought"] is False and "notice" in report
    replies.append([("thought", "Think about it"), ("text", "Answer:"), ("stop", "end_turn")])
    assert _ask(agent, session, 10) == {"level": "on", "thought": True}
    # Thinking token Greater than 0Or, think about what might have been missed in the main text（I haven't implemented the analysis feature yet vLLM）I also took some time to think about it
    replies.append([("text", "Answer:"), ("usage", {"output_tokens": 9, "reasoning_tokens": 5}), ("stop", "end_turn")])
    assert _ask(agent, session, 11)["thought"] is True
    replies.append([("text", "<think>Hmm"), ("text", "</think>Answer:"), ("stop", "end_turn")])
    assert _ask(agent, session, 12)["thought"] is True
    # I chose not to think：No reminder；The notification is not sent when the response is cut off
    _set(agent, session, "off", request_id=13)
    replies.append([("text", "Answer:"), ("stop", "end_turn")])
    assert "notice" not in _ask(agent, session, 14)
    _set(agent, session, "on", request_id=15)
    replies.append([("text", "Answer:"), ("stop", "max_tokens")])
    assert "notice" not in _ask(agent, session, 16)
    # The gear selection is not guesswork：No reminder（It's normal not to think at low gear）
    sure = AskAgent(stream, out=io.StringIO(), thinking={**guessed, "guessed": False})
    replies.append([("text", "Answer:"), ("stop", "end_turn")])
    assert _ask(sure, _new(sure)["sessionId"]) == {"level": "on", "thought": False}


def test_models_without_a_level_table_report_nothing() -> None:
    agent = AskAgent(lambda messages, cancel, **options: iter(()), out=io.StringIO(), thinking=None)
    result = _new(agent)
    assert "configOptions" not in result
    assert _set(agent, result["sessionId"], "on")["error"]["code"] == -32602


# ---- Wiring：Gear chart, request body ----

DASHSCOPE = "https://dashscope.aliyuncs.com/compatible-mode/v1"
CHAT_OK = sse((None, {"choices": [{"delta": {"content": "Great"}, "finish_reason": "stop"}]}), (None, "[DONE]"))


def test_engine_options_follow_the_model() -> None:
    # DashScope of Qwen Categorize by thinking budget（2026-11-27），Each English name and a corresponding Chinese description
    qwen = engine.thinking_options(model="qwen3.8-flash", base_url=DASHSCOPE, protocol="openai", thinking="auto")
    assert [(option["value"], option["name"]) for option in qwen["options"]] == [
        ("off", "Off"), ("low", "Low"), ("medium", "Medium"), ("high", "High"), ("max", "Max")]
    assert all(option["description"] for option in qwen["options"])
    assert qwen["current"] == "off" and qwen["guessed"] is False and qwen["no_thinking"] == ["off"]
    assert qwen["description"] == engine.THINKING_DESCRIPTION
    claude = engine.thinking_options(model="claude-haiku-5-5", base_url="", protocol="anthropic", thinking="")
    assert [option["value"] for option in claude["options"]] == ["low", "medium", "high", "xhigh", "max"] and claude["current"] == "low"
    # OpenAI If the form doesn't have a space for an address, please... DeepSeek（Same as the request to Zhang Wei）
    deepseek = engine.thinking_options(model="deepseek-chat", base_url="", protocol="openai", thinking="high")
    assert deepseek["current"] == "on"
    gpt = engine.thinking_options(model="gpt-5-mini", base_url="https://api.openai.com/v1", protocol="openai_responses", thinking="off")
    assert [option["value"] for option in gpt["options"]] == ["minimal", "low", "medium", "high"] and gpt["current"] == "minimal"
    # Unidentified model（2026-11-27 Start）：OpenAI Chat、No api.openai.com power switch for general use；api.openai.com Deduction from above gpt-4o Still not reporting
    mystery = engine.thinking_options(model="mystery", base_url="https://llm.example.com/v1", protocol="openai", thinking="")
    assert [(option["value"], option["name"]) for option in mystery["options"]] == [("off", "Off"), ("on", "On")]
    assert mystery["current"] == "on" and mystery["guessed"] is True and mystery["description"] == engine.GUESSED_DESCRIPTION
    assert engine.thinking_options(model="gpt-4o", base_url="https://api.openai.com/v1", protocol="openai", thinking="") is None


def test_generic_switch_falls_back_on_400(posts) -> None:  # noqa: F811
    """Please send the following几种 versions of the "general switch" together；Service return 400 Let's try sending a few fewer items first."""
    calls, replies = posts
    fn = engine.make_stream_fn(model="mystery", base_url="https://llm.example.com/v1", api_key="sk-test", protocol="openai", thinking="")
    replies.append(FakeResponse([], status=400, payload={"error": {"message": "unknown parameter: reasoning_effort"}}))
    replies.append(FakeResponse(CHAT_OK))
    list(fn(MESSAGES, threading.Event(), thinking_level="off"))
    assert calls[-2]["body"]["reasoning_effort"] == "none"
    assert "reasoning_effort" not in calls[-1]["body"]
    assert calls[-1]["body"]["chat_template_kwargs"] == {"enable_thinking": False, "thinking": False}


def test_qwen_level_changes_the_request_body(posts) -> None:  # noqa: F811
    calls, replies = posts
    fn = engine.make_stream_fn(model="qwen3.8-flash", base_url=DASHSCOPE, api_key="sk-test", protocol="openai", thinking="auto")
    replies.append(FakeResponse(CHAT_OK))
    list(fn(MESSAGES, threading.Event()))
    assert calls[-1]["body"]["enable_thinking"] is False
    replies.append(FakeResponse(CHAT_OK))
    list(fn(MESSAGES, threading.Event(), thinking_level="low"))
    assert calls[-1]["body"]["enable_thinking"] is True and calls[-1]["body"]["thinking_budget"] == 2048


def test_remembered_level_is_what_the_first_question_sends(posts) -> None:  # noqa: F811
    calls, replies = posts
    fn = engine.make_stream_fn(model="qwen3.8-flash", base_url=DASHSCOPE, api_key="sk-test", protocol="openai", thinking="auto",
                               remembered="medium")
    replies.append(FakeResponse(CHAT_OK))
    list(fn(MESSAGES, threading.Event()))
    assert calls[-1]["body"]["thinking_budget"] == 8192
    # The "记的档" model does not have：As instructed, set up the device（auto Regarding qwen3.8-flash It's about the relationship）
    stale = engine.make_stream_fn(model="qwen3.8-flash", base_url=DASHSCOPE, api_key="sk-test", protocol="openai", thinking="auto",
                                  remembered="xhigh")
    replies.append(FakeResponse(CHAT_OK))
    list(stale(MESSAGES, threading.Event()))
    assert calls[-1]["body"]["enable_thinking"] is False


def test_remembered_level_wins_when_the_model_still_has_it() -> None:
    """Remember the last one you chose（2026-11-27 User-defined）：Use it within this gear range，None（I've switched to a different model）Based on the set thinking depth."""
    kwargs = {"model": "qwen3.8-flash", "base_url": DASHSCOPE, "protocol": "openai", "thinking": "auto"}
    assert engine.thinking_options(**kwargs, remembered="high")["current"] == "high"
    assert engine.thinking_options(**kwargs, remembered="xhigh")["current"] == "off"
    assert engine.thinking_options(**kwargs, remembered="")["current"] == "off"


def test_claude_level_changes_effort_and_falls_back_on_400(posts) -> None:  # noqa: F811
    calls, replies = posts
    fn = engine.make_stream_fn(model="claude-haiku-5-5", base_url="", api_key="sk-test", protocol="anthropic", thinking="auto")
    replies.append(FakeResponse(sse(("message_delta", {"type": "message_delta", "delta": {"stop_reason": "end_turn"}, "usage": {"output_tokens": 1}}))))
    list(fn(MESSAGES, threading.Event(), thinking_level="xhigh"))
    assert calls[-1]["body"]["output_config"] == {"effort": "xhigh"}
    assert calls[-1]["body"]["thinking"] == {"type": "adaptive", "display": "summarized"}
    replies.append(FakeResponse(sse(("message_delta", {"type": "message_delta", "delta": {"stop_reason": "end_turn"}, "usage": {"output_tokens": 1}}))))
    list(fn(MESSAGES, threading.Event()))
    assert calls[-1]["body"]["output_config"] == {"effort": "low"}


def test_openai_levels_fall_back_when_the_provider_refuses(posts) -> None:  # noqa: F811
    """Chat,Responses Previously, I only shared the first type of thinking style；Now and Anthropic Same，400 Let's try a different approach，Finally, entries without a "thought" field."""
    calls, replies = posts
    fn = engine.make_stream_fn(model="glm-5.3-flash", base_url="https://open.bigmodel.cn/api/paas/v4", api_key="sk-test", protocol="openai")
    replies.extend([FakeResponse([], status=400, payload={"error": {"message": "This model always thinks，Does not support turning off thinking"}}), FakeResponse(CHAT_OK)])
    assert ("text", "Great") in list(fn(MESSAGES, threading.Event(), thinking_level="off"))
    assert calls[-2]["body"]["thinking"] == {"type": "disabled"} and calls[-1]["body"]["reasoning_effort"] == "low"
    responses = engine.make_stream_fn(model="gpt-5-mini", base_url="https://api.openai.com/v1", api_key="sk-test", protocol="openai_responses")
    done = sse(("response.completed", {"type": "response.completed", "response": {"usage": {}}}))
    replies.append(FakeResponse(done))
    list(responses(MESSAGES, threading.Event(), thinking_level="minimal"))
    assert calls[-1]["body"]["reasoning"] == {"effort": "minimal", "summary": "auto"}


def test_set_config_option_end_to_end_over_stdio() -> None:
    """Really `python -m retainpdf_ask_agent`：GPT-5 Report minimal…high，Change to high The request body for the next question reasoning_effort=high."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeModel)
    server.bodies = []  # type: ignore[attr-defined]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = _env(f"http://127.0.0.1:{server.server_address[1]}/v1")
    choice_dir = tempfile.mkdtemp(prefix="ask-thinking-")
    choice_file = os.path.join(choice_dir, "ask", "thinking-levels.json")
    env.update({"RETAIN_ASK_MODEL": "gpt-5-mini", "RETAIN_ASK_THINKING": "auto", "RETAIN_ASK_THINKING_FILE": choice_file})
    try:
        process = subprocess.Popen([sys.executable, "-m", "retainpdf_ask_agent"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True, encoding="utf-8", env=env)

        def call(message: dict) -> dict:
            process.stdin.write(json.dumps(message) + "\n")
            process.stdin.flush()
            while True:
                line = json.loads(process.stdout.readline())
                if line.get("id") == message["id"]:
                    return line

        new = call({"jsonrpc": "2.0", "id": 1, "method": "session/new", "params": {}})["result"]
        option = new["configOptions"][0]
        assert [item["value"] for item in option["options"]] == ["minimal", "low", "medium", "high"] and option["currentValue"] == "medium"
        prompt = {"jsonrpc": "2.0", "method": "session/prompt", "params": {"sessionId": new["sessionId"], "prompt": [{"type": "text", "text": "Hi"}]}}
        call({**prompt, "id": 2})
        changed = call({"jsonrpc": "2.0", "id": 3, "method": "session/set_config_option",
                        "params": {"sessionId": new["sessionId"], "configId": "thought_level", "value": "high"}})
        assert changed["result"]["configOptions"][0]["currentValue"] == "high"
        call({**prompt, "id": 4})
        process.stdin.close()
        process.wait(timeout=30)
    finally:
        server.shutdown()
    first, second = server.bodies  # type: ignore[attr-defined]
    # Shaking hands is auto：Question 1, without the "thinking" field（Default service provider medium）；Change to high Also, please add
    assert "reasoning_effort" not in first and second["reasoning_effort"] == "high"
    # Remember：Start a new process（Next time, open the question window），The default is high
    with open(choice_file, encoding="utf-8") as file:
        assert list(json.load(file)["levels"].values()) == ["high"]
    again = subprocess.run([sys.executable, "-m", "retainpdf_ask_agent"], input=json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": "session/new", "params": {}}) + "\n", capture_output=True, text=True,
        encoding="utf-8", env=env, timeout=30)
    reply = json.loads(again.stdout.splitlines()[0])
    assert reply["result"]["configOptions"][0]["currentValue"] == "high"
    shutil.rmtree(choice_dir, ignore_errors=True)
