"""Zhi Pu GLM-OCR（`POST /paas/v4/layout_parsing`，Model `glm-ocr`）The original results → document.v1.

GLM-OCR Layout detection and PaddleOCR-VL It's the same set（PP-DocLayout）：`native_label` That's it Paddle Official label（`doc_title`,
`paragraph_title`,`display_formula`,`figure_title`,`chart`,`vision_footnote`……），The formatting of the content within each block is also the same（Title with `#`,
Formula within the lines `$$…$$`、In-line formulas `$ … $`、The table is HTML）。 Therefore, we will not be creating a separate block parsing system here，Just put one page `layout_details` Change to Paddle
`parsing_res_list` Appearance，Go Paddle Page and Block Parsing，Finally, change the source back to GLM（`provider`,`raw_path`）.

And Paddle Different places：
- No group number：Not the follow-up instructions provided by the service provider，The continuation across pages should be determined by the translators themselves.
- GLM Always well-formatted markdown（Title with `#`、 Title and caption packages are included in `<div align="center">` Table, grid `<table border="1">`），
  We request Paddle Don't do this at this time，Inside the block, there is only plain text. Here, I'm first cleaning it up to match the format of "and" Paddle Same（`clean_content`），Formula within the lines `$$…$$` Both sides are the same，No change.
- Image block（`image`,`chart`……）No content，And Paddle Leave the text blank，Hang the pictures in frames markdown The image table：The key is
  `imgs/img_in_<Label>_box_<x1>_<y1>_<x2>_<y2>.jpg`（Paddle Use the boxes in the filenames to flip the images），The value is obtained from the calling layer PDF Cut out according to the template
  Relative path to the log file（`_images`，Key tag page prefix `page-<N>/imgs/…`：The same frame on different pages should not be connected）；If the value is not set, it will be null，The block labels are not yet available as images.
- Header, footer, page numbers GLM-OCR Most likely won't happen，The camera is working Paddle The label is being removed.

The coordinates are in pixel units（`data_info.pages[i]` width and height），Reduce to the original text PDF The points are generated as the final step in the normalization process（`finalize_normalized_document`）.
Multiple requests（Up to once 100 Page）The results are assembled into a similar shape, page by page, from the calling layer，`_meta.chunks` Record the page range for each request.
"""

from __future__ import annotations

import re
from pathlib import Path

from retainpdf_pipeline.ocr.document_schema.provider_adapters.common import build_document_record
from retainpdf_pipeline.ocr.document_schema.provider_adapters.common import build_page_record
from retainpdf_pipeline.ocr.document_schema.provider_adapters.paddle.caption_asset_relations import (
    attach_adjacent_caption_asset_relations,
)
from retainpdf_pipeline.ocr.document_schema.provider_adapters.paddle.column_signals import summarize_document_column_signals
from retainpdf_pipeline.ocr.document_schema.provider_adapters.paddle.page_reader import build_page_spec
from retainpdf_pipeline.ocr.document_schema.providers import PROVIDER_GLM_OCR

# No text content, needs to extract images from the original document
IMAGE_LABELS = frozenset({"image", "chart", "header_image", "footer_image", "seal"})

# Title-like blocks `#`（GLM Based on the page layout hierarchy markdown Title）
HEADING_LABELS = frozenset({"doc_title", "paragraph_title"})

_PADDLE_RAW_PATH_PREFIX = "/layoutParsingResults/{page}/prunedResult/parsing_res_list/"
_DIV_TAG_RE = re.compile(r"</?div\b[^>]*>", re.IGNORECASE)
_HEADING_MARK_RE = re.compile(r"(?m)^[ \t]*#{1,6}[ \t]+")
_TABLE_OPEN_RE = re.compile(r"<table\b[^>]*>", re.IGNORECASE)
_BLANK_LINES_RE = re.compile(r"\n{3,}")


def looks_like_glm_ocr_layout(payload: dict) -> bool:
    if not isinstance(payload, dict):
        return False
    data_info = payload.get("data_info")
    return isinstance(payload.get("layout_details"), list) and isinstance(data_info, dict) and isinstance(data_info.get("pages"), list)


def image_asset_key(label: str, bbox: list) -> str:
    """Image block reference path：Paddle Based on the filename `_box_x1_y1_x2_y2` Flip the image back（`paddle/asset_links.py`）."""
    x1, y1, x2, y2 = (int(round(float(v))) for v in bbox)
    return f"imgs/img_in_{label}_box_{x1}_{y1}_{x2}_{y2}.jpg"


def clean_content(label: str, content: str) -> str:
    """GLM of markdown Layout → And please request Paddle Same as the original text, just plain text（See module description）."""
    if label in IMAGE_LABELS:
        return ""
    text = _DIV_TAG_RE.sub("", content)
    if label == "table":
        text = _TABLE_OPEN_RE.sub("<table>", text)
    if label in HEADING_LABELS:
        text = _HEADING_MARK_RE.sub("", text)
    return _BLANK_LINES_RE.sub("\n\n", text).strip()


def _label(block: dict) -> str:
    return str(block.get("native_label") or block.get("label") or "").strip()


def _bbox(block: dict) -> list:
    bbox = block.get("bbox_2d")
    return list(bbox) if isinstance(bbox, list) and len(bbox) == 4 else [0, 0, 0, 0]


def _parsing_block(block: dict, position: int) -> dict:
    label = _label(block)
    return {
        "block_label": label,
        "block_bbox": _bbox(block),
        "block_content": clean_content(label, str(block.get("content") or "")),
        "block_id": block.get("index", position),
        "block_order": position + 1,
    }


def _overlaps(a: list, b: list) -> bool:
    return min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1])


def _drop_repeated_headings(parsing: list[dict]) -> None:
    """When the main content block contains a heading block, and the text within the main content block begins with that heading，Remove duplicate headings from the main text（GLM Sometimes, I include the title as a separate section, and also incorporate it into the main text：
    2026-11-01 GEDIIS No. 1 1 Page "## I. Introduction" As a single piece，The following text continues with: "I. Introduction Geometry optimization…" Introduction，In the translation, the title appears twice）."""
    headings = [block for block in parsing if block["block_label"] in HEADING_LABELS and block["block_content"]]
    for block in parsing:
        if block["block_label"] not in {"text", "abstract"}:
            continue
        for heading in headings:
            title = " ".join(heading["block_content"].split())
            text = block["block_content"]
            if title and _overlaps(heading["block_bbox"], block["block_bbox"]) and " ".join(text.split()).startswith(title):
                # Cut by word count，The blank space between the title and the body text in the original text may be a line break
                words = len(title.split())
                block["block_content"] = text.split(None, words)[-1] if len(text.split()) > words else text
                break


def paddle_page_payload(page_blocks: list, page_meta: dict, images: dict, *, page_index: int = 0) -> dict:
    """One page GLM Block → Paddle One page（`layoutParsingResults[i]`）。 Blocks arranged in GLM Recommended reading order（`index`）Arrange."""
    blocks = [block for block in page_blocks if isinstance(block, dict)]
    blocks.sort(key=lambda block: (block.get("index") is None, block.get("index") or 0))
    page_images = {
        key: str(images.get(f"page-{page_index + 1}/{key}") or "")
        for key in (image_asset_key(_label(block), _bbox(block)) for block in blocks if _label(block) in IMAGE_LABELS)
    }
    parsing = [_parsing_block(block, position) for position, block in enumerate(blocks)]
    _drop_repeated_headings(parsing)
    return {
        "prunedResult": {
            "width": page_meta.get("width", 0),
            "height": page_meta.get("height", 0),
            "model_settings": {},
            "parsing_res_list": parsing,
        },
        "markdown": {"text": "", "images": page_images},
    }


def _sorted_layout_indexes(page_blocks: list) -> list:
    """Paddle The number of that block → GLM `layout_details[page]` 下标 in the array（Sorted，The two sides may not always be in agreement）."""
    indexed = [(i, block) for i, block in enumerate(page_blocks) if isinstance(block, dict)]
    indexed.sort(key=lambda item: (item[1].get("index") is None, item[1].get("index") or 0))
    return [i for i, _block in indexed]


def _relabel_source(block: dict, *, page_index: int, layout_indexes: list) -> None:
    prefix = _PADDLE_RAW_PATH_PREFIX.format(page=page_index)
    for key in ("source", "provenance"):
        record = block.get(key)
        if not isinstance(record, dict):
            continue
        record["provider"] = PROVIDER_GLM_OCR
        raw_path = str(record.get("raw_path") or "")
        if raw_path.startswith(prefix):
            position = int(raw_path[len(prefix):])
            if position < len(layout_indexes):
                record["raw_path"] = f"/layout_details/{page_index}/{layout_indexes[position]}"


def build_glm_ocr_document(
    payload: dict,
    document_id: str,
    source_json_path: Path,
    provider_version: str,
) -> dict:
    layout_details = payload.get("layout_details") or []
    pages_meta = (payload.get("data_info") or {}).get("pages") or []
    images = dict(payload.get("_images") or {})
    pages = []
    for page_index, page_blocks in enumerate(layout_details):
        page_blocks = page_blocks if isinstance(page_blocks, list) else []
        page_meta = pages_meta[page_index] if page_index < len(pages_meta) and isinstance(pages_meta[page_index], dict) else {}
        page = build_page_record(
            build_page_spec(
                page_payload=paddle_page_payload(page_blocks, page_meta, images, page_index=page_index),
                page_index=page_index,
                page_meta=page_meta,
                preprocessed_image="",
            )
        )
        layout_indexes = _sorted_layout_indexes(page_blocks)
        for block in page.get("blocks") or []:
            _relabel_source(block, page_index=page_index, layout_indexes=layout_indexes)
        pages.append(page)
    attach_adjacent_caption_asset_relations(pages)
    document = build_document_record(
        document_id=document_id,
        provider=PROVIDER_GLM_OCR,
        provider_version=provider_version or str(payload.get("model") or ""),
        source_json_path=source_json_path,
        pages=pages,
        notes="Adapted from GLM-OCR layout_parsing layout_details (via the PaddleOCR-VL block reader).",
    )
    derived = document.setdefault("derived", {})
    signals = summarize_document_column_signals(pages)
    if isinstance(signals, dict) and "provider" in signals:
        signals["provider"] = PROVIDER_GLM_OCR
    derived["provider_signals"] = signals
    derived["provider_payload_meta"] = dict(payload.get("_meta") or {})
    derived["provider_data_info"] = {
        key: value for key, value in dict(payload.get("data_info") or {}).items() if key != "pages"
    }
    return document


__all__ = [
    "IMAGE_LABELS",
    "build_glm_ocr_document",
    "clean_content",
    "image_asset_key",
    "looks_like_glm_ocr_layout",
    "paddle_page_payload",
]
