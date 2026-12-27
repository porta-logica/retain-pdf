"""Self-contained agent Reading（Use only standard libraries）：The person at the back is reading the book that is currently being read.

Bridge gave [him/her] a handshake agent Book（Task number，Combine reading tasks virtually `merged-…` Also works）Backend address and a readable key（Environment variables，See `__main__.py`）.

**Please provide the materials first，For common issues, no tools are required**（2026-11-25 User："Too many tools are being used."，"No direct route"；11-26："It's not ideal to just unilaterally declare something dead."——
The tool is always provided，Use the model to generate images based on the given prompts，Do not delete the problem-solving tool from the code）.`carries_text(...)` Determine whether this question contains any characters，Used only for picking out which material：

- With text（Selected word, and the original translated text provided on the front）：`background(...)` Add the specified sections, as well as one section before and one section after on the same page；The problem states, "In the problem..." N "If you only want one page, then just take that page."
  The maximum waiting time is when the book has not been retrieved yet 1.5 Second，If you can't get it, don't bring it.
- Blank（Tap on the blank space, scan the page, and answer the entire book）：`prefetch(...)` The page where the questions are asked（Or, the page number mentioned in the question；No text layer, only illustrations）.
- `overview()`：Page numbers and a table of contents up to two levels deep，Add to the system prompt.

The tools are coarse-grained and sufficient for a single use，Only read：

- `read_pages(pages, side?)`：How many pages should I read at a time?（Block number, original text, translation for each block）.
- `search_book(query, limit?)`：Find all instances of the word "全书" in the book，Each hit, along with the corresponding section and the entire translated text（Can directly answer，No need to read it again）.
- `view_page(page, side?)`：One-page diagram（When the formulas and charts are difficult to read），Show the picture to the model.

All the book fragments come from `GET /jobs/{job_id}/reader/regions`（The same document used on the reading page，Page numbers and reading pages must match），When first used, take it once and keep it within the process
（As soon as the conversation starts, I'll first get it in the background）；The diagram is from `GET /documents/{id}/files/pages/{page}.jpg`（Original text）,`GET /jobs/{job_id}/files/pages/{page}.jpg`（Translation）.
Tool Error（Incorrect page number, backend not enabled, this page is not yet formatted）Don't give up：Provide a brief explanation for the model（`ToolResult.is_error`），It will decide what to do.
"""
from __future__ import annotations

import base64
import json
import re
import threading
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from dataclasses import field
from typing import Any, Callable

# Header, footer, page numbers：Skip page, skip search
SKIP_SUB_TYPES = frozenset({"header", "footer", "page_header", "page_footer", "page_number"})
HEADING_SUB_TYPES = frozenset({"title", "heading"})
# What is the maximum number of characters allowed in a single tool result?（Extremely truncated，Tell the model）
MAX_PAGE_CHARS = 12_000
MAX_READ_CHARS = 24_000
MAX_READ_PAGES = 5
MAX_SEARCH_CHARS = 12_000
DEFAULT_SEARCH_LIMIT = 6
MAX_SEARCH_LIMIT = 12
HIT_SOURCE_CHARS = 600
HIT_TRANSLATED_CHARS = 500
# Directory in the system prompt
MAX_OVERVIEW_CHARS = 3_000
MAX_OVERVIEW_ENTRIES = 60
# Automatically retrieves the context before each question
NEIGHBOR_BLOCKS = 3
MAX_NEIGHBOR_CHARS = 1_200
MAX_ANCHOR_CHARS = 4_000
MAX_PREFETCH_PAGE_CHARS = 6_000
MAX_MENTIONED_PAGES = 2
# Background on the issue of text：One on each side，What is the maximum number of characters per piece?；The maximum waiting time before you can pick up the book
BACKGROUND_NEIGHBORS = 1
MAX_BACKGROUND_BLOCK_CHARS = 500
MAX_BACKGROUND_PAGE_CHARS = 4_000
BACKGROUND_WAIT_SECS = 1.5
# The words preceding the question on the front end（frontend/packages/reader/src/ask/ask-context.ts of anchorPreamble；2026-11-26 Previously, in acp-adapter.ts of anchorPromptBlocks）
TEXT_MARKERS = ("The passage I chose：", "The original text in this section：", "The translation of this section：")
# The original text, provided in context, for each control mode is numbered by sentence ⟨n⟩（The sentence position is obtained from the backend `reader/sentences`，Compatible with the "Control Tree" reading material），Followed by this sentence（And control the tree CITE_HINT Exactly the same）
CITE_HINT = ("（When referring to content from the book in the answer，Write the source after that sentence：[[Section number#Period]]，For example [[p012-b0003#2]]——Copy the section number as written within the brackets，"
             "The period is present in the original text ⟨n⟩ of n；Write several consecutive sentences #2-4，Just write the paragraph number for the entire text，Several paragraphs written side-by-side. Just quote the paragraph I read here，Do not number.）")
# These are complete blocks of text，No punctuation marks（Just like a control tree）
WHOLE_BLOCK_KINDS = frozenset({"Formula", "Table", "Image", "Code"})
PAGE_IMAGE_WIDTH = 1000
# What is the maximum size for an image?（Anthropic One image 5 MB Cap，base64 Three times larger）
MAX_IMAGE_BYTES = 3_500_000
REGIONS_TIMEOUT_SECS = 60
IMAGE_TIMEOUT_SECS = 90
ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,200}$")
# Frontend（frontend/packages/reader/src/ask/ask-context.ts of anchorPreamble；2026-11-26 Previously, in acp-adapter.ts of anchorPromptBlocks）The source mentioned in the first question，The last line is
# "（RetainPDF Task <Task>，Block <Block>，No. 1 <Page> Page）"；After the front-end, I will... `_meta.retainpdf.anchor` You can just give it to me directly, no need to spell it out
ANCHOR_MARKER_RE = re.compile(r"（RetainPDF Task ([A-Za-z0-9_.:-]+)(?:，Block ([A-Za-z0-9_.:-]+))?，No. 1 (\d{1,5}) Page）")
PAGE_MENTION_RE = re.compile(r"No. 1\s*(\d{1,5})\s*Page|\bpages?\s*(\d{1,5})\b|\bp\.\s*(\d{1,5})\b", re.IGNORECASE)

# (Status Code, Content-Type, Content)；Unable to throw OSError
HttpGet = Callable[[str, float], tuple[int, str, bytes]]


@dataclass
class ToolResult:
    """The outcome of a single tool call：`text` For the model，`images` Yes (MIME, base64) Follow the instructions given to the model，`summary` This is a sentence intended for users to see（ACP Tool Card），
    `meta` Give the card to the front-end."""

    text: str
    images: list[tuple[str, str]] = field(default_factory=list)
    is_error: bool = False
    summary: str = ""
    # Put in ACP `tool_call_update` of `_meta.retainpdf` These things（2026-11-26：`remember` of `{"memory": {...}}`）
    meta: dict[str, Any] = field(default_factory=dict)
    # New title for the tool card（The tree calculation is complete，2026-11-29："Change the 1st 12 "Translation of the Page"）；Nothing changes in the void
    title: str = ""


@dataclass
class Prefetch:
    """Automatically retrieves the context before each question：`text` Place user messages at the top of the list，`images` It's an image of a page that doesn't have any text on it，`info` Record the amount used（What did you take?）."""

    text: str
    images: list[tuple[str, str]] = field(default_factory=list)
    info: dict[str, Any] = field(default_factory=dict)


def tool_error(text: str) -> ToolResult:
    return ToolResult(text=text, is_error=True, summary=text[:200])


TOOL_SPECS: list[dict[str, Any]] = [
    {
        "name": "read_pages",
        "description": "Number of pages to read in one sitting（Maximum 5 Page）：Page and block number, type, original text, and translation for each block（In the order of reading，Header, footer, and page numbers are not included in the word count）."
                       "The page numbers are from the original text PDF Page numbers，From 1 Start（Same as what is displayed on the reading page）. Read one page at a time，Don't adjust it page by page."
                       "side Simply provide the original text（source）Or, simply, the translation（translated）At that time，All are required.",
        "parameters": {
            "type": "object",
            "properties": {
                "pages": {"type": "array", "items": {"type": "integer", "minimum": 1}, "minItems": 1, "maxItems": MAX_READ_PAGES,
                          "description": "Page number list，From 1 Start"},
                "side": {"type": "string", "enum": ["both", "source", "translated"], "description": "Do you want the original text, the translation, or both?，Default both"},
            },
            "required": ["pages"],
            "additionalProperties": False,
        },
    },
    {
        "name": "search_book",
        "description": "Find the word in both the original and translated text of the entire book（Case-insensitive；The words separated by spaces must all appear in the same block）."
                       "Each correct translation should include the page number, the paragraph number, the original text and the translated text，Generally, it's sufficient to provide a direct answer，Don't read the pages anymore."
                       "I don't know what page to use it on；Try saying, "I can't find the word, so I'll try using the original or the translated version instead."",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "The word or phrase to search for"},
                "limit": {"type": "integer", "minimum": 1, "maximum": MAX_SEARCH_LIMIT, "description": f"Maximum of a few lines，Default {DEFAULT_SEARCH_LIMIT}"},
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
    {
        "name": "view_page",
        "description": "View one page of the image（JPEG）：The text in the formulas, diagrams, and tables is unreadable，Or, when checking the layout, use；The image takes up a lot of space."
                       "side=source View the original page（Default），side=translated The translated page, as it appears after typesetting.",
        "parameters": {
            "type": "object",
            "properties": {
                "page": {"type": "integer", "minimum": 1, "description": "Original text PDF Page numbers，From 1 Start"},
                "side": {"type": "string", "enum": ["source", "translated"], "description": "Original page or translated page?，Default source"},
            },
            "required": ["page"],
            "additionalProperties": False,
        },
    },
]

# ACP Tool card kind
TOOL_KINDS = {"read_pages": "read", "search_book": "search", "view_page": "fetch"}


def tool_title(name: str, arguments: dict[str, Any]) -> str:
    """Title for the tool card displayed to users."""
    if name == "read_pages":
        pages = arguments.get("pages")
        pages = pages if isinstance(pages, list) else [arguments.get("page")]
        return f"Read chapter 1 {','.join(str(page) for page in pages[:MAX_READ_PAGES])} Page"
    if name == "search_book":
        return f"Look for " in the book{str(arguments.get('query') or '')[:40]}""
    if name == "view_page":
        return f"View第 {arguments.get('page')} Page{'Translation' if arguments.get('side') == 'translated' else 'Original text'}Image"
    return name


def default_http_get(base_url: str, api_key: str) -> HttpGet:
    """Standard library GET：With `X-API-Key`；Not using system proxy（The backend uses the localhost loopback address）."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def get(path: str, timeout: float) -> tuple[int, str, bytes]:
        request = urllib.request.Request(base_url.rstrip("/") + path, headers={"X-API-Key": api_key, "Accept": "*/*"})
        try:
            with opener.open(request, timeout=timeout) as response:
                return response.status, response.headers.get("Content-Type", ""), response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.headers.get("Content-Type", "") if error.headers else "", error.read() or b""

    return get


def _error_message(status: int, body: bytes) -> str:
    try:
        payload = json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return f"HTTP {status}"
    message = payload.get("message") if isinstance(payload, dict) else None
    reason = ((payload.get("error") or {}).get("details") or {}).get("reason") if isinstance(payload, dict) else None
    return f"HTTP {status}：{message or ''}{f'（{reason}）' if reason else ''}"


def _clip(text: str, limit: int) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


class BookTools:
    """Read a book.`http_get` It can be replaced with a fake one（Test）."""

    def __init__(self, *, job_id: str, document_id: str = "", http_get: HttpGet):
        if not ID_RE.match(job_id or ""):
            raise ValueError("job_id is not a valid id")
        self.job_id = job_id
        self.document_id = document_id if ID_RE.match(document_id or "") else ""
        self.http_get = http_get
        self._items: list[dict[str, Any]] | None = None
        self._index: dict[str, int] = {}
        self._lock = threading.Lock()
        self._overview: str | None = None
        self._ready = threading.Event()
        self._warming = False
        # Control Mode：The original text with context, numbered by sentence（`use_sentences` Open；If the starting position of the cut cannot be determined, do not mark it）
        self.sentences = False
        self._spans: dict[str, list[list[int]]] = {}

    def use_sentences(self) -> None:
        """Control Mode（2026-11-30）：The original text with context, marked by sentence ⟨n⟩，Later, we will teach the model how to generate the correct output."""
        self.sentences = True

    def _cite_hint(self) -> str:
        return f"\n{CITE_HINT}" if self.sentences else ""

    # For the core ----------------------------------------------------------------

    def specs(self) -> list[dict[str, Any]]:
        return TOOL_SPECS

    def describe(self, name: str, arguments: dict[str, Any]) -> tuple[str, str]:
        return tool_title(name, arguments), TOOL_KINDS.get(name, "other")

    def run(self, name: str, arguments: dict[str, Any]) -> ToolResult:
        try:
            if name in ("read_pages", "read_page"):
                return self.read_pages(_pages(arguments), str(arguments.get("side") or "both"))
            if name == "search_book":
                return self.search_book(str(arguments.get("query") or ""), arguments.get("limit"))
            if name == "view_page":
                return self.view_page(_page(arguments.get("page")), str(arguments.get("side") or "source"))
            return tool_error(f"No tools {name}；Can be used for read_pages,search_book,view_page.")
        except ToolInputError as error:
            return tool_error(str(error))
        except OSError as error:
            return tool_error(f"Unable to connect RetainPDF Backend：{error}")
        except ValueError as error:
            return tool_error(f"The data returned from the backend is unreadable：{error}")

    def warm(self) -> None:
        """As soon as the conversation started, I immediately retrieved the relevant sections of the book from the background，Question 1 does not need to wait（If I can't get it, then that's fine，Notify me when needed）."""
        self._warming = True
        try:
            self.items()
        except Exception:  # noqa: BLE001
            pass
        finally:
            self._ready.set()

    def carries_text(self, texts: list[str], meta: Any = None) -> bool:
        """This question has no words：`_meta.retainpdf.anchor` Inside, you'll find the selected word or the original translation of that specific section，Alternatively, the front-end code included these explanations before the problem."""
        anchor = ((meta or {}).get("retainpdf") or {}).get("anchor") if isinstance(meta, dict) else None
        if isinstance(anchor, dict) and any(str(anchor.get(key) or "").strip() for key in
                                            ("selection", "source_text", "translated_text", "sourceText", "translatedText")):
            return True
        return any(marker in (text or "") for text in texts for marker in TEXT_MARKERS)

    def background(self, texts: list[str], meta: Any = None) -> Prefetch | None:
        """Some background information on the issue of text（Not providing the model with tools）：The relevant section, and the corresponding sections on either side of the same page；The problem states, "In the problem..." N "If you only want one page, then just take that page."
        The book hasn't been retrieved yet, so I'm waiting `BACKGROUND_WAIT_SECS` Second，If not found None（Please answer as usual）."""
        if self._items is None:
            if not self._warming:
                threading.Thread(target=self.warm, daemon=True).start()
            if not self._ready.wait(BACKGROUND_WAIT_SECS) or self._items is None:
                return None
        anchor = _anchor_from_meta(meta) or _anchor_from_texts(texts, self.job_id)
        sections: list[str] = []
        info: dict[str, Any] = {"pages": [], "blocks": 0}
        index = self._index.get(str((anchor or {}).get("item_id") or ""))
        if index is not None:
            sections.append(self._around(index, info, neighbors=BACKGROUND_NEIGHBORS, block_chars=MAX_BACKGROUND_BLOCK_CHARS,
                                         include_anchor=False))
        for page in _mentioned_pages(texts, anchor):
            text, count = self._page_text(page, "both", MAX_BACKGROUND_PAGE_CHARS)
            if count:
                sections.append(f"No. 1 {page} Page（The problem mentions）：\n{text}")
                info["pages"].append(page)
                info["blocks"] += count
        body = "\n\n".join(section for section in sections if section)
        if not body:
            return None
        return Prefetch(text=f"[RetainPDF Background taken from the book（Automatically attach，The page numbers correspond to the page numbers in the original text）】\n{body}{self._cite_hint()}\n【Background – This is all there is】", info=info)

    def overview(self) -> str:
        """The phrase "this book" in the system prompt：Page numbers and a table of contents up to two levels. If the book cannot be retrieved, return an empty string."""
        if self._overview is None:
            try:
                self._overview = self._build_overview()
            except Exception:  # noqa: BLE001 - Even if the backend is not running, the system should still respond appropriately，The tool will generate an error later
                return ""
        return self._overview

    def prefetch(self, texts: list[str], meta: Any = None) -> Prefetch | None:
        """Before asking, make sure you have the appropriate context based on the location of the question（Retrieve code，Not a model tuning tool）.`texts` These are several paragraphs from the question（The source of the problem is on the front end, and the solution is at the end），
        `meta` Yes `session/prompt` of `_meta`. Unable to identify the location, there are no page numbers mentioned in the problem None。"""
        anchor = _anchor_from_meta(meta) or _anchor_from_texts(texts, self.job_id)
        mentioned = _mentioned_pages(texts, anchor)
        if not anchor and not mentioned:
            return None
        try:
            self.items()
        except (ToolInputError, OSError, ValueError):
            return None
        sections: list[str] = []
        images: list[tuple[str, str]] = []
        info: dict[str, Any] = {"pages": [], "blocks": 0}
        empty_pages: list[int] = []
        if anchor:
            index = self._index.get(str(anchor.get("item_id") or ""))
            page = anchor.get("page")
            if index is not None:
                sections.append(self._around(index, info))
            elif isinstance(page, int) and page >= 1:
                text, count = self._page_text(page, "both", MAX_PREFETCH_PAGE_CHARS)
                sections.append(f"No. 1 {page} Page（The page where the questions are asked）：\n{text}" if count else "")
                info["pages"].append(page)
                info["blocks"] += count
                if not count:
                    empty_pages.append(page)
        for page in mentioned:
            text, count = self._page_text(page, "both", MAX_PREFETCH_PAGE_CHARS)
            info["pages"].append(page)
            info["blocks"] += count
            if count:
                sections.append(f"No. 1 {page} Page（The problem mentions）：\n{text}")
            elif page <= self.page_count() or not self.page_count():
                empty_pages.append(page)
        for page in empty_pages[:1]:
            result = self.view_page(page, "source")
            if not result.is_error:
                images.extend(result.images)
                sections.append(f"No. 1 {page} The page does not have any text layers（Scan page, full-page image），Here is the original image from this page.")
                info["images"] = [page]
        body = "\n\n".join(section for section in sections if section)
        if not body:
            return None
        return Prefetch(text=f"[RetainPDF Context extracted from the book（Automatically attach，The page numbers correspond to the page numbers in the original text）】\n{body}{self._cite_hint()}\n【This is the end of the context.】",
                        images=images, info=info)

    # Book block ----------------------------------------------------------------

    def items(self) -> list[dict[str, Any]]:
        with self._lock:
            if self._items is None:
                status, _, body = self.http_get(f"/api/v1/jobs/{self.job_id}/reader/regions", REGIONS_TIMEOUT_SECS)
                if status != 200:
                    raise ToolInputError(f"I can't access the content of this book（{_error_message(status, body)}）")
                payload = json.loads(body.decode("utf-8"))
                items = ((payload.get("data") or {}).get("items")) if isinstance(payload, dict) else None
                self._items = [item for item in items or [] if isinstance(item, dict)]
                self._index = {str(item.get("item_id")): index for index, item in enumerate(self._items)}
                if self.sentences:
                    self._spans = self._load_spans()
            return self._items

    def _load_spans(self) -> dict[str, list[list[int]]]:
        """Position of the cut-off for each original text（Code point index）；Not found（The backend is too old and is experiencing errors）I will not use periods."""
        try:
            status, _, body = self.http_get(f"/api/v1/jobs/{self.job_id}/reader/sentences", REGIONS_TIMEOUT_SECS)
            if status != 200:
                return {}
            payload = json.loads(body.decode("utf-8"))
            items = ((payload.get("data") or {}).get("items")) if isinstance(payload, dict) else None
            return {str(key): value for key, value in (items or {}).items() if isinstance(value, list)}
        except (OSError, ValueError):
            return {}

    def _lines(self, item: dict[str, Any], side: str, seen: set[str], limit: int, marker: str = "") -> list[str]:
        return _block_lines(item, side, seen, limit, marker, spans=self._spans.get(str(item.get("item_id"))))

    def page_count(self) -> int:
        return max((_source_page(item) for item in self.items()), default=0)

    def _check_page(self, page: int) -> None:
        count = self.page_count()
        if count == 0:
            raise ToolInputError("The text in this book has not yet been recognized（Unreadable block），Can be used view_page See the image.")
        if page > count:
            raise ToolInputError(f"There is no item number {page} Page：This book has pages with text on them: 1–{count}.")

    def _heading_before(self, index: int) -> dict[str, Any] | None:
        items = self.items()
        for position in range(index, -1, -1):
            if _is_heading(items[position]):
                return items[position]
        return None

    def _around(self, index: int, info: dict[str, Any], *, neighbors: int = NEIGHBOR_BLOCKS,
                block_chars: int = MAX_NEIGHBOR_CHARS, include_anchor: bool = True) -> str:
        """The section where the question was asked, and the surrounding sections on the same page，The corresponding period.`include_anchor=False`：The front end already includes，Provide only the before and after."""
        items = self.items()
        anchor = items[index]
        page = _source_page(anchor)
        same_page = [position for position, item in enumerate(items)
                     if _source_page(item) == page and item.get("sub_type") not in SKIP_SUB_TYPES]
        where = same_page.index(index) if index in same_page else 0
        window = same_page[max(0, where - neighbors): where + neighbors + 1] or [index]
        if not include_anchor:
            window = [position for position in window if position != index]
        heading = self._heading_before(index)
        title = _clip(_source_text(heading), 120) if heading else ""
        where_text = f"No. 1 {page} Page{f'，The current week：{title}（No. 1 {_source_page(heading)} Page）' if heading else ''}"
        if not include_anchor:
            if not window:
                return f"{where_text}." if heading else ""
            lines = [f"{where_text}. Regarding the "question" area, both before and after（Same page）："]
        else:
            lines = [f"{where_text}.▶ That's the question mark，The two adjacent blocks are from the same page："]
        seen: set[str] = set()
        for position in window:
            item = items[position]
            limit = MAX_ANCHOR_CHARS if position == index else block_chars
            lines.append("")
            lines.extend(self._lines(item, "both", seen, limit, marker="▶ " if position == index else ""))
        info["pages"].append(page)
        info["blocks"] += len(window)
        info["item_id"] = anchor.get("item_id")
        return "\n".join(lines)

    def _page_text(self, page: int, side: str, budget: int) -> tuple[str, int]:
        blocks = [item for item in self.items() if _source_page(item) == page and item.get("sub_type") not in SKIP_SUB_TYPES]
        seen: set[str] = set()
        lines: list[str] = []
        for item in blocks:
            lines.append("")
            lines.extend(self._lines(item, side, seen, MAX_ANCHOR_CHARS))
        text = "\n".join(lines).strip()
        if len(text) > budget:
            text = text[:budget] + "\n……（The following page was cut off）"
        return text, len(blocks)

    def _build_overview(self) -> str:
        items = self.items()
        count = self.page_count()
        if not items:
            return ""
        headings = [item for item in items if _is_heading(item) and _source_text(item)]
        if len(headings) > MAX_OVERVIEW_ENTRIES:
            headings = [item for item in headings if _level(item) <= 2]
        if len(headings) > MAX_OVERVIEW_ENTRIES:
            headings = [item for item in headings if _level(item) <= 1] or headings
        lines = [f"The number of books currently being read by users is: {count} Page（The page numbers are from the original text PDF Page numbers）."]
        if headings:
            lines.append("Table of Contents（Title ｜ Translation —— What page is this?）：")
            for item in headings:
                source = _clip(_source_text(item), 90)
                translated = _clip(_translated_text(item, set()), 60)
                lines.append(f"{'  ' * (min(_level(item), 3) - 1)}- {source}{f' ｜ {translated}' if translated and translated != source else ''}"
                             f" —— No. 1 {_source_page(item)} Page")
        text = "\n".join(lines)
        if len(text) > MAX_OVERVIEW_CHARS:
            text = text[:MAX_OVERVIEW_CHARS] + "\n……（Table of contents is too long，The rest follows）"
        return text

    # Tools ----------------------------------------------------------------

    def read_pages(self, pages: list[int], side: str) -> ToolResult:
        if side not in ("both", "source", "translated"):
            raise ToolInputError("side If both,source Or translated")
        for page in pages:
            self._check_page(page)
        budget = min(MAX_PAGE_CHARS, MAX_READ_CHARS // len(pages))
        parts: list[str] = []
        counts: list[str] = []
        for page in pages:
            text, count = self._page_text(page, side, budget)
            parts.append(f"=== No. 1 {page} Page（{count} Block）===\n{text or 'No text block（It could be a full-page image or a blank page），To see if it works, you can view_page.'}")
            counts.append(f"No. 1 {page} Page {count} Block")
        return ToolResult(text="\n\n".join(parts), summary="，".join(counts))

    def search_book(self, query: str, limit: Any = None) -> ToolResult:
        terms = [term.casefold() for term in query.split() if term.strip()]
        if not terms:
            raise ToolInputError("query It cannot be empty")
        try:
            limit = max(1, min(MAX_SEARCH_LIMIT, int(limit))) if limit is not None else DEFAULT_SEARCH_LIMIT
        except (TypeError, ValueError):
            limit = DEFAULT_SEARCH_LIMIT
        hits = []
        for index, item in enumerate(self.items()):
            if item.get("sub_type") in SKIP_SUB_TYPES:
                continue
            source = _source_text(item)
            own = _translated_text(item, set())
            # Paragraphs that span multiple blocks should also be translated for the entire paragraph（The word might be located in a different chunk within the same paragraph）
            whole = str((item.get("translated") or {}).get("text") or "").strip()
            translated = own if all(term in own.casefold() for term in terms) or not whole else whole
            if all(term in f"{source}\n{own}\n{whole}".casefold() for term in terms):
                hits.append((index, item, source, translated))
        if not hits:
            return ToolResult(text=f""{query}」。 We can either rephrase the original text or the translation and then look for another option，Or, you can simply read the relevant pages based on the table of contents.",
                              summary=f""{_clip(query, 40)}"Not found"")
        pages = sorted({_source_page(item) for _, item, _, _ in hits})
        lines = [f""{query}"Found" {len(hits)} Location（{len(pages)} Page）{f'，List the top {limit} Location' if len(hits) > limit else ''}："]
        size = len(lines[0])
        shown = 0
        for index, item, source, translated in hits[:limit]:
            heading = self._heading_before(index)
            section = f"，{_clip(_source_text(heading), 80)}" if heading and heading is not item else ""
            entry = [f"\nNo. 1 {_source_page(item)} Page{section} [{item.get('item_id')}] {_kind(item)}"]
            if source:
                entry.append(f"Original text：{_window(source, terms, HIT_SOURCE_CHARS)}")
            if translated:
                entry.append(f"Translation：{_window(translated, terms, HIT_TRANSLATED_CHARS)}")
            block = "\n".join(entry)
            if size + len(block) > MAX_SEARCH_CHARS and shown:
                break
            lines.append(block)
            size += len(block)
            shown += 1
        if len(hits) > shown:
            lines.append(f"\nAll pages in the book：{', '.join(str(page) for page in pages[:80])}{' ……' if len(pages) > 80 else ''}")
        return ToolResult(text="\n".join(lines), summary=f""{_clip(query, 40)}"{len(hits)} Location，{len(pages)} Page")

    def view_page(self, page: int, side: str) -> ToolResult:
        if side not in ("source", "translated"):
            raise ToolInputError("side If source（Original page）Or translated（Translation Page）")
        label = f"No. 1 {page} Page{'Translation' if side == 'translated' else 'Original text'}"
        if side == "source" and self.document_id:
            path = f"/api/v1/documents/{self.document_id}/files/pages/{page}.jpg?width={PAGE_IMAGE_WIDTH}"
        else:
            # The page number for each task is taken from the corresponding page in the translated document（The task only involved translating a portion of the pages, and the original page numbers do not match）。 If the book number is unknown, the original page cannot be retrieved，Translation page
            if side == "source":
                label = f"No. 1 {page} Page translation（I was unable to obtain the original page illustrations for this book）"
            path = f"/api/v1/jobs/{self.job_id}/files/pages/{self._translated_page(page)}.jpg?width={PAGE_IMAGE_WIDTH}"
        status, content_type, body = self.http_get(path, IMAGE_TIMEOUT_SECS)
        if status != 200:
            hint = "（This page hasn't been formatted yet，Or, this task may not have a translation PDF）" if b"not_ready" in body else ""
            return tool_error(f"Not found{label}The picture：{_error_message(status, body)}{hint}")
        mime = content_type.split(";")[0].strip().lower() or "image/jpeg"
        if not mime.startswith("image/"):
            return tool_error(f"Not found{label}The picture：The backend didn't return the image（{mime}）")
        if len(body) > MAX_IMAGE_BYTES:
            return tool_error(f"{label}The image is too large（{len(body) // 1024} KB），I didn't show it to you；Use read_pages Read the text.")
        return ToolResult(text=f"{label}The picture（Wide {PAGE_IMAGE_WIDTH} Pixel）.", images=[(mime, base64.b64encode(body).decode("ascii"))],
                          summary=f"{label}The picture，{len(body) // 1024} KB")

    def _translated_page(self, page: int) -> int:
        try:
            items = self.items()
        except (ToolInputError, OSError, ValueError):
            return page
        for item in items:
            if _source_page(item) == page:
                translated_page = (item.get("translated") or {}).get("page")
                if isinstance(translated_page, int) and translated_page >= 1:
                    return translated_page
        return page


class ToolInputError(ValueError):
    """Incorrect parameters, or the book lacks them：Response to the model."""


def _page(value: Any) -> int:
    if isinstance(value, str) and value.strip().isdigit():
        value = int(value.strip())
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise ToolInputError("The page numbers should start from 1 The initial integer")
    return value


def _pages(arguments: dict[str, Any]) -> list[int]:
    raw = arguments.get("pages")
    if raw is None and "page" in arguments:
        raw = [arguments["page"]]
    if isinstance(raw, (int, str)):
        raw = [raw]
    if not isinstance(raw, list) or not raw:
        raise ToolInputError("pages If the page number list，For example [5] Or [5, 6]")
    pages: list[int] = []
    for value in raw:
        page = _page(value)
        if page not in pages:
            pages.append(page)
    if len(pages) > MAX_READ_PAGES:
        raise ToolInputError(f"Read up to once {MAX_READ_PAGES} Page")
    return pages


def _mentioned_pages(texts: list[str], anchor: dict[str, Any] | None) -> list[int]:
    """Problem（The last word，Remove the line indicating the source on the front end）The text "第" N "Page"，The page that doesn't include the questions，No more than two pages."""
    question = ANCHOR_MARKER_RE.sub("", texts[-1] if texts else "")
    pages: list[int] = []
    for match in PAGE_MENTION_RE.finditer(question):
        page = int(next(group for group in match.groups() if group))
        if page >= 1 and page not in pages and page != (anchor or {}).get("page"):
            pages.append(page)
    return pages[:MAX_MENTIONED_PAGES]


def _anchor_from_meta(meta: Any) -> dict[str, Any] | None:
    """`session/prompt` of `_meta.retainpdf.anchor`（Use the same notation for both the question-and-answer records and the anchor points：`page`,`item_id`）."""
    anchor = ((meta or {}).get("retainpdf") or {}).get("anchor") if isinstance(meta, dict) else None
    if not isinstance(anchor, dict):
        return None
    page = anchor.get("page")
    item_id = anchor.get("item_id") or anchor.get("itemId")
    if not isinstance(page, int) or isinstance(page, bool) or page < 1:
        return None
    return {"page": page, "item_id": item_id if isinstance(item_id, str) and ID_RE.match(item_id) else None}


def _anchor_from_texts(texts: list[str], job_id: str) -> dict[str, Any] | None:
    for text in texts:
        match = ANCHOR_MARKER_RE.search(text or "")
        if match:
            # Sources for other books（I changed the book, but we were still having the same conversation）：I don't recognize the square brackets，Page number transcription
            same_book = match.group(1) == job_id
            return {"page": int(match.group(3)), "item_id": match.group(2) if same_book else None}
    return None


def _source_page(item: dict[str, Any]) -> int:
    page = (item.get("source") or {}).get("page")
    return page if isinstance(page, int) else 0


def _source_text(item: dict[str, Any] | None) -> str:
    return str(((item or {}).get("source") or {}).get("text") or "").strip()


def _is_heading(item: dict[str, Any]) -> bool:
    return item.get("sub_type") in HEADING_SUB_TYPES or isinstance(item.get("heading_level"), int)


def _level(item: dict[str, Any]) -> int:
    level = item.get("heading_level")
    if isinstance(level, int) and level >= 1:
        return min(level, 6)
    return 1 if item.get("sub_type") == "title" else 2


def _kind(item: dict[str, Any]) -> str:
    sub_type = str(item.get("sub_type") or "")
    region = str(item.get("region_type") or "")
    if sub_type in HEADING_SUB_TYPES:
        return f"Title（{_level(item)} Level）"
    names = {"formula": "Formula", "display_formula": "Formula", "table": "Table", "table_html": "Table", "image": "Image", "image_body": "Image",
             "figure": "Image", "caption": "Caption", "figure_caption": "Caption", "table_caption": "Note:", "footnote": "Footnotes", "list": "List",
             "reference_entry": "References", "code_block": "Code", "metadata": "Bibliography information"}
    return names.get(sub_type) or names.get(region) or "Main text"


def number_sentences(text: str, spans: list[list[int]] | None) -> str:
    """For sentences with more than two clauses, mark the beginning of each clause ⟨n⟩（`spans` This is the index for the backend-provided code points），And control the tree `number_sentences` Produce the same character."""
    if not spans or len(spans) < 2:
        return text
    out: list[str] = []
    cursor = 0
    for number, span in enumerate(spans, start=1):
        start, end = int(span[0]), int(span[1])
        if not 0 <= cursor <= start <= end <= len(text):
            return text  # The position and text are misaligned（The book has just been revised）：Unlabeled
        out.append(text[cursor:start])
        out.append(f"⟨{number}⟩")
        out.append(text[start:end])
        cursor = end
    out.append(text[cursor:])
    return "".join(out)


def _block_lines(item: dict[str, Any], side: str, seen_groups: set[str], limit: int, marker: str = "",
                 spans: list[list[int]] | None = None) -> list[str]:
    kind = _kind(item)
    lines = [f"{marker}[{item.get('item_id')}] {kind}"]
    if side in ("both", "source"):
        source = _source_text(item)
        if spans and kind not in WHOLE_BLOCK_KINDS:
            source = number_sentences(source, spans)
        lines.append(f"Original text：{_clip(source, limit) or '（No text）'}")
    if side in ("both", "translated"):
        lines.append(f"Translation：{_clip(_translated_text(item, seen_groups), limit) or '（No translation）'}")
    return lines


def _translated_text(item: dict[str, Any], seen_groups: set[str]) -> str:
    """A single translation. Paragraphs spanning multiple blocks（`continuation_group_id`）`translated.text` Is the entire paragraph，If you have that piece, use it with this one；
    If there isn't one, just give it once in the first piece."""
    own = item.get("translated_block_text")
    if isinstance(own, str) and own.strip():
        return own.strip()
    text = str((item.get("translated") or {}).get("text") or "").strip()
    group = item.get("continuation_group_id")
    if text and isinstance(group, str) and group:
        if group in seen_groups:
            return "（This is the same section as the previous one，Translation in the previous section）"
        seen_groups.add(group)
    return text


def _window(text: str, terms: list[str], size: int) -> str:
    """If it's not long enough, I'll cut it off entirely；The length, from the point of impact to both ends, is approximately `size` Character."""
    flat = " ".join(text.split())
    if len(flat) <= size:
        return flat
    lowered = flat.casefold()
    at = min((lowered.find(term) for term in terms if lowered.find(term) >= 0), default=0)
    start = max(0, min(at - size // 3, len(flat) - size))
    end = min(len(flat), start + size)
    return f"{'…' if start else ''}{flat[start:end]}{'…' if end < len(flat) else ''}"


def make_book_tools(*, job_id: str, document_id: str, base_url: str, api_key: str) -> BookTools | None:
    """Create a tool using the environment variables set by "bridge"；If the book is missing or the backend address is incorrect, the tool will not work（Just like before, it relies solely on what's placed on the front end prompt Context）."""
    if not job_id or not base_url or not ID_RE.match(job_id):
        return None
    parsed = urllib.parse.urlparse(base_url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None
    return BookTools(job_id=job_id, document_id=document_id, http_get=default_http_get(base_url, api_key))


__all__ = ["TOOL_SPECS", "BookTools", "Prefetch", "ToolResult", "make_book_tools", "tool_error", "tool_title"]
