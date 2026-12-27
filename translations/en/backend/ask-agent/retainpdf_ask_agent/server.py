"""Self-contained agent of ACP Server-side：stdio，One item per line JSON-RPC 2.0（The backend ACP Build the bridge, turn it over）.

Methods for achieving this：`initialize`,`session/new`,`session/set_config_option`,`session/prompt`,`session/cancel`（Notice）；Reply to other requests -32601，
Ignore notifications from unknown senders.
`session/prompt` Run in the background thread：While receiving the model, also send the flow `session/update`——Thinking `agent_thought_chunk`、Main Content `agent_message_chunk`，
Finally `usage_update`（ACP Only `used`,`size`，Input / Output / Cache hit ratio `_meta.retainpdf.usage`），Let's go back `{stopReason}`.
被 `session/cancel` Cancellation `cancelled`，Incorrect error.

Model invocation is initiated by the caller（`stream_fn(messages, cancel, **options)`，Output `("thought", Text)`,`("text", Text)`,`("usage", dict)`,
`("stop", Reasons)`；When giving the tool, also include: `("tool_call", {id, name, arguments})` And `("native", The items that need to be brought back exactly as they are in this round)`），
Core doesn't recognize which model it's referring to；Genuine cable ties `retainpdf_ask_agent_engine`.

Reading（2026-11-25 Start，When I shook hands with him, I also gave him a book `tools`，See `tools.py`）.**Please provide the materials first，The tools are still available，Define the model yourself**（2026-11-26 User：
"It's not ideal to just unilaterally declare something dead."——Don't delete the tool simply because it looks like it's causing problems in the code）：

- Before asking the model for the first time，The code places the material at the very beginning of this question：Questions about text（Selected word, and the original translated text provided on the front）Fill in the relevant sections, as well as the adjacent sections on the same page；
  无文字（Tap on the blank space, scan the page, and answer the entire book）Take that page，No text layer, only illustrations；The problem states, "In the problem..." N "Page" also refers to that specific page. The system prompt includes the page number and table of contents.
- Each question is given the same set of tools（`read_pages`,`search_book`,`view_page`），When should I use only prompts for guidance?：If the material is present, answer directly，The answer is clearly somewhere else，
  Answer after trying. Effectiveness depends on actual testing（Regarding the "tested" part of the plan），If the answer is incorrect, revise the prompt or the materials，Without any code rules.
- Only one remaining safeguard against losing control：Maximum `MAX_TOOL_ROUNDS` Round, each round `MAX_TOOL_CALLS_PER_ROUND` One；Moving on to the next round `tool_choice = none`，
  Follow the existing answers.

Interactive block（2026-11-26，See `openui.py`）：If there's documentation, then proceed（Whether or not there are books），System prompt: `ask_system.txt` Followed by L0（`intro`），
Many tools `openui_spec`,`openui_check`，It should be listed alongside reading materials. The upper limit should be calculated separately（[`TurnBudget`]）：Reading habits remain the same `MAX_TOOL_ROUNDS` Wheel
（Let's calculate the cost of using reading tools in one round）；See instructions for maximum usage `SPEC_CALLS_PER_TURN` Secondly, check for the maximum `CHECK_CALLS_PER_TURN` Next（Calculated by the number of times）；
The one that was supposed to be executed but wasn't, and a single sentence. All three have been used up, or the total number of rounds has been reached `MAX_TOTAL_ROUNDS`，Next round `tool_choice = none`.

When giving the tool `options` Yes `{"tools": Tool Instructions, "tool_choice": "auto" | "none"}`。The model was updated in this round，Run them one by one（ACP `tool_call` →
`tool_call_update`），After presenting the results, ask the model: "If the tool fails or exceeds the limit, what should I tell it?"（tool Results），Not JSON-RPC Error.

Information within the first question（Neutral writing style，Connect the wires according to the agreement）：
- `{"role": "assistant", "content": Text, "tool_calls": [{"id", "name", "arguments"}], "native": …}`
- `{"role": "tool", "tool_call_id", "name", "content": Text, "images": [{"mime_type", "data"}], "is_error": bool}`
The only thing that remains from the previous question is the question itself and the final answer，The tools are not provided.

Cognitive effort（2026-11-26，ACP of session config options）：The caller provided `thinking`（`{"options": [{"value", "name"}], "current"}`，
The gear positions are actually present in this model，From weak to strong，Connect the wires `thinking_options`）Time，`session/new` The result includes: `configOptions`（An
`id = category = "thought_level"`）.`session/set_config_option(configId="thought_level", value)` Only change the gear setting for the next question in this conversation，
Don't restart the conversation，Return the entire document `configOptions`；Unknown `configId`、Not applicable `options` in `value` Reply -32602. After shifting gears, I asked the model `options` Multiple
`thinking_level`（Not modified，Based on the depth of thought in handshakes）. No report `category = "model"`：The model is the connection that the user saves in the settings，Restart the conversation with a new model.

2026-11-27 User："Only on and off"……"It's so strange." Each gear has an English name（Off / On / Low …，User："Think in English, not in Chinese."!"）And a Chinese explanation（`options[].name` / `description`，This also includes `description`）；
The gear shift was changed according to the instructions provided by the calling party `remember_thinking` Note it down（Default to this setting for the next meeting，Reading and writing on the cable `thinking_choice.py`）；After each question and answer `_meta.retainpdf.usage.thinking`
Report `{level, thought}`（Did anyone actually think about this?：Received: Thoughts, Ideas token Greater than 0,or, the main text contains `<think>`），The gear selection was guesswork（`thinking.guessed`）、
Even if you start thinking, but don't actually think, it's still beneficial to have the intention `notice`（A message for the user）.
"""
from __future__ import annotations

import json
import sys
import threading
import time
import uuid
from dataclasses import dataclass
from dataclasses import field
from typing import Any, Callable, Iterable, Iterator, Protocol, TextIO

from retainpdf_ask_agent.convert import prompt_to_content
from retainpdf_ask_agent.convert import text_only
from retainpdf_ask_agent.memory import REMEMBER_PER_TURN
from retainpdf_ask_agent.memory import REMEMBER_TOOL
from retainpdf_ask_agent.memory import SEARCH_PER_TURN
from retainpdf_ask_agent.memory import SEARCH_TOOL
from retainpdf_ask_agent.memory import MemoryTools
from retainpdf_ask_agent.memory import context_history
from retainpdf_ask_agent.openui import CHECK_CALLS_PER_TURN
from retainpdf_ask_agent.openui import CHECK_TOOL
from retainpdf_ask_agent.openui import SPEC_CALLS_PER_TURN
from retainpdf_ask_agent.openui import SPEC_TOOL
from retainpdf_ask_agent.openui import OpenUiTools
from retainpdf_ask_agent.prompts import load_prompt
from retainpdf_ask_agent.selection import has_preamble
from retainpdf_ask_agent.selection import selection_from_meta
from retainpdf_ask_agent.selection import selection_text
from retainpdf_ask_agent.selection import with_anchor
from retainpdf_ask_agent.tools import ToolResult

PROTOCOL_VERSION = 1
AGENT_VERSION = "1"
SYSTEM_PROMPT = "ask_system.txt"
# The text that appears after the system prompt when a book is present（How to use the tools）
TOOLS_PROMPT = "ask_tools.txt"
# The section that follows, when used with memory tools（When to record, and when to verify）
MEMORY_PROMPT = "ask_memory.txt"
# Maximum allowable loss（It's not a rule）：How many rounds of adjustment tools are there, and how many rounds at most?，Follow the existing answers
MAX_TOOL_ROUNDS = 4
MAX_TOOL_CALLS_PER_ROUND = 4
# What is the maximum number of rounds of adjustments that can be made using a single tool?（Number of times a book has been read + Record the number of times you read the instructions, check, and recall the information；Each has its own specific limit，This is the overall bottom-up approach）
MAX_TOTAL_ROUNDS = MAX_TOOL_ROUNDS + SPEC_CALLS_PER_TURN + CHECK_CALLS_PER_TURN + REMEMBER_PER_TURN + SEARCH_PER_TURN
# This is not a tool for counting "reading sessions."（The interaction block and memory are calculated based on the number of times they are used）
COUNTED_TOOLS = (SPEC_TOOL, CHECK_TOOL, REMEMBER_TOOL, SEARCH_TOOL)
# When the tool budget is exhausted, and there will be no further adjustments，Following the results of the last tool
FINAL_ROUND_NOTE = ("（RetainPDF：The quota for this survey tool has been exhausted，The tool cannot be adjusted further. Please provide the final answer directly：Please answer based on the existing content；"
                    "Do not include interactive blocks that have not passed the check in the answer，Explain it in words；Do not mention tools or credit limits to users.）")
# Bring in the most relevant historical news stories for the next round（Question and Answer, Two Turns）；The previous image did not include，Only text
MAX_HISTORY_MESSAGES = 20
STOP_REASONS = ("end_turn", "max_tokens", "max_turn_requests", "refusal", "cancelled")

METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603
PARSE_ERROR = -32700
RESOURCE_NOT_FOUND = -32002
# ACP session config option：Regarding the "Intensity of Thought" item id And category
THOUGHT_LEVEL = "thought_level"
THOUGHT_LEVEL_NAME = "Thinking"
# If the "guess" model has been trained on data that includes examples of people thinking, and you show it a question that appears to be a thought process, it might provide a response that seems insightful. However, this doesn't necessarily mean that the model is actually thinking（`_meta.retainpdf.usage.thinking.notice`）
THINKING_NOT_SEEN_NOTICE = "I haven't received any thought content yet：This service may not recognize the "think switch."，Whether it's on or off, it's the same."

StreamFn = Callable[..., Iterator[tuple[str, Any]]]


class Tools(Protocol):
    """Reading tools（`tools.BookTools`）：Instructions, title and category for users, and execution.
    Additionally, there could be（`BookTools` All of them，The fake tools in the test can be omitted）：`warm()` Before the conversation begins, retrieve the book from the background；`overview()` Directory in the system prompt；
    `prefetch(texts, meta)` First, obtain the required materials without any markings；`background(texts, meta)` Materials to address the issues raised in the document with text；
    `carries_text(texts, meta)` This question has no words（Used only for picking out which material，Regardless of the tool）."""

    def specs(self) -> list[dict[str, Any]]: ...

    def describe(self, name: str, arguments: dict[str, Any]) -> tuple[str, str]: ...

    def run(self, name: str, arguments: dict[str, Any]) -> ToolResult: ...


@dataclass
class TurnBudget:
    """Maximum tools available within the first question：Reading in batches（Let's calculate the cost of using reading tools in one round），Refer to instructions and check periodically."""

    book_rounds: int = MAX_TOOL_ROUNDS
    spec_calls: int = SPEC_CALLS_PER_TURN
    check_calls: int = CHECK_CALLS_PER_TURN
    remember_calls: int = REMEMBER_PER_TURN
    search_calls: int = SEARCH_PER_TURN
    has_book: bool = True
    has_openui: bool = True
    has_memory: bool = False

    def any_left(self) -> bool:
        return ((self.has_book and self.book_rounds > 0) or (self.has_openui and (self.spec_calls > 0 or self.check_calls > 0))
                or (self.has_memory and (self.remember_calls > 0 or self.search_calls > 0)))

    def admit(self, calls: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """This round of invocation：Use the allocated funds as usual，Used labels `_refused`（Not executed，Reply to the model with one sentence）."""
        admitted: list[dict[str, Any]] = []
        book_in_round = any(call.get("name") not in COUNTED_TOOLS and not call.get("_refused") for call in calls)
        book_ok = self.book_rounds > 0
        if book_in_round and book_ok:
            self.book_rounds -= 1
        for call in calls:
            name = call.get("name")
            if call.get("_refused"):
                admitted.append(call)
            elif name == SPEC_TOOL:
                if self.spec_calls > 0:
                    self.spec_calls -= 1
                    admitted.append(call)
                else:
                    admitted.append({**call, "_refused": f"This question has already been answered {SPEC_CALLS_PER_TURN} Next instruction，This was not executed：Use the instructions that have already been obtained，"
                                                         "Or, alternatively, omit the interactive blocks and simply answer in text."})
            elif name == CHECK_TOOL:
                if self.check_calls > 0:
                    self.check_calls -= 1
                    admitted.append(call)
                else:
                    admitted.append({**call, "_refused": f"This question has already been checked {CHECK_CALLS_PER_TURN} Next，This was not executed：If there are any errors, modify the interactive block to be simple，"
                                                         "Or, if you don't want to use interactive blocks, just answer in text."})
            elif name == REMEMBER_TOOL:
                if self.remember_calls > 0:
                    self.remember_calls -= 1
                    admitted.append(call)
                else:
                    admitted.append({**call, "_refused": f"This question has already been noted {REMEMBER_PER_TURN} Line，This was not executed：Just remember the most important things."})
            elif name == SEARCH_TOOL:
                if self.search_calls > 0:
                    self.search_calls -= 1
                    admitted.append(call)
                else:
                    admitted.append({**call, "_refused": f"This question has already been investigated {SEARCH_PER_TURN} Second memory，This was not executed：Answer based on the existing content."})
            elif book_ok:
                admitted.append(call)
            else:
                admitted.append({**call, "_refused": f"I have already used this tool for reading {MAX_TOOL_ROUNDS} Wheel，This was not executed：Answer based on the existing content."})
        return admitted


@dataclass
class Session:
    id: str
    history: list[dict[str, Any]] = field(default_factory=list)
    cancel: threading.Event = field(default_factory=threading.Event)
    busy: bool = False
    # Use session/set_config_option Modified thought mode；None It hasn't been modified（Based on the depth of thought involved in a handshake）
    thinking_level: str | None = None
    # When recalling a conversation, the specific part that comes to mind from the backend（Place it at the end of the system prompt；Do not refresh during the conversation，Cache is not invalid）
    memory_text: str = ""


class AskAgent:
    def __init__(self, stream_fn: StreamFn, *, model: str = "", context_size: int = 0, out: TextIO | None = None,
                 tools: Tools | None = None, openui: OpenUiTools | None = None, thinking: dict[str, Any] | None = None,
                 memory: MemoryTools | None = None, remember_thinking: Callable[[str], Any] | None = None):
        self.stream_fn = stream_fn
        self.remember_thinking = remember_thinking
        self.memory = memory
        self.thinking = thinking if thinking and thinking.get("options") else None
        self.tools = tools
        self.openui = openui
        self.model = model
        self.context_size = int(context_size or 0)
        self.out = out or sys.stdout
        self.sessions: dict[str, Session] = {}
        self._lock = threading.Lock()
        self._threads: list[threading.Thread] = []

    # Output ---------------------------------------------------------------

    def _send(self, message: dict[str, Any]) -> None:
        line = json.dumps({"jsonrpc": "2.0", **message}, ensure_ascii=False, separators=(",", ":"))
        with self._lock:
            self.out.write(line + "\n")
            self.out.flush()

    def _result(self, request_id: Any, result: dict[str, Any]) -> None:
        self._send({"id": request_id, "result": result})

    def _error(self, request_id: Any, code: int, message: str) -> None:
        self._send({"id": request_id, "error": {"code": code, "message": message}})

    def _update(self, session_id: str, update: dict[str, Any]) -> None:
        self._send({"method": "session/update", "params": {"sessionId": session_id, "update": update}})

    # Entrance ---------------------------------------------------------------

    def serve(self, lines: Iterable[str]) -> None:
        for raw in lines:
            raw = raw.strip()
            if not raw:
                continue
            try:
                message = json.loads(raw)
            except ValueError:
                self._error(None, PARSE_ERROR, "parse error")
                continue
            if isinstance(message, dict):
                self.handle(message)
        # Input is turned off（The bridge has collapsed）：Waiting for the remaining questions to be answered
        for thread in list(self._threads):
            thread.join(timeout=5)

    def handle(self, message: dict[str, Any]) -> None:
        method = message.get("method")
        request_id = message.get("id")
        params = message.get("params") if isinstance(message.get("params"), dict) else {}
        if not isinstance(method, str):
            return  # Client response to our request：Self-contained agent No request sent，There will be none
        if method == "initialize":
            self._result(request_id, {
                "protocolVersion": PROTOCOL_VERSION,
                "agentCapabilities": {
                    "loadSession": False,
                    "promptCapabilities": {"image": True, "audio": False, "embeddedContext": True},
                    "mcpCapabilities": {"http": False, "sse": False},
                    # 2026-11-26：Recognize `_meta.retainpdf.selection`（The front-end code doesn't need to include the source information at the beginning of the problem）；`memory`：Memory tools；
                    # `conversation`：When having a conversation, retrieve the preceding context from the backend（No need to bring over the text from previous rounds in the frontend）
                    "_meta": {"retainpdf": {
                        "selection": True,
                        "memory": self.memory is not None,
                        "conversation": bool(self.memory is not None and self.memory.conversation_id),
                    }},
                },
                "agentInfo": {"name": "retainpdf", "title": "RetainPDF Built-in model", "version": AGENT_VERSION},
                "authMethods": [],
            })
        elif method == "session/new":
            session = Session(id=f"ask-{uuid.uuid4().hex[:16]}")
            self._load_context(session)
            self.sessions[session.id] = session
            result: dict[str, Any] = {"sessionId": session.id}
            if self.thinking is not None:
                result["configOptions"] = self._config_options(session)
            self._result(request_id, result)
            warm = getattr(self.tools, "warm", None)
            if callable(warm):
                # When the user is typing, make sure the pages of the book are properly separated，Question 1 does not need to wait
                threading.Thread(target=warm, daemon=True).start()
        elif method == "session/set_config_option":
            self._set_config_option(request_id, params)
        elif method == "session/prompt":
            self._prompt(request_id, params)
        elif method == "session/cancel":
            session = self.sessions.get(str(params.get("sessionId") or ""))
            if session is not None:
                session.cancel.set()
        elif request_id is not None:
            self._error(request_id, METHOD_NOT_FOUND, f"method not found: {method}")

    def _load_context(self, session: Session) -> None:
        """We shook hands and had a conversation：Retrieve the memory from the backend, specifically the most recent few rounds（The source code is the original，Replace agent、 Being able to reopen the window allows us to continue the conversation）；If the previous context is missing, just proceed as if it were not there."""
        if self.memory is None:
            return
        context = self.memory.context()
        if not context:
            return
        session.memory_text = str(context.get("memory_text") or "").strip()
        session.history = context_history(context)[-MAX_HISTORY_MESSAGES:]

    # Cognitive effort -----------------------------------------------------------

    def _thinking_level(self, session: Session) -> str | None:
        if self.thinking is None:
            return None
        return session.thinking_level or str(self.thinking.get("current") or "")

    def _config_options(self, session: Session) -> list[dict[str, Any]]:
        if self.thinking is None:
            return []
        description = str(self.thinking.get("description") or "")
        return [{
            "id": THOUGHT_LEVEL,
            "name": THOUGHT_LEVEL_NAME,
            **({"description": description} if description else {}),
            "category": THOUGHT_LEVEL,
            "type": "select",
            "currentValue": self._thinking_level(session),
            "options": [{"value": str(option["value"]), "name": str(option.get("name") or option["value"]),
                         **({"description": str(option["description"])} if option.get("description") else {})}
                        for option in self.thinking["options"]],
        }]

    def _set_config_option(self, request_id: Any, params: dict[str, Any]) -> None:
        session = self.sessions.get(str(params.get("sessionId") or ""))
        if session is None:
            self._error(request_id, RESOURCE_NOT_FOUND, "unknown session")
            return
        config_id = params.get("configId")
        if self.thinking is None or config_id != THOUGHT_LEVEL:
            self._error(request_id, INVALID_PARAMS, f"unknown config option: {config_id}")
            return
        value = params.get("value")
        allowed = [str(option["value"]) for option in self.thinking["options"]]
        if not isinstance(value, str) or value not in allowed:
            self._error(request_id, INVALID_PARAMS, f"{THOUGHT_LEVEL} must be one of {', '.join(allowed)}")
            return
        # The answer I am currently providing is not affected（The gear was already selected at the start），From the next question onwards, please use the new version；Make a note of it，Default to this setting for the next meeting
        session.thinking_level = value
        if self.remember_thinking is not None:
            try:
                self.remember_thinking(value)
            except Exception:  # noqa: BLE001 - It doesn't matter if I can't remember; it won't affect changing gears
                pass
        self._result(request_id, {"configOptions": self._config_options(session)})

    # Question 1 ---------------------------------------------------------------

    def _prompt(self, request_id: Any, params: dict[str, Any]) -> None:
        session = self.sessions.get(str(params.get("sessionId") or ""))
        if session is None:
            self._error(request_id, RESOURCE_NOT_FOUND, "unknown session")
            return
        parts = prompt_to_content(params.get("prompt") if isinstance(params.get("prompt"), list) else [])
        if not parts:
            self._error(request_id, INVALID_PARAMS, "prompt is empty")
            return
        if session.busy:
            self._error(request_id, INVALID_PARAMS, "this session is still answering; cancel it first")
            return
        session.busy = True
        session.cancel.clear()
        # Cite in a structured format（`_meta.retainpdf.selection`）：Use old books as reading tools `anchor`，Give it a different one；Also, note the source of the memory
        meta = with_anchor(params.get("_meta")) if isinstance(params.get("_meta"), dict) else None
        if self.memory is not None:
            self.memory.set_turn(selection_from_meta(meta))
        thread = threading.Thread(target=self._answer, args=(request_id, session, parts, meta), daemon=True)
        self._threads = [t for t in self._threads if t.is_alive()] + [thread]
        thread.start()

    def _system_prompt(self) -> str:
        """System prompt：`ask_system.txt`，Interactive blocks are connected L0，Regarding the section on "books and reading tools," each discussion follows the same format（Cache）."""
        prompt = load_prompt(SYSTEM_PROMPT)
        if self.openui is not None:
            prompt = f"{prompt}\n\n{self.openui.intro}"
        if self.tools is not None:
            prompt = f"{prompt}\n\n{load_prompt(TOOLS_PROMPT)}"
        if self.memory is not None:
            prompt = f"{prompt}\n\n{load_prompt(MEMORY_PROMPT)}"
        return prompt

    def _tool_specs(self) -> list[dict[str, Any]]:
        return [*(self.tools.specs() if self.tools is not None else []), *(self.openui.specs() if self.openui is not None else []),
                *(self.memory.specs() if self.memory is not None else [])]

    def _owner(self, name: str) -> Any:
        """What is the name of this tool set?：Ownership of interactive blocks openui，The rest are going to the library（No one cares when there are no books）."""
        if self.openui is not None and self.openui.handles(name):
            return self.openui
        if self.memory is not None and self.memory.handles(name):
            return self.memory
        return self.tools

    def _plan(self, parts: list[dict[str, Any]], meta: Any, session: Session | None = None
              ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
        """System message and user message for this question（At the front are the materials that have been selected），Instructions for determining the appropriate amount of "He Ji" (likely a specific type of ingredient or material)（What did you take?）. Tools are not available here to choose from：Give me all the books.
        Order of system messages（Each of the previous conversations was the same，Prefix caching）：Fixed prompts → Book Table of Contents → Memory（The initial phrases taken during the conversation，Become less）."""
        system = [{"role": "system", "content": self._system_prompt()}]
        texts = [str(part.get("text") or "") for part in parts if part.get("type") == "text"]
        selection = selection_from_meta(meta)
        if selection is not None and not has_preamble(texts):
            # The "front-end" didn't specify the location of the problem（It knows that we recognize selection）：Write a piece of code，The model still clearly displays the selected word
            parts = [{"type": "text", "text": selection_text(selection)}, *parts]
        memory_text = session.memory_text if session is not None else ""
        if self.tools is None:
            if memory_text:
                system.append({"role": "system", "content": memory_text})
            return system, parts, {}
        carries_text = getattr(self.tools, "carries_text", None)
        # Regarding the issue with the text, the text itself is now present，Include extra days and adjacent days；Take any page without writing on it（No text-based figures）
        name = "background" if callable(carries_text) and carries_text(texts, meta) else "prefetch"
        fetch = getattr(self.tools, name, None)
        started = time.monotonic()
        context = None
        if callable(fetch):
            try:
                context = fetch(texts, meta)
            except Exception:  # noqa: BLE001 - If the materials are unavailable, please answer as usual
                context = None
        info: dict[str, Any] = {}
        if context is not None and getattr(context, "text", ""):
            info["context"] = {"kind": name, **getattr(context, "info", {}), "ms": int((time.monotonic() - started) * 1000)}
            images = [{"type": "image_url", "image_url": {"url": f"data:{mime};base64,{data}"}} for mime, data in context.images]
            parts = [{"type": "text", "text": context.text}, *images, *parts]
        overview = getattr(self.tools, "overview", None)
        book = overview() if callable(overview) else ""
        if book:
            system.append({"role": "system", "content": book})
        if memory_text:
            system.append({"role": "system", "content": memory_text})
        return system, parts, info

    def _answer(self, request_id: Any, session: Session, parts: list[dict[str, Any]], meta: Any = None) -> None:
        started = time.monotonic()
        system, parts, plan_info = self._plan(parts, meta, session)
        messages: list[dict[str, Any]] = [*system, *session.history, {"role": "user", "content": parts}]
        answer: list[str] = []
        totals: dict[str, Any] = {}
        last_round: dict[str, Any] = {}
        stop_reason = "end_turn"
        first_token_ms: int | None = None
        rounds = 0
        tool_count = 0
        specs = self._tool_specs()
        budget = TurnBudget(has_book=self.tools is not None, has_openui=self.openui is not None, has_memory=self.memory is not None)
        openui_info: dict[str, Any] = {}
        memory_info: dict[str, Any] = {}
        # The level of thought I've applied to this question：Decide at the outset（Answer: Changing gears halfway through does not affect this question）. Not modified, passed on，The depth of thought expressed during handshakes
        thinking_level = session.thinking_level
        current_level = self._thinking_level(session)
        thought_seen = False
        try:
            while not session.cancel.is_set():
                rounds += 1
                # Once the limit is reached, further adjustments are not allowed（tool_choice=none）：What I read is the complete version，Refer to these answers. Please bring the tools as usual（The conversation includes tools for back-and-forth communication）
                options: dict[str, Any] = {}
                if specs:
                    more = rounds <= MAX_TOTAL_ROUNDS and budget.any_left()
                    options = {"tools": specs, "tool_choice": "auto" if more else "none"}
                    if not more and messages[-1].get("role") == "tool":
                        # Credit limit exhausted, no further adjustments allowed：After the last tool result，Let it answer directly（Actual test qwen3.8-flash Instead of repeatedly thinking about adjusting the tool in the main text,）
                        messages[-1] = {**messages[-1], "content": f"{messages[-1].get('content') or ''}\n\n{FINAL_ROUND_NOTE}"}
                stream_options = {**options, **({"thinking_level": thinking_level} if thinking_level else {})}
                texts: list[str] = []
                calls: list[dict[str, Any]] = []
                native: Any = None
                usage: dict[str, Any] = {}
                for kind, value in self.stream_fn(messages, session.cancel, **stream_options):
                    if session.cancel.is_set():
                        break
                    if kind in ("thought", "text") and value:
                        if first_token_ms is None:
                            first_token_ms = int((time.monotonic() - started) * 1000)
                        update = "agent_thought_chunk" if kind == "thought" else "agent_message_chunk"
                        thought_seen = thought_seen or kind == "thought" or (kind == "text" and "<think>" in value)
                        self._update(session.id, {"sessionUpdate": update, "content": {"type": "text", "text": value}})
                        if kind == "text":
                            texts.append(value)
                    elif kind == "tool_call" and isinstance(value, dict) and value.get("name"):
                        calls.append(value)
                    elif kind == "native":
                        native = value
                    elif kind == "usage" and isinstance(value, dict):
                        usage.update(value)
                    elif kind == "stop" and value in STOP_REASONS:
                        stop_reason = value
                _add_usage(totals, usage)
                last_round = usage or last_round
                answer.extend(texts)
                if session.cancel.is_set() or not calls or not options or options["tool_choice"] == "none":
                    break
                # I adjusted the tools during the first round：Make a note of this round（The items that each party needs to bring back exactly as they are are: native Inside），Individual running tools，The results will be presented later, followed by further questions
                if answer and not answer[-1].endswith("\n"):
                    # There should be a blank line between the initial statement and the subsequent response（Assemble the front-end based on the main text）
                    self._update(session.id, {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": "\n\n"}})
                    answer.append("\n\n")
                # Too many failed implementations in one round，Reply to the model with one sentence（Preventing loss of control）
                calls = calls[:MAX_TOOL_CALLS_PER_ROUND] + [
                    {**call, "_refused": f"Maximum funding in one round {MAX_TOOL_CALLS_PER_ROUND} a tool，This has not been executed；Please answer based on the existing content，Or adjust it again in the next round."}
                    for call in calls[MAX_TOOL_CALLS_PER_ROUND:]]
                # Reading, getting instructions, and checking each have their own limits，Do not execute after use
                calls = budget.admit(calls)
                messages.append({"role": "assistant", "content": "".join(texts),
                                 "tool_calls": [{key: call[key] for key in ("id", "name", "arguments") if key in call} for call in calls],
                                 "native": native})
                for call in calls:
                    if session.cancel.is_set():
                        break
                    tool_count += 0 if call.get("_refused") else 1
                    tool_message = self._run_tool(session, call, rounds)
                    messages.append(tool_message)
                    if call.get("name") in (SPEC_TOOL, CHECK_TOOL):
                        _note_openui(openui_info, call, tool_message)
                    elif call.get("name") in (REMEMBER_TOOL, SEARCH_TOOL):
                        _note_memory(memory_info, call, tool_message)
            if session.cancel.is_set():
                stop_reason = "cancelled"
        except Exception as error:  # noqa: BLE001 - Model Error Handling JSON-RPC Error，We can continue the conversation as usual
            session.busy = False
            if session.cancel.is_set():
                self._result(request_id, {"stopReason": "cancelled"})
            else:
                self._error(request_id, INTERNAL_ERROR, f"{type(error).__name__}: {error}"[:1000])
            return
        text = "".join(answer).strip()
        session.history.extend([
            {"role": "user", "content": text_only(parts) or "（Image）"},
            *([{"role": "assistant", "content": text}] if text else []),
        ])
        del session.history[:-MAX_HISTORY_MESSAGES]
        thought_seen = thought_seen or int(totals.get("reasoning_tokens") or 0) > 0 or "<think>" in text
        meta = {
            "model": self.model,
            **({"thinking_level": current_level} if current_level else {}),
            **({"thinking": self._thinking_report(current_level, thought_seen, stop_reason)} if current_level else {}),
            "elapsed_ms": int((time.monotonic() - started) * 1000),
            **({"first_token_ms": first_token_ms} if first_token_ms is not None else {}),
            **totals,
            **({"rounds": rounds, "tool_calls": tool_count, **plan_info} if specs else {}),
            **({"openui": openui_info} if openui_info else {}),
            **({"memory": memory_info} if memory_info else {}),
        }
        if totals:
            # used What percentage of the context is being considered?：Input plus output for the final round（The total amount is the sum of the expenses for each round，In _meta Inside）
            used = int(last_round.get("input_tokens") or 0) + int(last_round.get("output_tokens") or 0)
            self._update(session.id, {
                "sessionUpdate": "usage_update",
                "used": used,
                "size": self.context_size,
                "_meta": {"retainpdf": {"usage": meta}},
            })
        session.busy = False
        self._result(request_id, {"stopReason": stop_reason, "_meta": {"retainpdf": {"usage": meta}}})

    def _thinking_report(self, level: str, thought: bool, stop_reason: str) -> dict[str, Any]:
        """Reflections on this question：Gears, have you really thought about it?；The gear selection was guessed, and I shifted without thinking（Answered correctly）Include a message for the user to see."""
        report: dict[str, Any] = {"level": level, "thought": thought}
        thinking = self.thinking or {}
        if (thinking.get("guessed") and not thought and stop_reason == "end_turn"
                and level not in (thinking.get("no_thinking") or [])):
            report["notice"] = THINKING_NOT_SEEN_NOTICE
        return report

    def _run_tool(self, session: Session, call: dict[str, Any], round_number: int) -> dict[str, Any]:
        """Run a tool，Send one message forward and one message backward ACP Update（`tool_call` In progress → `tool_call_update` Complete / Failure），Return to the model tool Message.
        The tool runs in a thread on the adjacent line，Do not wait for it to stop（If the backend is slow, disabling it will have an immediate effect）."""
        call_id = str(call.get("id") or f"call-{uuid.uuid4().hex[:12]}")
        name = str(call.get("name") or "")
        arguments = call.get("arguments")
        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments or "{}")
            except ValueError:
                arguments = None
        if not isinstance(arguments, dict):
            title, kind = name, "other"
            result = ToolResult(text="The parameters are not a JSON Object，Not executed. Please re-enter the parameters according to the tool instructions.", is_error=True, summary="Incorrect parameters")
        else:
            owner = self._owner(name)
            title, kind = owner.describe(name, arguments) if owner is not None else (name, "other")
            result = None
        self._update(session.id, {"sessionUpdate": "tool_call", "toolCallId": call_id, "title": title, "kind": kind,
                                  "status": "in_progress", "rawInput": arguments if isinstance(arguments, dict) else {}})
        if result is None and call.get("_refused"):
            # A sentence on the card：Before the first period（"This question has already been checked." 3 Next，"This time, no execution was carried out," "maximum adjustment of one round." 4 a tool，This operation has not been executed……）
            refused = str(call["_refused"])
            result = ToolResult(text=refused, is_error=True, summary=refused.split("：")[0].split("；")[0][:200])
        if result is None:
            result = self._call_tool(session, name, arguments)
        if result is None:  # Stopped
            self._update(session.id, {"sessionUpdate": "tool_call_update", "toolCallId": call_id, "status": "failed",
                                      "content": [_text_content("Canceled")]})
            result = ToolResult(text="User cancelled.", is_error=True)
        else:
            # `remember` The successful outcome brings `{"memory": {...}}`：The front of the card is drawn with "Remembered"：……（Undo）"
            self._update(session.id, {"sessionUpdate": "tool_call_update", "toolCallId": call_id,
                                      "status": "failed" if result.is_error else "completed",
                                      **({"title": result.title} if result.title else {}),
                                      "content": [_text_content(result.summary or result.text[:200])],
                                      "_meta": {"retainpdf": {"round": round_number, **result.meta}}})
        return {"role": "tool", "tool_call_id": call_id, "name": name, "content": result.text,
                "images": [{"mime_type": mime, "data": data} for mime, data in result.images], "is_error": result.is_error}

    def _call_tool(self, session: Session, name: str, arguments: dict[str, Any]) -> ToolResult | None:
        owner = self._owner(name)
        if owner is None:
            names = ",".join(str(spec.get("name")) for spec in self._tool_specs())
            return ToolResult(text=f"No tools {name}；Can be used for {names}.", is_error=True, summary=f"No tools {name}"[:200])
        box: list[ToolResult] = []

        def work() -> None:
            try:
                box.append(owner.run(name, arguments))
            except Exception as error:  # noqa: BLE001 - Report tool errors to the model，Incorrect JSON-RPC Error
                box.append(ToolResult(text=f"Tool Error：{type(error).__name__}: {error}"[:1000], is_error=True, summary="Tool Error"))

        worker = threading.Thread(target=work, daemon=True)
        worker.start()
        while worker.is_alive():
            worker.join(timeout=0.1)
            if session.cancel.is_set():
                return None
        return box[0] if box else ToolResult(text="The tool did not produce any results", is_error=True)


def _note_openui(info: dict[str, Any], call: dict[str, Any], tool_message: dict[str, Any]) -> None:
    """Record the amount used：Which times, which sections?，I checked several times, but it didn't pass each time（How to test if a model first retrieves the instructions and can modify them correctly）."""
    arguments = call.get("arguments")
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments or "{}")
        except ValueError:
            arguments = {}
    arguments = arguments if isinstance(arguments, dict) else {}
    refused = bool(call.get("_refused"))
    if call.get("name") == SPEC_TOOL:
        info["spec_calls"] = info.get("spec_calls", 0) + (0 if refused else 1)
        sections = arguments.get("sections")
        sections = [sections] if isinstance(sections, str) else sections if isinstance(sections, list) else []
        if not refused:
            info["sections"] = [*info.get("sections", []), *[str(item) for item in sections]]
    else:
        info["check_calls"] = info.get("check_calls", 0) + (0 if refused else 1)
        content = str(tool_message.get("content") or "")
        if not refused and not content.startswith("No problem"):
            info["check_problems"] = info.get("check_problems", 0) + 1
    if refused:
        info["refused"] = info.get("refused", 0) + 1


def _note_memory(info: dict[str, Any], call: dict[str, Any], tool_message: dict[str, Any]) -> None:
    """Record the amount used：I have noted down a few points（`remembered`，Transactions that were not executed or resulted in errors are not counted）I checked several times."""
    if call.get("_refused"):
        info["refused"] = info.get("refused", 0) + 1
    elif call.get("name") == REMEMBER_TOOL:
        info["remember_calls"] = info.get("remember_calls", 0) + 1
        if not tool_message.get("is_error"):
            info["remembered"] = info.get("remembered", 0) + 1
    else:
        info["search_calls"] = info.get("search_calls", 0) + 1


def _text_content(text: str) -> dict[str, Any]:
    return {"type": "content", "content": {"type": "text", "text": text}}


def _add_usage(totals: dict[str, Any], usage: dict[str, Any]) -> None:
    """For each round token Add them up（Addition of numbers，Another option is to take the last one）."""
    for key, value in usage.items():
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            totals[key] = totals.get(key, 0) + value
        else:
            totals[key] = value


__all__ = ["AskAgent", "MAX_TOOL_ROUNDS", "MAX_TOTAL_ROUNDS", "PROTOCOL_VERSION", "Session", "StreamFn", "THOUGHT_LEVEL", "Tools", "TurnBudget"]
