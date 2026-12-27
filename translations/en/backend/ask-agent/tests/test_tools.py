"""Reading：Block from reader/regions Come，The page layout comes from the page layout interface. Whether or not the text and code context are extracted first（Background / That page / Table of Contents）、Three tools for bottom-up construction.
The backend is fake（A native HTTP Services, or replacements http_get）."""
from __future__ import annotations

import base64
import json
import threading
from http.server import BaseHTTPRequestHandler
from http.server import ThreadingHTTPServer

from retainpdf_ask_agent.tools import BookTools
from retainpdf_ask_agent.tools import make_book_tools


def _item(item_id, page, source, translated=None, *, sub_type="body", level=None, group=None, own=None, translated_page=None):
    item = {"item_id": item_id, "source": {"page": page, "text": source}, "translated": {"page": translated_page or page, "text": translated},
            "region_type": "text", "status": "translated" if translated else "source_only", "sub_type": sub_type}
    if level is not None:
        item["heading_level"] = level
    if group:
        item["continuation_group_id"] = group
    if own:
        item["translated_block_text"] = own
    return item


ITEMS = [
    _item("p001-b0000", 1, "Quantum Chemistry", "Quantum chemistry", sub_type="title", level=1),
    _item("p001-b0001", 1, "Page header", None, sub_type="header"),
    _item("p002-b0000", 2, "1 The Schrodinger Equation", "1 Schrödinger equation", sub_type="heading", level=2),
    _item("p002-b0001", 2, "The Hamiltonian operator is Hermitian.", "The Hamiltonian operator is Hermitian."),
    _item("p002-b0002", 2, "It has real eigenvalues and", "It has real eigenvalues，Furthermore, the eigenfunctions are orthogonal.", group="g1", own="It has real eigenvalues，And also"),
    _item("p002-b0003", 2, "E = mc^2", None, sub_type="display_formula"),
    _item("p003-b0000", 3, "orthogonal eigenfunctions.", "It has real eigenvalues，Furthermore, the eigenfunctions are orthogonal.", group="g1"),
    _item("p003-b0001", 3, "1.1 Time dependence", "1.1 With time", sub_type="heading", level=3),
    _item("p003-b0002", 3, "2", None, sub_type="page_number"),
    _item("p005-b0000", 5, "Last words.", "Conclusion."),
]

# Frontend（ask-context.ts of anchorPreamble）Source cited in the preceding question
ANCHOR_WITH_TEXT = "I am reading a book，No. 1 2 Page（Translation Column）.\n\nThe original text in this section：\nThe Hamiltonian operator is Hermitian.\n\n（RetainPDF Task job-1，Block p002-b0001，No. 1 2 Page）"
ANCHOR_NO_TEXT = "I am reading a book，No. 1 4 Page（Original Column）.\n\nThis area does not contain any recognizable text（This could be a scanned page, image, or formula），You can view this page.\n\n（RetainPDF Task job-1，No. 1 4 Page）"
JPEG = b"\xff\xd8\xff fake jpeg"


def _tools(items=None, *, document_id="doc1", pages=None):
    calls = []

    def http_get(path, timeout):
        calls.append(path)
        if path.endswith("/reader/regions"):
            return 200, "application/json", json.dumps({"code": 0, "data": {"items": items if items is not None else ITEMS}}).encode()
        for prefix, reply in (pages or {}).items():
            if path.startswith(prefix):
                return reply
        return 404, "application/json", json.dumps({"code": 404, "message": "not found"}).encode()

    return BookTools(job_id="job-1", document_id=document_id, http_get=http_get), calls


def test_which_questions_carry_text() -> None:
    tools, _ = _tools()
    assert tools.carries_text([ANCHOR_WITH_TEXT, "Is this translation correct?？"])
    assert tools.carries_text(["The passage I chose：\nHermitian", "What does this mean?"])
    assert tools.carries_text(["What does this mean?"], {"retainpdf": {"anchor": {"page": 2, "selection": "Hermitian"}}})
    assert not tools.carries_text([ANCHOR_NO_TEXT, "What is this page about?"])
    assert not tools.carries_text(["No. 1 5 What did the page talk about?？"])
    assert not tools.carries_text(["Question"], {"retainpdf": {"anchor": {"page": 2, "selection": "  "}}})


def test_background_for_a_question_with_text_is_small() -> None:
    tools, calls = _tools()
    context = tools.background([ANCHOR_WITH_TEXT, "Is this translation correct?？"])
    # The relevant section, and the corresponding sections on either side of the same page；The front-end part already includes the questions，Not repeated
    assert "The current week：1 The Schrodinger Equation（No. 1 2 Page）" in context.text
    assert "[p002-b0000]" in context.text and "[p002-b0002]" in context.text
    assert "[p002-b0001]" not in context.text and "[p002-b0003]" not in context.text
    assert context.images == [] and context.info["item_id"] == "p002-b0001"
    # The problem states that there are other pages：Also, please include that page
    other = tools.background([ANCHOR_WITH_TEXT, "And the 1st 5 Do the statements on the page have the same meaning?？"])
    assert "No. 1 5 Page（The problem mentions）" in other.text and "Conclusion." in other.text
    assert calls == ["/api/v1/jobs/job-1/reader/regions"]


def test_background_gives_up_when_the_book_cannot_be_read() -> None:
    def down(path, timeout):
        raise OSError("connection refused")

    tools = BookTools(job_id="job-1", http_get=down)
    assert tools.background([ANCHOR_WITH_TEXT, "Question"]) is None


def test_prefetch_for_a_question_without_text() -> None:
    tools, calls = _tools(pages={"/api/v1/documents/doc1/files/pages/4.jpg": (200, "image/jpeg", JPEG)})
    # The problem states that the answer is number 5 Page：Take that page
    page = tools.prefetch(["No. 1 5 What did the page talk about?？"])
    assert "No. 1 5 Page（The problem mentions）" in page.text and "Conclusion." in page.text and page.info["pages"] == [5]
    # The point is on a page without any text layer：Code to generate a screenshot，Prevent the model from being fine-tuned view_page
    scanned = tools.prefetch([ANCHOR_NO_TEXT, "What is this page about?"])
    assert scanned.images == [("image/jpeg", base64.b64encode(JPEG).decode())] and scanned.info["images"] == [4]
    assert calls[-1] == "/api/v1/documents/doc1/files/pages/4.jpg?width=1000"
    # There is no page number or indication of page location：Do not take，Rely on the index and tools
    assert tools.prefetch(["What is the book about?？"]) is None
    overview = tools.overview()
    assert overview.splitlines()[0] == "The number of books currently being read by users is: 5 Page（The page numbers are from the original text PDF Page numbers）."
    assert "- Quantum Chemistry ｜ Quantum chemistry —— No. 1 1 Page" in overview
    assert "  - 1 The Schrodinger Equation ｜ 1 Schrödinger equation —— No. 1 2 Page" in overview
    assert "    - 1.1 Time dependence ｜ 1.1 With time —— No. 1 3 Page" in overview


def test_read_pages_reads_several_pages_at_once() -> None:
    tools, _ = _tools()
    result = tools.run("read_pages", {"pages": [2, 3]})
    assert not result.is_error and result.summary == "No. 1 2 Page 4 Block，No. 1 3 Page 2 Block"
    assert "=== No. 1 2 Page（4 Block）===" in result.text and "[p002-b0001] Main text" in result.text
    assert "Original text：The Hamiltonian operator is Hermitian." in result.text and "Translation：The Hamiltonian operator is Hermitian." in result.text
    assert "[p002-b0003] Formula" in result.text and "Title（2 Level）" in result.text
    # Paragraphs that span multiple pages：If you have your own translation, use that one；The title page and page numbers are not included
    assert "Translation：It has real eigenvalues，And also\n" in result.text and "[p003-b0002]" not in result.text
    assert "Original text：" not in tools.run("read_pages", {"pages": [3], "side": "translated"}).text
    # Old style（One page）I also agree
    assert tools.run("read_page", {"page": 2}).summary == "No. 1 2 Page 4 Block"


def test_tool_errors_go_back_to_the_model() -> None:
    tools, _ = _tools()
    assert "1–5" in tools.run("read_pages", {"pages": [9]}).text
    assert tools.run("read_pages", {"pages": [0]}).is_error
    assert tools.run("read_pages", {"pages": [1, 2, 3, 4, 5, 6]}).is_error
    assert tools.run("read_pages", {}).is_error
    assert tools.run("outline", {}).is_error
    empty, _ = _tools([])
    assert "The text has not yet been recognized" in empty.run("read_pages", {"pages": [1]}).text


def test_search_hits_carry_the_section_and_the_whole_block() -> None:
    tools, _ = _tools()
    result = tools.run("search_book", {"query": "hermitian"})
    assert "No. 1 2 Page，1 The Schrodinger Equation [p002-b0001] Main text" in result.text
    assert "Original text：The Hamiltonian operator is Hermitian." in result.text and "Translation：The Hamiltonian operator is Hermitian." in result.text
    assert result.summary == ""hermitian"1 Location，1 Page"
    # Translate paragraphs that span multiple sections using the entire translated text as a search term
    both = tools.run("search_book", {"query": "Intrinsic Orthogonal"})
    assert "[p002-b0002]" in both.text and "[p003-b0000]" in both.text
    assert "Not found" in tools.run("search_book", {"query": "Dirac"}).text
    assert tools.run("search_book", {"query": "  "}).is_error
    limited = tools.run("search_book", {"query": "of", "limit": 1})
    assert "List the top 1 Location" in limited.text and "All pages in the book" in limited.text


def test_view_page_fetches_the_source_or_translated_page_image() -> None:
    items = [_item("p001-b0000", 5, "x", "y", translated_page=2)]
    tools, calls = _tools(items, pages={
        "/api/v1/documents/doc1/files/pages/5.jpg": (200, "image/jpeg", JPEG),
        "/api/v1/jobs/job-1/files/pages/2.jpg": (409, "application/json", b'{"message":"page not ready","error":{"details":{"reason":"not_ready"}}}'),
    })
    source = tools.run("view_page", {"page": 5})
    assert not source.is_error and source.images == [("image/jpeg", base64.b64encode(JPEG).decode())]
    assert calls[-1] == "/api/v1/documents/doc1/files/pages/5.jpg?width=1000"
    # The page number for each task is taken from the corresponding page in the translated document
    translated = tools.run("view_page", {"page": 5, "side": "translated"})
    assert translated.is_error and "Not yet organized" in translated.text and calls[-1].startswith("/api/v1/jobs/job-1/files/pages/2.jpg")
    # I don't know the book number：Could not retrieve the original page，View the task page
    no_doc, calls = _tools(items, document_id="")
    assert no_doc.run("view_page", {"page": 5}).is_error and calls[-1].startswith("/api/v1/jobs/job-1/files/pages/2.jpg")


class FakeBackend(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        self.server.seen.append((self.path, self.headers.get("x-api-key")))  # type: ignore[attr-defined]
        body = json.dumps({"code": 0, "data": {"items": ITEMS}}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def test_real_http_sends_the_key_and_reports_a_backend_that_is_down() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeBackend)
    server.seen = []  # type: ignore[attr-defined]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        tools = make_book_tools(job_id="merged-doc-abc", document_id="doc", base_url=base, api_key="agent-key")
        assert tools is not None and "Hamilton operator" in tools.run("read_pages", {"pages": [2]}).text
        assert server.seen == [("/api/v1/jobs/merged-doc-abc/reader/regions", "agent-key")]  # type: ignore[attr-defined]
    finally:
        server.shutdown()
        server.server_close()
    down = make_book_tools(job_id="job-1", document_id="", base_url=base, api_key="k")
    result = down.run("search_book", {"query": "x"})
    assert result.is_error and "Unable to connect" in result.text
    assert down.overview() == ""
    # No book, incorrect address：No tools provided
    assert make_book_tools(job_id="", document_id="", base_url=base, api_key="k") is None
    assert make_book_tools(job_id="job/../x", document_id="", base_url=base, api_key="k") is None
    assert make_book_tools(job_id="job-1", document_id="", base_url="ftp://x", api_key="k") is None


def test_in_control_mode_the_prefetched_text_numbers_sentences_and_says_how_to_cite() -> None:
    """Control Mode（2026-11-30）：The original text provided with the context is marked according to the segmentation positions provided by the backend ⟨n⟩，The entire formula；The following provides the citation format. If the location cannot be found, it will not be cited."""
    from retainpdf_ask_agent.tools import CITE_HINT, number_sentences

    items = [
        _item("p002-b0001", 2, "Waves interfere. Particles do not.", "Wave interference. Particles do not."),
        _item("p002-b0003", 2, "a = b. C = d.", None, sub_type="display_formula"),
    ]
    spans = {"p002-b0001": [[0, 16], [17, 34]], "p002-b0003": [[0, 6], [7, 13]]}

    def with_spans(path, timeout):
        if path.endswith("/reader/sentences"):
            return 200, "application/json", json.dumps({"code": 0, "data": {"version": "sentences.v1", "items": spans}}).encode()
        return 200, "application/json", json.dumps({"code": 0, "data": {"items": items}}).encode()

    tools = BookTools(job_id="job-1", http_get=with_spans)
    tools.use_sentences()
    page = tools.prefetch(["No. 1 2 What did the page talk about?？"])
    assert "Original text：⟨1⟩Waves interfere. ⟨2⟩Particles do not." in page.text
    assert "Original text：a = b. C = d." in page.text, "Complete formula reference，Unlabeled"
    assert "Translation：Wave interference. Particles do not." in page.text
    assert page.text.endswith(f"{CITE_HINT}\n【This is the end of the context.】")

    plain, _ = _tools(items)
    assert "⟨1⟩" not in plain.prefetch(["No. 1 2 What did the page talk about?？"]).text and CITE_HINT not in plain.prefetch(["No. 1 2 What did the page talk about?？"]).text
    # The position and text are misaligned（The book has just been revised）Do not label
    assert number_sentences("Short.", [[0, 3], [4, 99]]) == "Short."
