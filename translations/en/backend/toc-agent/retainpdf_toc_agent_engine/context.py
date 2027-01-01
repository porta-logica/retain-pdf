"""Connecting according to the context（R2，2026-11-28）：The text layer is unreadable, screenshot of the directory area（Duplicate license number）、Running the core loop, results, and cache.

The draft rules were prepared by the working group（``retainpdf_pipeline/ocr/document_schema/toc_pages.py`` of ``context_drafts``：Use the same rules as for the "拆条目" (disassembly) item，
Even blocks that don't conform to the rules also provide candidates；The extracted text fragments from the scanned image are the lines detected in the image）；Let's calculate the signal here，model File**Take a screenshot of each page and ask the model**
（2026-11-29 User specifies: "Make the model see the box on each page repeatedly."，Embed signals as cues within the material），rules The log only records signals.
The results were mild ``translated/toc-context.v1.json``：Input（Draft, main title, title of the last translation returned, mode, model, prompt version）
Just use the results from the previous time directly，No more requests；If a request fails, it's not guaranteed to be cached. Send the document back（Rebuild item block）Made on an assembly line.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Callable, Iterable

from retainpdf_base.io import save_json_atomic
from retainpdf_translation.llm.shared.model_wire import image_part

from retainpdf_toc_agent.context import CONTEXT_PROMPT_VERSION
from retainpdf_toc_agent.context import TEXT_LAYER_INVISIBLE
from retainpdf_toc_agent.context import TEXT_LAYER_VISIBLE
from retainpdf_toc_agent.context import PageDraft
from retainpdf_toc_agent.context import PageOutcome
from retainpdf_toc_agent.context import heading_keys_of
from retainpdf_toc_agent.context import page_signals
from retainpdf_toc_agent.context import resolve_page
from retainpdf_toc_agent.context.signals import TRANSLATION_REJECT_REASONS
from retainpdf_toc_agent.match import title_key

CONTEXT_RESULT_FILE_NAME = "toc-context.v1.json"
CONTEXT_SCHEMA = "toc_context_result_v1"
# Sub-switch（Hanging translation.toc = agent Below）：off No running；rules Only consider the signal（Do not make requests, do not modify the document）；
# model Ask the model on each page, and if changes are made, update the document.R3 Haiku Default setting before actual testing off（Override default behavior）
CONTEXT_MODES = ("off", "rules", "model")
DEFAULT_CONTEXT_MODE = "off"
SCREENSHOT_LONG_SIDE = 1400
SCREENSHOT_MAX_ZOOM = 4.0
SCREENSHOT_MAX_BYTES = 3_500_000
LINE_NUMBER_GUTTER_PT = 16.0
LINE_NUMBER_COLOR = (0.85, 0.25, 0.2)
LINE_NUMBER_OPACITY = 0.55
BOX_COLOR = (0.1, 0.45, 0.85)
BOX_OPACITY = 0.8
INVISIBLE_SHARE = 0.5


def normalize_context_mode(value: Any) -> str:
    mode = str(value or DEFAULT_CONTEXT_MODE).strip().lower()
    return mode if mode in CONTEXT_MODES else DEFAULT_CONTEXT_MODE


def text_layer_kind(page: Any, region: Iterable[float]) -> str:
    """The words in the directory area are mostly unreadable（Scanned documents on OCR Text layer，Drawing mode 3）That's it invisible."""
    x0, y0, x1, y1 = (float(value) for value in region)
    visible = invisible = 0
    for span in page.get_texttrace():
        sx0, sy0, sx1, sy1 = span.get("bbox") or (0, 0, 0, 0)
        cx, cy = (sx0 + sx1) / 2, (sy0 + sy1) / 2
        if not (x0 - 2 <= cx <= x1 + 2 and y0 - 2 <= cy <= y1 + 2):
            continue
        count = len(span.get("chars") or ())
        if span.get("type") == 3 or float(span.get("opacity", 1.0) or 0.0) == 0.0:
            invisible += count
        else:
            visible += count
    return TEXT_LAYER_INVISIBLE if invisible and invisible >= (visible + invisible) * INVISIBLE_SHARE else TEXT_LAYER_VISIBLE


def toc_page_screenshot(page: Any, draft: PageDraft, *, long_side: int = SCREENSHOT_LONG_SIDE) -> tuple[bytes, str]:
    """Screenshot of the Table of Contents area，Left-aligned, faint row numbers（Same as the visual line numbers in the draft）；Scanned copy（The segments are the bounding boxes detected in the image）Draw each box and its corresponding fragment again id.
    Keep the original page as is：Draw on a temporary document."""
    import fitz

    rect = page.rect
    x0, y0, x1, y1 = draft.region
    clip = fitz.Rect(max(rect.x0, x0 - LINE_NUMBER_GUTTER_PT), max(rect.y0, y0 - 3), min(rect.x1, x1 + 3), min(rect.y1, y1 + 3))
    lines: dict[int, list[float]] = {}
    for fragment in draft.fragments:
        box = lines.setdefault(fragment.line, [fragment.bbox[1], fragment.bbox[3], fragment.bbox[0]])
        box[0], box[1], box[2] = min(box[0], fragment.bbox[1]), max(box[1], fragment.bbox[3]), min(box[2], fragment.bbox[0])
    scratch = fitz.open()
    try:
        canvas = scratch.new_page(width=rect.width, height=rect.height)
        canvas.show_pdf_page(canvas.rect, page.parent, page.number)
        for line, (top, bottom, left) in sorted(lines.items()):
            size = max(4.0, min(7.0, (bottom - top) * 0.7))
            # The line number should be written on the left side of this line（When in dual-column format, the line numbers in the right column should be located to the left of the right column）
            x = clip.x0 + 1 if left - clip.x0 < LINE_NUMBER_GUTTER_PT * 2 else left - size * 1.8
            canvas.insert_text((x, bottom - (bottom - top - size) / 2 - 1), str(line), fontsize=size,
                               color=LINE_NUMBER_COLOR, fill_opacity=LINE_NUMBER_OPACITY)
        if draft.box_source == "ocr_lines":
            for fragment in draft.fragments:
                box = fitz.Rect(*fragment.bbox)
                canvas.draw_rect(box, color=BOX_COLOR, width=0.6, stroke_opacity=BOX_OPACITY)
                size = max(3.5, min(6.0, box.height * 0.5))
                canvas.insert_text((box.x0, box.y0 - 0.8), fragment.id, fontsize=size, color=BOX_COLOR,
                                   fill_opacity=BOX_OPACITY)
        longest = max(clip.width, clip.height, 1.0)
        zoom = min(long_side / longest, SCREENSHOT_MAX_ZOOM)
        pixmap = canvas.get_pixmap(dpi=max(36, round(72 * zoom)), clip=clip, alpha=False)
        data = pixmap.tobytes("png")
        if len(data) <= SCREENSHOT_MAX_BYTES:
            return data, "image/png"
        return pixmap.tobytes("jpeg"), "image/jpeg"
    finally:
        scratch.close()


def _digest(payload: dict) -> str:
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def _read_cached(path: Path, digest: str) -> dict | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(payload, dict) or payload.get("input_sha256") != digest:
        return None
    pages = payload.get("pages") or []
    # Don't assume that failure is inevitable：Try again next time
    return None if any(page.get("status") == "request_failed" for page in pages) else payload


def rejected_title_keys(output_dir: Path) -> frozenset[str]:
    """Previous directory translation（``toc-agent.v1.json``）Check for returned items and verify that the titles match the corresponding product IDs：It's likely that the chapter numbers and page numbers have been mixed up with the titles, or that the items have been incorrectly divided."""
    try:
        payload = json.loads((Path(output_dir) / "toc-agent.v1.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return frozenset()
    rejected = payload.get("rejected") if isinstance(payload, dict) else None
    return frozenset(title_key(title) for title, reason in (rejected or {}).items() if reason in TRANSLATION_REJECT_REASONS)


def toc_context(
    drafts: list[dict],
    *,
    pdf: Any,
    output_dir: Path,
    mode: str,
    chat_fn: Callable[..., Any] | None = None,
    model_identity: dict | None = None,
    heading_texts: Iterable[str] = (),
    with_image: bool = True,
) -> list[PageOutcome]:
    """Results per page（``PageOutcome``，The key to understanding the document's status and what needs to be done with it ``context.agent``）.``drafts`` This is a draft of the rules provided by the assembly line.

    ``mode``：rules Only process signals without sending requests；model Ask the model on each page，The signal should be used as a prompt（``chat_fn`` Provided by the caller，Test injecting false data）."""
    mode = normalize_context_mode(mode)
    if mode == "off" or not drafts:
        return []
    pages: list[PageDraft] = []
    for data in drafts:
        draft = PageDraft.from_dict(data)
        if "text_layer" not in data and pdf is not None and 0 <= draft.page_index < len(pdf):
            draft.text_layer = text_layer_kind(pdf[draft.page_index], draft.region)
        pages.append(draft)
    headings = heading_keys_of(heading_texts)
    rejected = rejected_title_keys(output_dir)
    ask_model = mode == "model" and chat_fn is not None
    digest = _digest({
        "prompt_version": CONTEXT_PROMPT_VERSION,
        "mode": mode,
        "with_image": bool(with_image),
        "model": (model_identity or {}) if mode == "model" else {},
        "drafts": [draft.to_dict() for draft in pages],
        "headings": sorted(headings),
        "rejected": sorted(rejected),
    })
    path = Path(output_dir) / CONTEXT_RESULT_FILE_NAME
    cached = _read_cached(path, digest)
    if cached is not None:
        outcomes = [PageOutcome.from_record(record) for record in cached.get("pages") or []]
        print(f"toc context: reuse {len(outcomes)} pages", flush=True)
        return outcomes
    outcomes = []
    for draft in pages:
        signals = page_signals(draft, heading_keys=headings, rejected_title_keys=rejected)
        image = None
        if ask_model and with_image and pdf is not None:
            try:
                data, media_type = toc_page_screenshot(pdf[draft.page_index], draft)
                image = image_part(data, media_type)
            except Exception as error:  # noqa: BLE001 - If I can't take a screenshot, I'll just send the text
                print(f"toc context: page {draft.page_index + 1} screenshot failed ({type(error).__name__}: {error})", flush=True)
        outcomes.append(resolve_page(draft, signals=signals, chat_fn=chat_fn, image=image, ask_model=ask_model,
                                     always_ask=True))
    record = {
        "schema": CONTEXT_SCHEMA,
        "input_sha256": digest,
        "mode": mode,
        "prompt_version": CONTEXT_PROMPT_VERSION,
        "summary": summarize(outcomes),
        "pages": [outcome.to_record() for outcome in outcomes],
    }
    save_json_atomic(path, record)
    summary = record["summary"]
    print(f"toc context: mode={mode} pages={summary['pages']} flagged={summary['flagged']} "
          f"statuses={summary['statuses']} requests={summary['requests']}", flush=True)
    return outcomes


def summarize(outcomes: list[PageOutcome]) -> dict:
    statuses: dict[str, int] = {}
    signals: dict[str, int] = {}
    usage: dict[str, int] = {}
    for outcome in outcomes:
        statuses[outcome.status] = statuses.get(outcome.status, 0) + 1
        for signal in outcome.signals:
            signals[signal] = signals.get(signal, 0) + 1
        for key, value in outcome.usage.items():
            usage[key] = usage.get(key, 0) + int(value)
    return {
        "pages": len(outcomes),
        "flagged": sum(1 for outcome in outcomes if outcome.signals),
        "asked": sum(1 for outcome in outcomes if outcome.requests),
        "statuses": statuses,
        "signals": signals,
        "requests": sum(outcome.requests for outcome in outcomes),
        "usage": usage,
    }


__all__ = [
    "CONTEXT_MODES",
    "CONTEXT_RESULT_FILE_NAME",
    "DEFAULT_CONTEXT_MODE",
    "normalize_context_mode",
    "rejected_title_keys",
    "summarize",
    "text_layer_kind",
    "toc_context",
    "toc_page_screenshot",
]
