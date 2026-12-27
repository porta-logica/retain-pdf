"""`summarize`：Compress main dialogue and secondary dialogue conclusion cards（2026-11-26 Phase 2）. The core uses fake stream_fn；The entry process initiates a child process to connect to the local emulated service."""
from __future__ import annotations

import json
import subprocess
import sys
import threading
from http.server import ThreadingHTTPServer

import pytest

from retainpdf_ask_agent.summarize import MAX_INPUT_CHARS
from retainpdf_ask_agent.summarize import SummarizeError
from retainpdf_ask_agent.summarize import summarize
from retainpdf_ask_agent.summarize import transcript

from test_entrypoint import FakeModel
from test_entrypoint import _env


def _messages():
    return [
        {"seq": 1, "role": "user", "text": "What does this operator mean?？", "document_title": "Quantum chemistry", "page": 12},
        {"seq": 2, "role": "assistant", "text": "Yes Fock Operators.", "document_title": "Quantum chemistry", "page": 12},
        {"seq": 3, "role": "side_summary", "text": "Side conversation：Fock The operator represents an average field approximation."},
    ]


def test_the_transcript_marks_where_each_message_comes_from():
    text = transcript("We have previously discussed the wave function.", _messages())
    assert text.startswith("[Previous summary]\nWe have previously discussed the wave function.")
    assert "User（《Quantum Chemistry》, Volume [Number] 12 Page）：What does this operator mean?？" in text
    assert "AI（《Quantum Chemistry》, Volume [Number] 12 Page）：Yes Fock Operators." in text
    assert "（Conclusion of the side conversation）：Side conversation：Fock The operator represents an average field approximation." in text
    long = transcript(None, [{"role": "user", "text": "Character" * (MAX_INPUT_CHARS + 100)}])
    assert long.startswith("[Conversation]\n……（Earlier parts omitted）") and len(long) < MAX_INPUT_CHARS + 50


def test_a_compaction_asks_the_model_with_the_compaction_prompt():
    seen = {}

    def stream_fn(messages, cancel):
        seen["messages"] = messages
        yield "thought", "Think about it"
        yield "text", "User asked: Fock Operator"
        yield "text", "（《Quantum Chemistry》, Volume [Number] 12 Page）."
        yield "usage", {"input_tokens": 50, "output_tokens": 9}
        yield "stop", "end_turn"

    result = summarize({"kind": "compaction", "previous_summary": "Old summary", "messages": _messages(), "max_chars": 500}, stream_fn)
    assert result == {"summary": "User asked: Fock Operator（《Quantum Chemistry》, Volume [Number] 12 Page）.", "usage": {"input_tokens": 50, "output_tokens": 9}}
    system, user = seen["messages"]
    assert system["role"] == "system" and "Compressed summary" in system["content"] and "500 Character" in system["content"]
    assert "Old summary" in user["content"][0]["text"]


def test_a_side_card_uses_the_side_prompt_and_bad_requests_are_refused():
    seen = {}

    def stream_fn(messages, cancel):
        seen["system"] = messages[0]["content"]
        yield "text", "Conclusion：It's the average field."

    assert summarize({"kind": "side", "messages": _messages()}, stream_fn)["summary"] == "Conclusion：It's the average field."
    assert "Conclusion Card" in seen["system"]
    for bad in ({"kind": "x", "messages": _messages()}, {"kind": "side", "messages": []}, {"kind": "side", "messages": _messages(), "max_chars": 5}):
        with pytest.raises(SummarizeError):
            summarize(bad, stream_fn)
    with pytest.raises(SummarizeError):
        summarize({"kind": "side", "messages": _messages()}, lambda messages, cancel: iter([("text", "  ")]))


def test_the_summarize_subcommand_end_to_end():
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeModel)
    server.bodies = []  # type: ignore[attr-defined]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        env = _env(f"http://127.0.0.1:{server.server_address[1]}/v1")
        request = {"kind": "side", "messages": _messages()}
        done = subprocess.run([sys.executable, "-m", "retainpdf_ask_agent", "summarize"], input=json.dumps(request), capture_output=True,
                              text=True, encoding="utf-8", env=env, timeout=60)
        assert done.returncode == 0, done.stderr
        result = json.loads(done.stdout)
        assert result["summary"] == "Hello" and result["usage"]
        # Pass to the model：The system prompt is the one found on the secondary dialogue card，The user's statement includes a source
        body = server.bodies[0]  # type: ignore[attr-defined]
        assert "Conclusion Card" in body["messages"][0]["content"]
        bad = subprocess.run([sys.executable, "-m", "retainpdf_ask_agent", "summarize"], input="[]", capture_output=True, text=True,
                             encoding="utf-8", env=env, timeout=60)
        assert bad.returncode == 1 and "error" in json.loads(bad.stdout)
    finally:
        server.shutdown()
