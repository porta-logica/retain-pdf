"""Self-contained agent Memory and dialogue context（Use only standard libraries，2026-11-26）：Read and write data through the backend interface，The source code is the original.

The plan is as follows: docs/ops/planning/reader-ask/20261126-Main conversation, secondary conversation, and memory.md，Interface details are available here docs/api/16-AI/02-Main dialogue and memory.md.

- **When having a conversation, consider the context**（We shook hands and had a conversation，The bridge `RETAIN_ASK_CONVERSATION_ID`）：`GET /ai/ask-conversations/{id}/context` Once
  Remember that period of time（Backend code written，Add to system prompt last，See `server.py`）And compared to the recent rounds（When it's truly user / assistant Messages crammed into the conversation history，Able to use the cache）.
  Not found（The backend is not enabled, and the conversation has been deleted）Let's just assume there's no previous context，Please answer as usual.
- **Two tools**（If you have the backend address and API key, please provide them，Do not read）：
  - `remember(text, scope, category?, replaces?)`：`POST /ai/memories`（`origin: agent`，The source is this conversation, this question, and the corresponding page）.
    Successful results often come with a corresponding element `meta`（`{"memory": {id, scope, text, category, document_id, replaced}}`），`server.py` Put it in
    `tool_call_update` of `_meta.retainpdf`，The front-end displays "Remembered"：……（Undo）」。
  - `search_memories(query, scope?, limit?)`：`GET /ai/memories?q=…`；By default, the search only applies to the currently selected book.`scope=all` Also, review the conversation summary
    （`include_summaries=true`：Summary of the key points and effective compressed version of the side conversation，2026-11-26 Phase 2），Maximum 3 Each portion, as received 400 Character.
- The credit limit for each question is `server.py` of `TurnBudget`：Record `REMEMBER_PER_TURN` Second, investigate `SEARCH_PER_TURN` Number two.
- "Let's AI "Memory Usage" Master Switch（`GET /ai/ask-settings` of `memory_enabled`，2026-11-26 User-defined，Default on）：Check these two tools before using them each time，
  If the user has closed the app, it will not send the request, and instead, it will display "User has closed memory"；When communicating with the backend, the system doesn't retain any information about the previous conversation. This means that the context is lost, and it's difficult to understand the current message（The backend is not enabled）When driving，It is expected that the system will generate an error.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

from retainpdf_ask_agent.tools import ToolResult
from retainpdf_ask_agent.tools import tool_error

DISABLED_NOTE = "The user turned off "Allow" in the settings AI "Use Memory"，There was no{}. Answer as usual，No more tools to manage memory；The user wants you to remember what they said，Tell him to enable it first in the settings."
REMEMBER_TOOL = "remember"
SEARCH_TOOL = "search_memories"
REMEMBER_PER_TURN = 3
SEARCH_PER_TURN = 2
MAX_MEMORY_CHARS = 500
DEFAULT_SEARCH_LIMIT = 8
MAX_SEARCH_LIMIT = 20
# scope=all Summary of the conversation that was also investigated at the same time：Give at most a few copies, and each copy should have at most a certain number of words（2026-11-26 Phase 2）
MAX_SUMMARY_HITS = 3
SUMMARY_HIT_CHARS = 400
SUMMARY_KIND_LABELS = {"side": "Conclusion of the side conversation", "compaction": "Summary of previous conversations"}
RECENT_TURNS = 6
TIMEOUT_SECS = 10
CONTEXT_TIMEOUT_SECS = 3
CATEGORIES = ("preference", "background", "style", "progress", "term", "conclusion", "other")
CATEGORY_LABELS = {"preference": "Preferences", "background": "Background", "style": "Response style", "progress": "Progress", "term": "Terminology",
                   "conclusion": "Conclusion", "other": "Others"}
ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,200}$")

# (Methods, Path, Request body or None, Timeout) → (Status Code, Content)；Unable to throw OSError
HttpCall = Callable[[str, str, Any, float], tuple[int, bytes]]

TOOL_SPECS: list[dict[str, Any]] = [
    {
        "name": REMEMBER_TOOL,
        "description": "Write down one thing about the user or the book，Future conversations can be used（Users can see "Saved"，Also, it's possible to undo）."
                       "Simply remember the user's stated preferences, background, and specific requirements for the answer，And the agreed-upon terminology, conclusions, and where to stop reading, all together with the user；"
                       "The content of the unrecorded book，Don't keep track of keys, passwords, and other private information. Keep everything in one place，Written as "User"……"Or, "this book"……」。"
                       "When there is a conflict or need to update existing memories，Use replaces Assigning a number to old memories（[mem-…]），Don't keep repeating the same thing.",
        "parameters": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "maxLength": MAX_MEMORY_CHARS, "description": "One thing to remember"},
                "scope": {"type": "string", "enum": ["user", "book"],
                          "description": "user：About Users（Preferences, background, and answering style）；book：About the book I am currently reading（Read to: terms, conclusions）"},
                "category": {"type": "string", "enum": list(CATEGORIES), "description": "Category，Default other"},
                "replaces": {"type": "string", "description": "Old memory number to replace（mem-…），Optional"},
            },
            "required": ["text", "scope"],
            "additionalProperties": False,
        },
    },
    {
        "name": SEARCH_TOOL,
        "description": "Things I remembered before researching（Regarding the users, regarding this book），The system prompts do not list everything, or if you need to find something specific；"
                       "scope=all Also, review previous conversations（Conclusions of side conversations, and compressed excerpts from previous conversations），It can also be used to find out what you've discussed before."
                       "The words separated by spaces should all be in the same sentence；I can't find another way to say it. Let me try again.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "The word or phrase to search for"},
                "scope": {"type": "string", "enum": ["user", "book", "all"], "description": "Which layer to check?，Default all（Only check this book）"},
                "limit": {"type": "integer", "minimum": 1, "maximum": MAX_SEARCH_LIMIT, "description": f"How many at most?，Default {DEFAULT_SEARCH_LIMIT}"},
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
]


def default_http_call(base_url: str, api_key: str) -> HttpCall:
    """Requests to the standard library：With `X-API-Key`，JSON Enter JSON Exit；Not using system proxy（The backend uses the localhost loopback address）."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def call(method: str, path: str, body: Any, timeout: float) -> tuple[int, bytes]:
        data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers = {"X-API-Key": api_key, "Accept": "application/json"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(base_url.rstrip("/") + path, data=data, headers=headers, method=method)
        try:
            with opener.open(request, timeout=timeout) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read() or b""

    return call


def _payload(status: int, body: bytes) -> tuple[Any, str]:
    """(data, Error explanation)：Success is `{code, message, data}` in data."""
    try:
        payload = json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None, f"HTTP {status}"
    if 200 <= status < 300 and isinstance(payload, dict):
        return payload.get("data"), ""
    message = payload.get("message") if isinstance(payload, dict) else ""
    reason = ((payload.get("error") or {}).get("details") or {}).get("reason") if isinstance(payload, dict) else None
    return None, f"HTTP {status}：{message or ''}{f'（{reason}）' if reason else ''}"


def memory_line(memory: dict[str, Any]) -> str:
    """The same as the format used for the backend to view the model：`- [Number] Date Category：Content`，Book layer, labeled "This Book"/"Other books" are added by the caller."""
    date = str(memory.get("updated_at") or "")[:10]
    label = CATEGORY_LABELS.get(str(memory.get("category") or ""), "Others")
    return f"- [{memory.get('memory_id')}] {date} {label}：{str(memory.get('text') or '').strip()}"


def summary_line(hit: dict[str, Any]) -> str:
    """Conversation summary retrieved：`- [Conclusion of the side conversation] Date：Abstract（The text is too long and has been cut off）`."""
    date = str(hit.get("created_at") or "")[:10]
    label = SUMMARY_KIND_LABELS.get(str(hit.get("kind") or ""), "Summary of previous conversations")
    text = " ".join(str(hit.get("summary") or "").split())
    if len(text) > SUMMARY_HIT_CHARS:
        text = text[:SUMMARY_HIT_CHARS] + "……"
    return f"- [{label}] {date}：{text}"


class MemoryTools:
    """Two tools for memory, and the context of a conversation.`http` It can be replaced with a fake one（Test）."""

    def __init__(self, *, http: HttpCall, conversation_id: str = "", document_id: str = "", job_id: str = ""):
        self.http = http
        self.conversation_id = conversation_id if ID_RE.match(conversation_id or "") else ""
        self.document_id = document_id if ID_RE.match(document_id or "") else ""
        self.job_id = job_id if ID_RE.match(job_id or "") else ""
        # The source of this question（`set_turn`）：Where is the book's name recorded? Where is the source cited?
        self._turn: dict[str, Any] = {}

    # Tools ---------------------------------------------------------------

    def specs(self) -> list[dict[str, Any]]:
        return TOOL_SPECS

    def handles(self, name: str) -> bool:
        return name in (REMEMBER_TOOL, SEARCH_TOOL)

    def describe(self, name: str, arguments: dict[str, Any]) -> tuple[str, str]:
        if name == REMEMBER_TOOL:
            return f"Remember：{str(arguments.get('text') or '').strip()[:60]}", "other"
        return f"Recall memory:{str(arguments.get('query') or '')[:40]}"", "search"

    def set_turn(self, selection: dict[str, Any] | None) -> None:
        """The source of this question（`_meta.retainpdf.selection`）：If you have a book, with pages, then make notes，`remember` Use."""
        turn: dict[str, Any] = {}
        if isinstance(selection, dict):
            for key in ("document_id", "job_id"):
                value = selection.get(key)
                if isinstance(value, str) and ID_RE.match(value):
                    turn[key] = value
            if isinstance(selection.get("page"), int) and not isinstance(selection.get("page"), bool):
                turn["page"] = selection["page"]
        self._turn = turn

    def _book(self) -> str:
        return self._turn.get("document_id") or self.document_id

    def enabled(self) -> bool:
        """"Let's AI "Memory" is turned on, but not used；I can't watch it while it's running."""
        try:
            status, raw = self.http("GET", "/api/v1/ai/ask-settings", None, TIMEOUT_SECS)
        except OSError:
            return True
        data, problem = _payload(status, raw)
        return problem != "" or not isinstance(data, dict) or data.get("memory_enabled") is not False

    def run(self, name: str, arguments: dict[str, Any]) -> ToolResult:
        if self.handles(name) and not self.enabled():
            return ToolResult(text=DISABLED_NOTE.format("Record" if name == REMEMBER_TOOL else "Search"), is_error=True, summary="The user has turned off memory")
        if name == REMEMBER_TOOL:
            return self._remember(arguments)
        if name == SEARCH_TOOL:
            return self._search(arguments)
        return tool_error(f"No tools {name}")

    def _remember(self, arguments: dict[str, Any]) -> ToolResult:
        text = str(arguments.get("text") or "").strip()
        scope = arguments.get("scope")
        if not text:
            return tool_error("text It cannot be empty：Write about the event you want to remember.")
        if len(text) > MAX_MEMORY_CHARS:
            return tool_error(f"One {MAX_MEMORY_CHARS} Character：Break down into several tasks and record them separately，Or, write it shorter.")
        if scope not in ("user", "book"):
            return tool_error("scope It can only be user Or book.")
        category = arguments.get("category") or "other"
        if category not in CATEGORIES:
            return tool_error(f"category It can only be {', '.join(CATEGORIES)} One of them.")
        body: dict[str, Any] = {"scope": scope, "category": category, "text": text, "origin": "agent", "agent_id": "retainpdf"}
        if scope == "book":
            if not self._book():
                return tool_error("I don't know which book it is now，I can't remember the contents of the book；Regarding user-related matters scope=user.")
            body["document_id"] = self._book()
        if self.conversation_id:
            body["source_conversation_id"] = self.conversation_id
        job_id = self._turn.get("job_id") or self.job_id
        if job_id:
            body["source_job_id"] = job_id
        if self._turn.get("page"):
            body["source_page"] = self._turn["page"]
        replaces = arguments.get("replaces")
        if isinstance(replaces, str) and replaces.strip():
            if not ID_RE.match(replaces.strip()):
                return tool_error("replaces How to number old memories（mem-…）.")
            body["replaces"] = replaces.strip()
        try:
            status, raw = self.http("POST", "/api/v1/ai/memories", body, TIMEOUT_SECS)
        except OSError as error:
            return tool_error(f"Unable to connect RetainPDF Backend，Not recorded：{error}")
        data, problem = _payload(status, raw)
        if "ask_memory_disabled" in problem:
            return ToolResult(text=DISABLED_NOTE.format("Record"), is_error=True, summary="The user has turned off memory")
        if problem or not isinstance(data, dict) or not isinstance(data.get("memory"), dict):
            return tool_error(f"Not recorded：{problem or 'The backend response is incorrect'}")
        memory = data["memory"]
        created = bool(data.get("created"))
        note = "Remember" if created else "I've experienced this exact situation before，Do not repeat"
        replaced = data.get("replaced")
        text_for_model = f"{note}（{memory.get('memory_id')}）." + (f"The old {replaced} Marked as replacement." if replaced else "")
        meta = {"memory": {
            "id": memory.get("memory_id"),
            "scope": memory.get("scope"),
            "text": memory.get("text"),
            "category": memory.get("category"),
            "document_id": memory.get("document_id"),
            "created": created,
            "replaced": replaced,
        }}
        return ToolResult(text=text_for_model, summary=f"Remembered：{memory.get('text')}"[:200], meta=meta)

    def _get(self, path: str, query: dict[str, Any]) -> tuple[Any, str]:
        query = {key: value for key, value in query.items() if value not in (None, "")}
        try:
            status, raw = self.http("GET", f"{path}?{urllib.parse.urlencode(query)}", None, TIMEOUT_SECS)
        except OSError as error:
            return None, f"Unable to connect RetainPDF Backend：{error}"
        return _payload(status, raw)

    def _search(self, arguments: dict[str, Any]) -> ToolResult:
        query = str(arguments.get("query") or "").strip()
        if not query:
            return tool_error("query It cannot be empty.")
        scope = arguments.get("scope") or "all"
        if scope not in ("user", "book", "all"):
            return tool_error("scope It can only be user,book Or all.")
        limit = arguments.get("limit")
        limit = limit if isinstance(limit, int) and not isinstance(limit, bool) and 1 <= limit <= MAX_SEARCH_LIMIT else DEFAULT_SEARCH_LIMIT
        found: list[dict[str, Any]] = []
        summaries: list[dict[str, Any]] = []
        layers = ["user", "book"] if scope == "all" else [scope]
        for layer in layers:
            document_id = self._book() if layer == "book" else ""
            if layer == "book" and scope == "all" and not document_id:
                continue
            params = {"q": query, "scope": layer, "document_id": document_id, "limit": limit}
            if scope == "all" and layer == "user":
                params["include_summaries"] = "true"  # Summary of the conversation, without any hierarchical structure，Follow the first time check together
            data, problem = self._get("/api/v1/ai/memories", params)
            if problem:
                return tool_error(f"Not yet checked：{problem}")
            found.extend(memory for memory in (data or {}).get("memories") or [] if isinstance(memory, dict))
            summaries.extend(hit for hit in (data or {}).get("summaries") or [] if isinstance(hit, dict))
        if not found and not summaries:
            return ToolResult(text=f"I couldn't find " " in my memory{query}」。", summary="Not found")
        lines = []
        for memory in found[:limit]:
            layer = "About Users" if memory.get("scope") == "user" else ("This book" if memory.get("document_id") == self._book() else "Other books")
            lines.append(f"{memory_line(memory)}（{layer}）")
        lines.extend(summary_line(hit) for hit in summaries[:MAX_SUMMARY_HITS])
        shown = min(len(found), limit)
        note = f"Found {shown} Line" + (f",{min(len(summaries), MAX_SUMMARY_HITS)} Conversation Summary" if summaries else "")
        return ToolResult(text="\n".join(lines), summary=note)

    # Context of the conversation ------------------------------------------------------

    def context(self) -> dict[str, Any] | None:
        """The context of this conversation（Remember that period, the recent few rounds）；No conversation, unable to obtain None."""
        if not self.conversation_id:
            return None
        try:
            status, raw = self.http(
                "GET",
                f"/api/v1/ai/ask-conversations/{self.conversation_id}/context?"
                + urllib.parse.urlencode({"recent_turns": RECENT_TURNS, **({"document_id": self.document_id} if self.document_id else {})}),
                None,
                CONTEXT_TIMEOUT_SECS,
            )
        except OSError:
            return None
        data, problem = _payload(status, raw)
        return data if not problem and isinstance(data, dict) else None


def _message_text(message: dict[str, Any]) -> str:
    text = str(message.get("text") or "").strip()
    if message.get("role") == "side_summary":
        return f"（Conclusion of the side conversation）{text}"
    page = message.get("page")
    if message.get("role") == "user" and isinstance(page, int):
        return f"（No. 1 {page} Page）{text}"
    return text


# Condense the summary paragraph in the context（Send the backend information to the local machine agent of `text` Same writing style）
SUMMARY_HEADING = "【Summary of Previous Conversation】"


def context_history(context: dict[str, Any] | None) -> list[dict[str, Any]]:
    """The most recent few rounds in the context → Conversation history（Only text）：The side conversation should start with the preceding part of the main conversation；Summary Card: When the user provides one；Connected on the same side and forming a single line；
    The beginning should be the answer without the introduction（Each company emphasizes starting with the user）."""
    if not context:
        return []
    raw: list[dict[str, Any]] = []
    parent = context.get("parent") if isinstance(context.get("parent"), dict) else None
    for source in ((parent or {}).get("messages") or [], context.get("messages") or []):
        raw.extend(message for message in source if isinstance(message, dict))
    history: list[dict[str, Any]] = []
    for message in raw:
        text = _message_text(message)
        if not text:
            continue
        role = "assistant" if message.get("role") == "assistant" else "user"
        if history and history[-1]["role"] == role:
            history[-1] = {"role": role, "content": f"{history[-1]['content']}\n\n{text}"}
        else:
            history.append({"role": role, "content": text})
    while history and history[0]["role"] != "user":
        history.pop(0)
    # Pressed（2026-11-26 Phase 2）：The summary that takes effect should be placed at the very beginning，Instead of the wheels that were crushed；The last few rounds have been successful
    summary = str(context.get("summary") or "").strip()
    if summary:
        lead = f"{SUMMARY_HEADING}\n{summary}"
        if history and history[0]["role"] == "user":
            history[0] = {"role": "user", "content": f"{lead}\n\n{history[0]['content']}"}
        else:
            history.insert(0, {"role": "user", "content": lead})
    return history


def make_memory_tools(*, base_url: str, api_key: str, conversation_id: str = "", document_id: str = "", job_id: str = "") -> MemoryTools | None:
    """Create environment variables for the bridge according to the configuration；I will not provide access without a backend address or key（No memory, no prior context）."""
    if not base_url or not api_key:
        return None
    parsed = urllib.parse.urlparse(base_url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None
    return MemoryTools(http=default_http_call(base_url, api_key), conversation_id=conversation_id, document_id=document_id, job_id=job_id)


__all__ = ["MemoryTools", "REMEMBER_PER_TURN", "REMEMBER_TOOL", "SEARCH_PER_TURN", "SEARCH_TOOL", "TOOL_SPECS", "context_history",
           "make_memory_tools", "memory_line"]
