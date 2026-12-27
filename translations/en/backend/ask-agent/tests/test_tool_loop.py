"""Troubleshooting tools (within one question)：Running tools, send ACP Tool card, results to follow, maximum number of rounds, tool error, stop. The model and the tool are both fake."""
from __future__ import annotations

import io
import json
import threading

from retainpdf_ask_agent import AskAgent
from retainpdf_ask_agent.server import MAX_TOOL_CALLS_PER_ROUND
from retainpdf_ask_agent.server import MAX_TOOL_ROUNDS
from retainpdf_ask_agent.tools import BookTools
from retainpdf_ask_agent.tools import ToolResult


class FakeTools:
    def __init__(self, run=None):
        self.calls = []
        self._run = run

    def specs(self):
        return [{"name": "read_page", "description": "Read one page", "parameters": {"type": "object", "properties": {}}}]

    def describe(self, name, arguments):
        return f"Read chapter 1 {arguments.get('page')} Page", "read"

    def run(self, name, arguments):
        self.calls.append((name, arguments))
        if self._run:
            return self._run(name, arguments)
        return ToolResult(text=f"No. 1 {arguments.get('page')} Content of the page", images=[("image/jpeg", "QUJD")], summary="3 Block")


def _lines(out: io.StringIO) -> list[dict]:
    return [json.loads(line) for line in out.getvalue().splitlines() if line.strip()]


def _updates(out: io.StringIO) -> list[dict]:
    return [line["params"]["update"] for line in _lines(out) if line.get("method") == "session/update"]


def _run(stream_fn, tools, text="Question"):
    out = io.StringIO()
    agent = AskAgent(stream_fn, model="m", context_size=1000, out=out, tools=tools)
    agent.handle({"jsonrpc": "2.0", "id": 1, "method": "session/new", "params": {"cwd": "/books", "mcpServers": []}})
    session = next(iter(agent.sessions))
    agent.handle({"jsonrpc": "2.0", "id": 2, "method": "session/prompt",
                  "params": {"sessionId": session, "prompt": [{"type": "text", "text": text}]}})
    return agent, session, out


def _wait(agent: AskAgent) -> None:
    for thread in list(agent._threads):
        thread.join(timeout=5)


def test_tool_round_runs_the_tool_and_asks_again_with_the_result() -> None:
    requests = []

    def stream(messages, cancel, **options):
        requests.append((list(messages), options))
        if len(requests) == 1:
            yield "thought", "Read chapter 1 5 Page"
            yield "text", "I'll read it first."
            yield "tool_call", {"id": "t1", "name": "read_page", "arguments": {"page": 5}}
            yield "native", {"protocol": "fake", "blocks": ["Signature"]}
            yield "usage", {"input_tokens": 100, "output_tokens": 20, "cache_write_tokens": 90}
        else:
            yield "text", "No. 1 5 The page is about the Hamiltonian（No. 1 5 Page）."
            yield "usage", {"input_tokens": 300, "output_tokens": 40, "cache_read_tokens": 90}
            yield "stop", "end_turn"

    tools = FakeTools()
    agent, session, out = _run(stream, tools, "No. 1 5 What did the page talk about?")
    _wait(agent)
    assert tools.calls == [("read_page", {"page": 5})]
    first_messages, first_options = requests[0]
    assert first_options["tool_choice"] == "auto" and first_options["tools"][0]["name"] == "read_page"
    assert "Once you've checked the results, please provide your answer" in first_messages[0]["content"]  # When a tool is available, the system prompt should include the tool
    second = requests[1][0]
    assert second[-2] == {"role": "assistant", "content": "I'll read it first.", "tool_calls": [{"id": "t1", "name": "read_page", "arguments": {"page": 5}}],
                          "native": {"protocol": "fake", "blocks": ["Signature"]}}
    assert second[-1] == {"role": "tool", "tool_call_id": "t1", "name": "read_page", "content": "No. 1 5 Content of the page",
                          "images": [{"mime_type": "image/jpeg", "data": "QUJD"}], "is_error": False}
    updates = _updates(out)
    assert [update["sessionUpdate"] for update in updates] == [
        "agent_thought_chunk", "agent_message_chunk", "agent_message_chunk", "tool_call", "tool_call_update",
        "agent_message_chunk", "usage_update"]
    assert updates[3] == {"sessionUpdate": "tool_call", "toolCallId": "t1", "title": "Read chapter 1 5 Page", "kind": "read",
                          "status": "in_progress", "rawInput": {"page": 5}}
    assert updates[4]["status"] == "completed"
    assert updates[4]["content"] == [{"type": "content", "content": {"type": "text", "text": "3 Block"}}]
    usage = updates[-1]
    # used This is the last round of context；_meta This refers to the sum of the scores in each round
    assert usage["used"] == 340
    meta = usage["_meta"]["retainpdf"]["usage"]
    assert (meta["input_tokens"], meta["output_tokens"], meta["cache_read_tokens"], meta["cache_write_tokens"]) == (400, 60, 90, 90)
    assert (meta["rounds"], meta["tool_calls"]) == (2, 1)
    assert _lines(out)[-1]["result"]["stopReason"] == "end_turn"
    # The only thing that makes it to the next question is the question and the entire answer
    assert agent.sessions[session].history == [
        {"role": "user", "content": "No. 1 5 What did the page talk about?"},
        {"role": "assistant", "content": "I'll read it first.\n\nNo. 1 5 The page is about the Hamiltonian（No. 1 5 Page）."},
    ]


def test_tool_rounds_are_capped_then_the_model_must_answer() -> None:
    choices = []

    def stream(messages, cancel, **options):
        choices.append(options["tool_choice"])
        if options["tool_choice"] == "none":
            yield "text", "As read in the answer"
            return
        yield "tool_call", {"id": f"t{len(choices)}", "name": "read_page", "arguments": {"page": len(choices)}}

    tools = FakeTools()
    agent, _, out = _run(stream, tools, "What is the book about?")
    _wait(agent)
    assert choices == ["auto"] * MAX_TOOL_ROUNDS + ["none"]
    assert len(tools.calls) == MAX_TOOL_ROUNDS
    assert _lines(out)[-1]["result"]["stopReason"] == "end_turn"


def test_tool_errors_and_bad_arguments_go_back_to_the_model() -> None:
    seen = []

    def stream(messages, cancel, **options):
        seen.append(messages)
        if len(seen) == 1:
            yield "tool_call", {"id": "a", "name": "read_page", "arguments": {"page": 99}}
            yield "tool_call", {"id": "b", "name": "read_page", "arguments": "{not json"}
        else:
            yield "text", "There is no item number 99 Page"

    def run(name, arguments):
        raise RuntimeError("backend exploded")

    agent, _, out = _run(stream, FakeTools(run), "No. 1 99 Page")
    _wait(agent)
    results = [message for message in seen[1] if message["role"] == "tool"]
    assert results[0]["is_error"] and "backend exploded" in results[0]["content"]
    assert results[1]["is_error"] and "The parameters are not a JSON Object" in results[1]["content"]
    assert [u["status"] for u in _updates(out) if u["sessionUpdate"] == "tool_call_update"] == ["failed", "failed"]
    # Not JSON-RPC Error：Answer as usual
    assert _lines(out)[-1]["result"]["stopReason"] == "end_turn"


def test_cancel_while_a_tool_runs_stops_without_waiting_for_it() -> None:
    started = threading.Event()
    release = threading.Event()
    rounds = []

    def stream(messages, cancel, **options):
        rounds.append(1)
        yield "tool_call", {"id": "slow", "name": "read_page", "arguments": {"page": 1}}

    def run(name, arguments):
        started.set()
        release.wait(10)
        return ToolResult(text="Delayed results")

    agent, session, out = _run(stream, FakeTools(run))
    assert started.wait(5)
    agent.handle({"jsonrpc": "2.0", "method": "session/cancel", "params": {"sessionId": session}})
    _wait(agent)
    release.set()
    assert _lines(out)[-1]["result"]["stopReason"] == "cancelled" and rounds == [1]
    last = _updates(out)[-1]
    assert last["sessionUpdate"] == "tool_call_update" and last["status"] == "failed"


def test_without_tools_the_stream_gets_no_tool_options() -> None:
    def stream(messages, cancel, **options):
        assert options == {}
        assert "read_page" not in messages[0]["content"]
        yield "text", "Great"

    agent, _, out = _run(stream, None)
    _wait(agent)
    assert _lines(out)[-1]["result"]["stopReason"] == "end_turn"


# Strict rules：The model doesn't provide tools if there are errors with the text ---------------------------------------------------

REGIONS = [
    {"item_id": "p002-b0000", "source": {"page": 2, "text": "1 Operators"}, "translated": {"page": 2, "text": "1 Operator"},
     "sub_type": "heading", "heading_level": 1},
    {"item_id": "p002-b0001", "source": {"page": 2, "text": "The Hamiltonian operator is Hermitian."},
     "translated": {"page": 2, "text": "The Hamiltonian operator is Hermitian."}, "sub_type": "body"},
    {"item_id": "p002-b0002", "source": {"page": 2, "text": "It has real eigenvalues."}, "translated": {"page": 2, "text": "Its eigenvalues are real numbers."},
     "sub_type": "body"},
    {"item_id": "p005-b0000", "source": {"page": 5, "text": "Last words."}, "translated": {"page": 5, "text": "Conclusion."}, "sub_type": "body"},
]


def _book():
    body = json.dumps({"data": {"items": REGIONS}}).encode()
    return BookTools(job_id="job-1", http_get=lambda path, timeout: (200, "application/json", body))


def _ask(agent, session, request_id, *texts):
    agent.handle({"jsonrpc": "2.0", "id": request_id, "method": "session/prompt",
                  "params": {"sessionId": session, "prompt": [{"type": "text", "text": text} for text in texts]}})
    _wait(agent)


def _tool_names(options):
    return [tool["name"] for tool in options.get("tools") or []]


ANCHOR = "I am reading a book，No. 1 2 Page（Translation Column）.\n\nThe original text in this section：\nThe Hamiltonian operator is Hermitian.\n\n（RetainPDF Task job-1，Block p002-b0001，No. 1 2 Page）"


def test_tools_are_always_offered_and_the_material_comes_first() -> None:
    seen = []

    def stream(messages, cancel, **options):
        seen.append((messages, options))
        yield "text", "Answer:"

    out = io.StringIO()
    agent = AskAgent(stream, model="m", context_size=1000, out=out, tools=_book())
    agent.handle({"jsonrpc": "2.0", "id": 1, "method": "session/new", "params": {}})
    session = next(iter(agent.sessions))
    # Questions about text：All the tools are provided（Use the model to determine），The material refers to the specific section and the blocks immediately before and after it on the same page，Place the user's first message at the very beginning
    _ask(agent, session, 2, ANCHOR, "Is this translation correct?？")
    messages, options = seen[-1]
    assert _tool_names(options) == ["read_pages", "search_book", "view_page"] and options["tool_choice"] == "auto"
    assert "Once you've checked the results, please provide your answer" in messages[0]["content"] and messages[1]["content"].startswith("The number of books currently being read by users is: 5 Page")
    material = messages[-1]["content"][0]["text"]
    assert material.startswith("[RetainPDF Background taken from the book") and "The current week：1 Operators" in material and "Its eigenvalues are real numbers." in material
    assert messages[-1]["content"][1]["text"] == ANCHOR
    usage = [json.loads(line) for line in out.getvalue().splitlines() if '"id":2' in line][0]["result"]["_meta"]["retainpdf"]["usage"]
    assert usage["context"]["kind"] == "background" and usage["context"]["item_id"] == "p002-b0001" and usage["tool_calls"] == 0
    # The prompt is still used to provide the tool
    _ask(agent, session, 3, "How else is this word used in the book?？")
    assert _tool_names(seen[-1][1]) == ["read_pages", "search_book", "view_page"]

    # Blank：The same set of tools；The material refers to the page that was asked about
    agent.handle({"jsonrpc": "2.0", "id": 4, "method": "session/new", "params": {}})
    other = [key for key in agent.sessions if key != session][0]
    _ask(agent, other, 5, "No. 1 5 What did the page talk about?？")
    messages, options = seen[-1]
    assert _tool_names(options) == ["read_pages", "search_book", "view_page"]
    assert "No. 1 5 Page（The problem mentions）" in messages[-1]["content"][0]["text"]


def test_too_many_calls_in_one_round_are_refused_not_run() -> None:
    seen = []

    def stream(messages, cancel, **options):
        seen.append(options["tool_choice"])
        if len(seen) == 1:
            for index in range(MAX_TOOL_CALLS_PER_ROUND + 1):
                yield "tool_call", {"id": f"s{index}", "name": "search_book", "arguments": {"query": "Hermitian"}}
        else:
            yield "text", "No. 1 2 The page states that it is tedious."

    out = io.StringIO()
    agent = AskAgent(stream, model="m", context_size=1000, out=out, tools=_book())
    agent.handle({"jsonrpc": "2.0", "id": 1, "method": "session/new", "params": {}})
    _ask(agent, next(iter(agent.sessions)), 2, "Where does the book mention Ermi?？")
    lines = [json.loads(line) for line in out.getvalue().splitlines() if line.strip()]
    cards = [line["params"]["update"] for line in lines if line.get("method") == "session/update"
             and line["params"]["update"]["sessionUpdate"] == "tool_call_update"]
    assert [card["status"] for card in cards] == ["completed"] * MAX_TOOL_CALLS_PER_ROUND + ["failed"]
    assert lines[-1]["result"]["_meta"]["retainpdf"]["usage"]["tool_calls"] == MAX_TOOL_CALLS_PER_ROUND
