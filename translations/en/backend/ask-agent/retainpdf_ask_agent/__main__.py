"""`python -m retainpdf_ask_agent`：The backend ACP The bridge has its own features agent（stdio）.

The model configuration and keys are provided by the bridge environment variables（`RETAIN_ASK_MODEL`,`RETAIN_ASK_BASE_URL`,`RETAIN_ASK_API_PROTOCOL`,`RETAIN_ASK_THINKING`,
`RETAIN_ASK_API_KEY`）. I shook hands and gave him a book（`job_id`）Here are some books for reading：`RETAIN_ASK_JOB_ID`,`RETAIN_ASK_DOCUMENT_ID`,
`RETAIN_ASK_BACKEND_URL`（The backend's loopback address）,`RETAIN_ASK_BACKEND_KEY`（Reading key），If you have a tool for reading books to the model（`tools.py`）.
Memory（2026-11-26，`memory.py`）：If you have the backend address and API key, please provide them `remember` / `search_memories`（Do not read）；When shaking hands, I also gave the bridge another message
`RETAIN_ASK_CONVERSATION_ID`，When having a conversation, retrieve memory and the most recent turns from the backend.
Interactive block（`openui.py`）：The bridge `RETAIN_OPENUI_PROMPT`,`RETAIN_OPENUI_LIBRARY`,`RETAIN_OPENUI_CHECK`,`RETAIN_OPENUI_NODE`，
If the instructions file can be read, then proceed（System prompt with L0，Add two more tools），If you can't read it, please proceed with the answer as usual.
stdout Write only the protocol messages：Other modules print Change all to stderr.
`python -m retainpdf_ask_agent summarize`（2026-11-26 Phase 2，`summarize.py`）：Summarize a single conversation，stdin One JSON,stdout One line JSON，
Model configuration is the same as above（The setting related to the model in the user settings；The book, the memory, and the interactive blocks – none of them）.
This is the entry point for the cable，Need import Jumper cable（For the core, use only standard library files，In the test, exclude this file）.
"""
from __future__ import annotations

import os
import sys

# Context window（ACP usage_update of size）；If no specific value is provided, use a common value as per the agreement
DEFAULT_CONTEXT_WINDOW = {"anthropic": 200_000}
FALLBACK_CONTEXT_WINDOW = 128_000


def summarize_main(protocol_out, connection: dict[str, str], api_key: str) -> int:
    """`summarize` Subcommand：stdin One JSON → stdout One line JSON（`{"summary", "usage"}`，Error `{"error"}`、Exit code 1）."""
    import json

    from retainpdf_ask_agent.summarize import SummarizeError
    from retainpdf_ask_agent.summarize import summarize
    from retainpdf_ask_agent_engine.stream import make_stream_fn

    try:
        request = json.loads(sys.stdin.read() or "{}")
        if not isinstance(request, dict):
            raise SummarizeError("stdin must be a JSON object")
        result = summarize(request, make_stream_fn(api_key=api_key, **connection))
    except (SummarizeError, json.JSONDecodeError) as error:
        protocol_out.write(json.dumps({"error": str(error)}, ensure_ascii=False) + "\n")
        protocol_out.flush()
        return 1
    except Exception as error:  # Model request failed：Still return to the same line JSON，Excellent backend performance
        protocol_out.write(json.dumps({"error": f"{type(error).__name__}: {error}"}, ensure_ascii=False) + "\n")
        protocol_out.flush()
        return 1
    protocol_out.write(json.dumps(result, ensure_ascii=False) + "\n")
    protocol_out.flush()
    return 0


def main() -> int:
    # All agreements must be in writing UTF-8，Not dependent on the system's language environment（Desktop version,Docker in locale It might not be UTF-8）
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    protocol_out = sys.stdout
    sys.stdout = sys.stderr
    model = os.environ.get("RETAIN_ASK_MODEL", "").strip()
    api_key = os.environ.get("RETAIN_ASK_API_KEY", "").strip()
    if not model or not api_key:
        print("retainpdf_ask_agent: RETAIN_ASK_MODEL and RETAIN_ASK_API_KEY are required", file=sys.stderr)
        return 2
    protocol = os.environ.get("RETAIN_ASK_API_PROTOCOL", "").strip()
    if sys.argv[1:2] == ["summarize"]:
        return summarize_main(
            protocol_out,
            {
                "model": model,
                "base_url": os.environ.get("RETAIN_ASK_BASE_URL", "").strip(),
                "protocol": protocol,
                "thinking": os.environ.get("RETAIN_ASK_THINKING", "").strip(),
            },
            api_key,
        )
    from retainpdf_ask_agent.memory import make_memory_tools
    from retainpdf_ask_agent.openui import openui_tools_from_env
    from retainpdf_ask_agent_engine import thinking_choice
    from retainpdf_ask_agent.server import AskAgent
    from retainpdf_ask_agent.tools import make_book_tools
    from retainpdf_ask_agent_engine.stream import make_stream_fn
    from retainpdf_ask_agent_engine import thinking_probe
    from retainpdf_ask_agent_engine.stream import resolve_menu
    from retainpdf_ask_agent_engine.stream import thinking_options

    connection = {
        "model": model,
        "base_url": os.environ.get("RETAIN_ASK_BASE_URL", "").strip(),
        "protocol": protocol,
        "thinking": os.environ.get("RETAIN_ASK_THINKING", "").strip(),
    }
    # This model's thinking modes（session/new 报成 configOptions，The conversation can be changed）；Unknown models are not reported.
    # The last selected setting in the question window is saved in the bridge file（2026-11-27），Set it to default next time（The current price and the field from the first question are all related to it）
    choice_file = os.environ.get("RETAIN_ASK_THINKING_FILE", "").strip()
    choice_key = thinking_choice.connection_key(protocol=protocol, base_url=connection["base_url"], model=model)
    remembered = thinking_choice.load(choice_file, choice_key)
    # First, ask the service provider about the available gear positions（A few companies that I can recommend），I couldn't find the rules within the tables and code that we maintain；The results are stored next to the file in the log
    menu = resolve_menu(**connection, api_key=api_key, cache_file=thinking_probe.cache_path(choice_file))
    stream_fn = make_stream_fn(api_key=api_key, **connection, remembered=remembered, menu=menu)
    thinking = thinking_options(**connection, remembered=remembered, menu=menu)
    context = int(os.environ.get("RETAIN_ASK_CONTEXT_WINDOW", "0") or 0) or DEFAULT_CONTEXT_WINDOW.get(protocol, FALLBACK_CONTEXT_WINDOW)
    tools = make_book_tools(
        job_id=os.environ.get("RETAIN_ASK_JOB_ID", "").strip(),
        document_id=os.environ.get("RETAIN_ASK_DOCUMENT_ID", "").strip(),
        base_url=os.environ.get("RETAIN_ASK_BACKEND_URL", "").strip(),
        api_key=os.environ.get("RETAIN_ASK_BACKEND_KEY", "").strip(),
    )
    openui = openui_tools_from_env()
    memory = make_memory_tools(
        base_url=os.environ.get("RETAIN_ASK_BACKEND_URL", "").strip(),
        api_key=os.environ.get("RETAIN_ASK_BACKEND_KEY", "").strip(),
        conversation_id=os.environ.get("RETAIN_ASK_CONVERSATION_ID", "").strip(),
        document_id=os.environ.get("RETAIN_ASK_DOCUMENT_ID", "").strip(),
        job_id=os.environ.get("RETAIN_ASK_JOB_ID", "").strip(),
    )
    # AI Control tree（2026-11-29 Phase 2）：The bridge provided a session control token，The tools for reading and memorization are now handed over to the backend；If the tool definition cannot be obtained, proceed as usual
    from retainpdf_ask_agent.control import make_control_tools

    controlled = make_control_tools(
        base_url=os.environ.get("RETAIN_ASK_BACKEND_URL", "").strip(),
        api_key=os.environ.get("RETAIN_ASK_BACKEND_KEY", "").strip(),
        token=os.environ.get("RETAINPDF_CONTROL_SESSION", "").strip(),
        book=tools,
        memory=memory,
    )
    if controlled is not None:
        tools, memory = controlled
    AskAgent(stream_fn, model=model, context_size=context, out=protocol_out, tools=tools, openui=openui, thinking=thinking,
             memory=memory,
             remember_thinking=(lambda value: thinking_choice.save(choice_file, choice_key, value)) if choice_file else None).serve(sys.stdin)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
