"""AI Control tree（2026-11-29 Phase 2）：The bridge handed over the token，The tools for reading and memorization are now handed over to the backend `/ai/control/*`；"Materials first" remains the same BookTools of.
The backend is fake（Replace http）."""
from __future__ import annotations

import base64
import json

from retainpdf_ask_agent.control import ControlBook
from retainpdf_ask_agent.control import make_control_tools

TOOLS = [
    {"name": "control_list", "description": "What can be done?", "input_schema": {"type": "object"}, "kind": "read", "read_only": True},
    {"name": "control_read", "description": "Read", "input_schema": {"type": "object"}, "kind": "read", "read_only": True},
    {"name": "control_invoke", "description": "Adjust", "input_schema": {"type": "object"}, "kind": "other", "read_only": False},
    {"name": "control_write", "description": "Modify", "input_schema": {"type": "object"}, "kind": "edit", "read_only": False},
    {"name": "read_pages", "description": "Read page", "input_schema": {"type": "object", "required": ["pages"]}, "kind": "read",
     "invokes": "book.read_pages", "read_only": True},
    {"name": "search_book", "description": "Find", "input_schema": {"type": "object"}, "kind": "search", "invokes": "book.search", "read_only": True},
    {"name": "view_page", "description": "View the image", "input_schema": {"type": "object"}, "kind": "fetch", "invokes": "book.page_image", "read_only": True},
    {"name": "remember", "description": "Record", "input_schema": {"type": "object"}, "kind": "other", "invokes": "memories.remember", "read_only": False},
    {"name": "search_memories", "description": "Search", "input_schema": {"type": "object"}, "kind": "search", "invokes": "memories.search", "read_only": True},
]


class FakeBackend:
    def __init__(self, replies=None):
        self.calls = []
        self.replies = replies or {}

    def __call__(self, method, path, body, timeout):
        self.calls.append((method, path, body, timeout))
        if path == "/api/v1/ai/control/tools":
            return 200, "application/json", json.dumps({"data": {"version": 1, "tools": TOOLS}}).encode()
        if path.endswith(".jpg?width=1000"):
            return 200, "image/jpeg", b"jpeg-bytes"
        reply = self.replies.get((path, (body or {}).get("id")), {"text": "Great", "is_error": False, "summary": "s", "title": "t"})
        if isinstance(reply, tuple):
            return reply
        return 200, "application/json", json.dumps({"data": reply}).encode()


class FakeBook:
    sentences = False

    def use_sentences(self):
        self.sentences = True

    def describe(self, name, arguments):
        return f"Local title {name}", "read"

    def overview(self):
        return "Table of Contents"


class FakeMemory:
    conversation_id = "conv-1"
    _turn = {"page": 7}

    def describe(self, name, arguments):
        return f"Memory {name}", "other"

    def context(self):
        return {"memory_text": "x"}


def _tools(backend, book=None, memory=None):
    return make_control_tools(base_url="", api_key="k", token="ctl-1", book=book, memory=memory, http=backend)


def test_tools_come_from_the_control_tree_and_calls_go_there():
    backend = FakeBackend({("/api/v1/ai/control/invoke", "book.read_pages"):
                           {"text": "=== No. 1 2 Page（1 Block）===", "is_error": False, "summary": "No. 1 2 Page 1 Block", "title": "Read chapter 1 2 Page"}})
    local = FakeBook()
    book, memory = _tools(backend, book=local, memory=FakeMemory())
    assert local.sentences, "The context provided in control mode is also numbered by sentence"
    assert [spec["name"] for spec in book.specs()] == ["control_list", "control_read", "control_invoke", "control_write",
                                                         "read_pages", "search_book", "view_page"]
    assert book.specs()[4]["parameters"] == {"type": "object", "required": ["pages"]}
    assert [spec["name"] for spec in memory.specs()] == ["remember", "search_memories"]
    # Card：As before, use local titles when reading，The title should include the "control tree"；"Materials first" remains the same BookTools of
    assert book.describe("read_pages", {"pages": [2]}) == ("Local title read_pages", "read")
    assert book.describe("control_list", {}) == ("What can be done?：/", "read")
    # The term "this book" in the system prompt refers to controlling the control tree /book/overview（I know the original text PDF How many pages are there in total?）；Take one, keep the other
    assert book.overview() == "Great"
    assert sum(1 for call in backend.calls if call[1] == "/api/v1/ai/control/read") == 1
    assert book.overview() == "Great" and sum(1 for call in backend.calls if call[1] == "/api/v1/ai/control/read") == 1
    # If the tree cannot be accessed remotely, use the local copy
    broken, _ = _tools(FakeBackend({("/api/v1/ai/control/read", None): (500, "application/json", b"{}")}), book=FakeBook(), memory=None)
    assert broken.overview() == "Table of Contents"
    result = book.run("read_pages", {"pages": [2]})
    assert (result.text, result.summary, result.title, result.is_error) == ("=== No. 1 2 Page（1 Block）===", "No. 1 2 Page 1 Block", "Read chapter 1 2 Page", False)
    method, path, body, _ = backend.calls[-1]
    assert (method, path, body) == ("POST", "/api/v1/ai/control/invoke", {"id": "book.read_pages", "args": {"pages": [2]}})
    # The source page for the question "记忆带"；The context for the conversation remains the same
    memory.run("remember", {"text": "Users prefer short answers", "scope": "user"})
    assert backend.calls[-1][2] == {"id": "memories.remember", "args": {"text": "Users prefer short answers", "scope": "user"}, "turn": {"page": 7}}
    assert memory.context() == {"memory_text": "x"} and memory.conversation_id == "conv-1"
    # Each of the four control tools corresponds to a specific interface；Revised version invoke I've been waiting for a long time（The backend needs to ask the user）
    book.run("control_list", {"path": "/book"})
    assert backend.calls[-1][1:3] == ("/api/v1/ai/control/list", {"path": "/book"})
    book.run("control_invoke", {"id": "book.revise_translation", "args": {"item_id": "p001-b0001"}})
    assert backend.calls[-1][1:3] == ("/api/v1/ai/control/invoke", {"id": "book.revise_translation", "args": {"item_id": "p001-b0001"}})
    assert backend.calls[-1][3] > 600
    book.run("control_write", {"path": "/settings/memory", "value": False})
    assert backend.calls[-1][1:3] == ("/api/v1/ai/control/write", {"path": "/settings/memory", "value": False})


def test_page_images_are_fetched_from_the_path_the_tree_gives():
    backend = FakeBackend({("/api/v1/ai/control/invoke", "book.page_image"): {
        "text": "No. 1 2 Image from the original page（Wide 1000 Pixel）.", "is_error": False, "summary": "Image", "title": "View第 2 Original image of the page",
        "image": {"path": "/api/v1/documents/doc-1/files/pages/2.jpg?width=1000", "mime": "image/jpeg"}}})
    book, _ = _tools(backend, book=FakeBook())
    result = book.run("view_page", {"page": 2})
    assert result.images == [("image/jpeg", base64.b64encode(b"jpeg-bytes").decode())]
    assert backend.calls[-1][:2] == ("GET", "/api/v1/documents/doc-1/files/pages/2.jpg?width=1000")


def test_without_a_book_only_the_control_tools_and_errors_reach_the_model():
    backend = FakeBackend({("/api/v1/ai/control/invoke", "book.read_pages"): (401, "application/json", b'{"message": "control session required"}')})
    book, memory = _tools(backend)
    assert memory is None
    assert [spec["name"] for spec in book.specs()] == ["control_list", "control_read", "control_invoke", "control_write"]
    assert book.describe("control_read", {"path": "/settings/memory"})[0] == "Read /settings/memory"
    try:
        book.overview
    except AttributeError:
        pass
    else:
        raise AssertionError("no book, no material")
    gone = book.run("read_pages", {"pages": [1]})
    assert gone.is_error and "HTTP 401" in gone.text and "Token invalidated" in gone.text


def test_no_token_or_no_tree_falls_back_to_the_old_tools():
    assert make_control_tools(base_url="http://127.0.0.1:1", api_key="k", token="", book=None, memory=None) is None

    def down(method, path, body, timeout):
        raise OSError("connection refused")

    assert make_control_tools(base_url="", api_key="k", token="ctl-1", book=None, memory=None, http=down) is None
    old_backend = lambda method, path, body, timeout: (404, "application/json", b'{"message": "not found"}')  # noqa: E731
    assert make_control_tools(base_url="", api_key="k", token="ctl-1", book=None, memory=None, http=old_backend) is None
    assert isinstance(_tools(FakeBackend())[0], ControlBook)
