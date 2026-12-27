"""AI Control tree（Use only standard libraries，2026-11-29 Phase 2）：The tools for reading and memorization are handed over to the backend `/ai/control/*`，The book is authored by Bridge（Session token control）.
方案 docs/ops/planning/reader-ask/20261129-AIControl tree.md，Interface docs/api/16-AI/03-AIControl tree.md.

- The definition of a tool is: `GET /ai/control/tools` Take one：Four control tools（`control_list` / `control_read` / `control_invoke` / `control_write`）And
  Shortcut（`read_pages`,`search_book`,`view_page`,`remember`,`search_memories`，It's exactly the same as before, with the same characters and layout）.
- All calls are `POST /ai/control/...`，The request header should include the token provided by Bridge；The results `text` Exactly as the model，Includes diagrams（`image.path`）Let's also get the reading key together.
- Revised translation（`control_invoke` Adjust `book.revise_translation`）Ask the user through the backend，Maximum waiting time 10 Minutes，Therefore `invoke` Its timeout is longer than that of others.
- "Materials first"（`overview`,`prefetch`,`background`,`carries_text`,`warm`）Or `tools.BookTools` Do，I'm passing it along to them exactly as it is.
- The bridge did not provide the token, or could not retrieve the tool definition（The backend is too old and hasn't been updated）：`__main__` Use the same method as before `BookTools`,`MemoryTools`.
"""
from __future__ import annotations

import base64
import json
import urllib.error
import urllib.request
from typing import Any, Callable

from retainpdf_ask_agent.tools import BookTools
from retainpdf_ask_agent.tools import MAX_IMAGE_BYTES
from retainpdf_ask_agent.tools import ToolResult
from retainpdf_ask_agent.tools import tool_error

CONTROL_SESSION_HEADER = "X-RetainPDF-Control-Session"
CONTROL_TOOLS = ("control_list", "control_read", "control_invoke", "control_write")
MEMORY_SHORTCUTS = ("remember", "search_memories")
TIMEOUT_SECS = 60
# The revised version will be displayed once the user clicks（The backend may take up to [maximum time] 10 Minutes）
INVOKE_TIMEOUT_SECS = 11 * 60
IMAGE_TIMEOUT_SECS = 90

# (Methods, Path, Request body or None, Timeout) → (Status Code, Content-Type, Content)；Unable to throw OSError
HttpCall = Callable[[str, str, Any, float], tuple[int, str, bytes]]


def default_http(base_url: str, api_key: str, token: str) -> HttpCall:
    """Requests to the standard library：With `X-API-Key` And session token control；Not using system proxy（The backend uses the localhost loopback address）."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def call(method: str, path: str, body: Any, timeout: float) -> tuple[int, str, bytes]:
        data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers = {"X-API-Key": api_key, CONTROL_SESSION_HEADER: token, "Accept": "*/*"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(base_url.rstrip("/") + path, data=data, headers=headers, method=method)
        try:
            with opener.open(request, timeout=timeout) as response:
                return response.status, response.headers.get("Content-Type", ""), response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.headers.get("Content-Type", "") if error.headers else "", error.read() or b""

    return call


def _data(status: int, raw: bytes) -> tuple[Any, str]:
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None, f"HTTP {status}"
    if 200 <= status < 300 and isinstance(payload, dict):
        return payload.get("data"), ""
    message = payload.get("message") if isinstance(payload, dict) else ""
    hint = "（The token for this conversation has been invalidated：The connection has been interrupted，Reopen the question window）" if status == 401 else ""
    return None, f"HTTP {status}：{message or ''}{hint}"


class ControlClient:
    """A session control.`http` It can be replaced with a fake one（Test）."""

    def __init__(self, *, http: HttpCall):
        self.http = http
        self._tools: list[dict[str, Any]] | None = None

    def tools(self) -> list[dict[str, Any]] | None:
        """Backend tool definitions；Could not be found None."""
        if self._tools is None:
            try:
                status, _, raw = self.http("GET", "/api/v1/ai/control/tools", None, TIMEOUT_SECS)
            except OSError:
                return None
            data, problem = _data(status, raw)
            tools = (data or {}).get("tools") if isinstance(data, dict) else None
            if problem or not isinstance(tools, list):
                return None
            self._tools = [tool for tool in tools if isinstance(tool, dict) and tool.get("name")]
        return self._tools

    def tool(self, name: str) -> dict[str, Any] | None:
        return next((tool for tool in self.tools() or [] if tool.get("name") == name), None)

    def call(self, name: str, arguments: dict[str, Any], *, page: int | None = None) -> ToolResult:
        tool = self.tool(name)
        if tool is None:
            return tool_error(f"No tools {name}")
        invokes = tool.get("invokes")
        if invokes:
            path, body = "/api/v1/ai/control/invoke", {"id": invokes, "args": arguments}
        elif name == "control_invoke":
            path, body = "/api/v1/ai/control/invoke", {"id": arguments.get("id"), "args": arguments.get("args") or {}}
        elif name == "control_write":
            path, body = "/api/v1/ai/control/write", {"path": arguments.get("path"), "value": arguments.get("value")}
        else:
            path, body = f"/api/v1/ai/control/{name.removeprefix('control_')}", {"path": arguments.get("path")}
        if path.endswith("/invoke") and page:
            body["turn"] = {"page": page}
        timeout = INVOKE_TIMEOUT_SECS if path.endswith("/invoke") else TIMEOUT_SECS
        try:
            status, _, raw = self.http("POST", path, body, timeout)
        except OSError as error:
            return tool_error(f"Unable to connect RetainPDF Backend：{error}")
        data, problem = _data(status, raw)
        if problem or not isinstance(data, dict):
            return tool_error(f"The control tree did not yield any results：{problem or 'The backend response is incorrect'}")
        result = ToolResult(text=str(data.get("text") or ""), is_error=bool(data.get("is_error")),
                            summary=str(data.get("summary") or ""), title=str(data.get("title") or ""),
                            meta=data["meta"] if isinstance(data.get("meta"), dict) else {})
        image = data.get("image")
        if isinstance(image, dict) and image.get("path"):
            return self._with_image(result, str(image["path"]), str(image.get("mime") or "image/jpeg"))
        return result

    def _with_image(self, result: ToolResult, path: str, mime: str) -> ToolResult:
        try:
            status, content_type, raw = self.http("GET", path, None, IMAGE_TIMEOUT_SECS)
        except OSError as error:
            return tool_error(f"Could not retrieve the image from this page：{error}")
        if status != 200:
            hint = "（This page hasn't been formatted yet，Or, this task may not have a translation PDF）" if b"not_ready" in raw else ""
            return tool_error(f"Could not retrieve the image from this page（HTTP {status}）{hint}")
        mime = content_type.split(";")[0].strip().lower() or mime
        if not mime.startswith("image/"):
            return tool_error(f"Could not retrieve the image from this page：The backend didn't return the image（{mime}）")
        if len(raw) > MAX_IMAGE_BYTES:
            return tool_error(f"The image on this page is too large（{len(raw) // 1024} KB），I didn't show it to you；Use read_pages Read the text.")
        result.images = [(mime, base64.b64encode(raw).decode("ascii"))]
        return result


def _spec(tool: dict[str, Any]) -> dict[str, Any]:
    return {"name": tool["name"], "description": tool.get("description") or "", "parameters": tool.get("input_schema") or {"type": "object"}}


def _control_title(name: str, arguments: dict[str, Any]) -> str:
    if name == "control_list":
        return f"What can be done?：{arguments.get('path') or '/'}"
    if name == "control_read":
        return f"Read {arguments.get('path') or ''}"
    if name == "control_invoke":
        return f"Adjust {arguments.get('id') or ''}"
    return f"Modify {arguments.get('path') or ''}"


class ControlBook:
    """Reading and Control Tools（`server.Tools`）：Four control tools，Here are three quick ways to add reading to your routine when you have time:；"First, give the materials" to `book`."""

    def __init__(self, control: ControlClient, book: BookTools | None):
        self.control = control
        self.book = book
        self._overview: str | None = None
        if book is not None:
            # Original text of "Control Tree" by David Foster, with numbered sentences；The accompanying context is also clearly marked，Consistent citation style（2026-11-30）
            book.use_sentences()
        names = [*CONTROL_TOOLS, *(("read_pages", "search_book", "view_page") if book is not None else ())]
        self._specs = [_spec(tool) for tool in control.tools() or [] if tool.get("name") in names]

    def specs(self) -> list[dict[str, Any]]:
        return self._specs

    def describe(self, name: str, arguments: dict[str, Any]) -> tuple[str, str]:
        kind = str((self.control.tool(name) or {}).get("kind") or "other")
        if name in CONTROL_TOOLS or self.book is None:
            return _control_title(name, arguments), kind
        return self.book.describe(name, arguments)[0], kind

    def run(self, name: str, arguments: dict[str, Any]) -> ToolResult:
        return self.control.call(name, arguments)

    def _control_overview(self) -> str:
        """The phrase "this book" in the system prompt：Acquire control of the tree /book/overview（I know the original text PDF How many pages are there in total, and which pages have been identified?，2026-11-30）；If the online version is unavailable, use the version built locally."""
        if self._overview is None:
            result = self.control.call("control_read", {"path": "/book/overview"})
            if not result.is_error and result.text.strip():
                self._overview = result.text
            else:
                return self.book.overview() if self.book is not None else ""
        return self._overview

    def __getattr__(self, name: str) -> Any:
        # warm,prefetch,background,carries_text：The materials for the book will be the same as before BookTools Take
        # overview：When a book is present, take control of the tree（When there are no books available, it behaves the same as before, without this attribute）
        if name == "overview" and self.__dict__.get("book") is not None:
            return self._control_overview
        if self.book is None or name.startswith("_"):
            raise AttributeError(name)
        return getattr(self.book, name)


class ControlMemory:
    """Two quick ways to access memory have been passed on to the control tree；The context of the conversation, and the source of this question, remain the same `memory.MemoryTools` of."""

    def __init__(self, control: ControlClient, memory: Any):
        self.control = control
        self.memory = memory
        self._specs = [_spec(tool) for tool in control.tools() or [] if tool.get("name") in MEMORY_SHORTCUTS]

    def specs(self) -> list[dict[str, Any]]:
        return self._specs

    def handles(self, name: str) -> bool:
        return name in MEMORY_SHORTCUTS

    def describe(self, name: str, arguments: dict[str, Any]) -> tuple[str, str]:
        return self.memory.describe(name, arguments)

    def run(self, name: str, arguments: dict[str, Any]) -> ToolResult:
        page = getattr(self.memory, "_turn", {}).get("page")
        return self.control.call(name, arguments, page=page if isinstance(page, int) else None)

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)
        return getattr(self.memory, name)


def make_control_tools(*, base_url: str, api_key: str, token: str, book: BookTools | None, memory: Any,
                       http: HttpCall | None = None) -> tuple[Any, Any] | None:
    """The bridge provided a token and access to the tool definitions：Return（Reading and control tools，Tools for Memory）；Otherwise None（Use the same method as before）."""
    if not token or not (base_url or http):
        return None
    control = ControlClient(http=http or default_http(base_url, api_key, token))
    if not control.tools():
        return None
    return ControlBook(control, book), (ControlMemory(control, memory) if memory is not None else None)


__all__ = ["CONTROL_SESSION_HEADER", "ControlBook", "ControlClient", "ControlMemory", "make_control_tools"]
