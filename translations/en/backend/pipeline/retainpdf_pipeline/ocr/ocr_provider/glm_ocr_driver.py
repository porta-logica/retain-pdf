"""GLM-OCR Driver：The original text, divided into pages, was delivered GLM-OCR，Compile the initial results，Crop from original image，Normalization document.v1.

In provider worker Running inside（And command-oriented OCR,Paddle Official CLI Same），Rust Only pull the process and inject credentials（`args.ocr_credential`）.

- Segment：Each `RETAIN_GLM_OCR_CHUNK_PAGES` Page（Default 10，Server-side limit 100）.2026-10-31 Actual test 34 Research paper：10 Each page contains approximately one sheet 12 Second，
  Total quantity and single transaction 34 The same page（109802 Regarding 109799 tokens），Therefore, making the piece smaller only results in finer granularity and more frequent checkpoints，Don't spend too much money.
- Concurrency：`RETAIN_GLM_OCR_WORKERS`（Default 1）。 Same measured 2 Road concurrency 50.6 Seconds, Serial 48.7 Second，It didn't get any faster（It seems that the server is acting according to the following rules: key Queueing）；
  External CLI 3 Road × 100 Must eat 429.
- Breakpoint：The raw results for each slice are present `ocr/glm_ocr_raw/chunk-<Number>-<Start>-<Stop>.json`，`chunks.json` Record the original text sha256 Number of pages per split；
  When re-running the same task, it is no longer necessary to request the same file（No more spending money）.
- Shared Cache（2026-11-02）：Save a copy of each result in the output directory `_glm_ocr_chunk_cache/<Original text sha256>/<Model>-p<Number of pages per section>/`，
  All tasks are shared.OCR New or retried tasks after interruption or failure（Task directory is new）I no longer have to pay for the copies I've made. The original text is still available within the document sha256，
  The file, model, or page count has been changed, and it doesn't match，It won't be wrong；The result of incorrect page count in the photo does not exist, and it is unnecessary.
- Update progress every time a slice is finished（Page），Task"How long has it been since there has been any progress?"The time-out will be counted accordingly.
- Page selection（`page_ranges`）：First, extract the specific page you have selected from the original text PDF As the original text，And Rust Over there Paddle The procedure is the same，The page numbers on the downstream side all match up.
  Son PDF Byte-by-byte determination（`page_subset_bytes`，2026-11-26）：Make several cuts along the same page sha256 They are all the same，The "Select Page" task also uses breakpoints and shared cache.
- Image：GLM Do not send images back，Extract rectangular boxes from the original text（`md/images/page-<N>/imgs/img_in_<Label>_box_….jpg`，And Paddle Put the images in one place，
  Reading page,AI The tools can still be found exactly as they were），The cut path is filled into the original result `_images` Attach the adapter to the block.
- `md/full.md`：GLM The entire document markdown，Image placeholder `![](page=<Inside cover>,bbox=[…])` Switch to using the locally cut-out images.
- Public announcement（`retainpdf_base/ocr_stream.py`）：After finishing one slice（When continuing a run, first combine the existing segments），Consolidate the previously completed pages into a single document
  `ocr/stream/`，The subsequent cross-page translation and concatenation do not require waiting for the entire document OCR Stage（2026-10-31，OCR Alongside translation）。The same page at the beginning and the end of the entire document must be byte-for-byte consistent
  （I have tried 50 Page prefix 100 Print the entire document）；100 Page consolidation 0.4 Second，Therefore, each piece should have the entire prefix completely regenerated，Do not combine. Only crop the newly added pages.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from typing import Callable

import fitz

from retainpdf_base import paths
from retainpdf_base.cache_ttl import prune_expired_once
from retainpdf_base.cache_ttl import ttl_seconds
from retainpdf_base.events import emit_stage_progress
from retainpdf_base.io import atomic_write_bytes
from retainpdf_base.io import save_json
from retainpdf_base.io import save_json_atomic
from retainpdf_pipeline.foundation.shared.job_dirs import job_dirs_from_explicit_args
from retainpdf_base.ocr_stream import OcrStreamWriter
from retainpdf_base.upstream import upstream_info
from retainpdf_base.usage_ledger import record_model_usage
from retainpdf_pipeline.ocr.document_schema import DOCUMENT_SCHEMA_REPORT_FILE_NAME
from retainpdf_pipeline.ocr.document_schema.adapters import adapt_payload_to_document_v1_with_report
from retainpdf_pipeline.ocr.document_schema.finalize import finalize_normalized_document
from retainpdf_pipeline.ocr.document_schema.provider_adapters.glm_ocr.adapter import IMAGE_LABELS
from retainpdf_pipeline.ocr.document_schema.provider_adapters.glm_ocr.adapter import image_asset_key
from retainpdf_pipeline.ocr.document_schema.providers import PROVIDER_GLM_OCR
from retainpdf_pipeline.ocr.ocr_provider import glm_ocr_api
from retainpdf_pipeline.ocr.ocr_provider.glm_ocr_repair import split_cross_column_blocks
from retainpdf_pipeline.ocr.ocr_provider.paddle_markdown import job_markdown_dir
from retainpdf_pipeline.ocr.ocr_provider.paddle_markdown import job_markdown_images_dir
from retainpdf_pipeline.ocr.ocr_provider.types import OcrProviderResult

CHUNK_PAGES_ENV = "RETAIN_GLM_OCR_CHUNK_PAGES"
WORKERS_ENV = "RETAIN_GLM_OCR_WORKERS"
DEFAULT_CHUNK_PAGES = 10
DEFAULT_WORKERS = 1
MAX_WORKERS = 4
CROP_DPI = 200
# I can't recognize the whole page, but when I cut it in half and look at it again...，Each long side can have at most this many pixels（No. 1 66 That page 2.4 Mi's blueprints，Each half 3000 I can recognize each and every pixel）
HALF_PAGE_MAX_PIXELS = 3000

RESULT_FILE_NAME = "glm_ocr_result.json"
RAW_DIR_NAME = "glm_ocr_raw"
MANIFEST_FILE_NAME = "chunks.json"

_PLACEHOLDER_RE = re.compile(
    r"!\[[^\]]*\]\(page=(\d+),bbox=\[\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*\]\)"
)


def _env_int(name: str, default: int, *, low: int, high: int) -> int:
    raw = str(os.environ.get(name, "") or "").strip()
    try:
        value = int(raw) if raw else default
    except ValueError:
        value = default
    return min(high, max(low, value))


def parse_page_ranges(spec: str, page_count: int) -> list[int]:
    """`1-3,5` → 0 Page number（Sort and remove duplicates）。 Empty or `all` All pages；Any instances of exceeding the limit, writing in the wrong direction, or making errors will trigger an error message."""
    text = str(spec or "").strip().lower()
    if not text or text == "all":
        return list(range(page_count))
    pages: set[int] = set()
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        first, _, last = part.partition("-")
        try:
            start = int(first)
            end = int(last) if last.strip() else start
        except ValueError:
            raise RuntimeError(f"page_ranges Incorrect format：{spec!r}") from None
        if start < 1 or end < start or end > page_count:
            raise RuntimeError(f"page_ranges Exceeds the number of pages in the original text（Together {page_count} Page）：{spec!r}")
        pages.update(range(start - 1, end))
    if not pages:
        raise RuntimeError(f"page_ranges No page is selected：{spec!r}")
    return sorted(pages)


def chunk_ranges(page_count: int, chunk_pages: int) -> list[tuple[int, int]]:
    """0 Start with a closed left side and an open right side."""
    return [(start, min(start + chunk_pages, page_count)) for start in range(0, page_count, chunk_pages)]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def page_subset_bytes(source: fitz.Document, page_indices: list[int]) -> bytes:
    """Extract these pages from the original text（0 Start，In the order specified）Form a new one PDF，Return bytes. Same original text, same page，Each time, the byte-by-byte extraction is identical.

    PyMuPDF By default, each time the file is saved, a random file name is generated ID（trailer in `/ID`），Each byte extracted is unique；And the sub-page selection PDF of sha256
    Yes GLM Shared shard cache,GLM / Paddle Breakpoints within the task（`chunks.json`）And follow OCR The "Flip" key for running the fingerprint scan again，The byte never hits the cache，
    If you need to redo a page selection task, you need to redo the entire order OCR Fee（2026-11-26 Status overview N1、Problem S14）. So `no_new_id=True` Do not write new ID，
    Metadata is also cleared（The new document was originally empty，After a thorough cleaning PyMuPDF Defaults to writing the creation and modification times）."""
    with fitz.open() as subset:
        run_start = previous = None
        for page_index in page_indices:
            if previous is not None and page_index == previous + 1:
                previous = page_index
                continue
            if run_start is not None:
                subset.insert_pdf(source, from_page=run_start, to_page=previous)
            run_start = previous = page_index
        if run_start is not None:
            subset.insert_pdf(source, from_page=run_start, to_page=previous)
        subset.set_metadata({})
        return subset.tobytes(no_new_id=True)


def write_page_subset(source: fitz.Document, page_indices: list[int], target: Path) -> Path:
    """`page_subset_bytes` Reached `target`：First, create a temporary file, then replace it，The side I read（Rendering, Retry）I can't see the document that's half-written."""
    atomic_write_bytes(target, page_subset_bytes(source, page_indices), durable=False)
    return target


def prepare_source_pdf(args: SimpleNamespace, source_dir: Path) -> Path:
    """Original text uploaded；Select the page, and then extract the selected page's sub-page PDF The original text.Paddle Submit per film（`paddle_chunked.py`）I also use it.

    Son PDF Byte-by-byte determination（See `page_subset_bytes`）：The same uploaded file, the same page，Retry, create a new task from the cut-out sha256 They are all the same，Chunk caching and resumption from a specific point are supported."""
    raw_path = str(getattr(args, "file_path", "") or "").strip()
    if not raw_path:
        raise RuntimeError("Only local files that are uploaded are supported（Not supported source.file_url）")
    source_pdf = Path(raw_path).resolve()
    if not source_pdf.is_file():
        raise RuntimeError(f"Original text not found PDF：{source_pdf}")
    with fitz.open(source_pdf) as document:
        page_count = document.page_count
        selected = parse_page_ranges(str(getattr(args, "page_ranges", "") or ""), page_count)
        if len(selected) == page_count:
            return source_pdf
        return write_page_subset(document, selected, source_dir / f"{source_pdf.stem}.pages.pdf")


def _chunk_path(raw_dir: Path, index: int, start: int, end: int) -> Path:
    return raw_dir / f"chunk-{index:03d}-{start + 1}-{end}.json"


def _load_manifest(raw_dir: Path) -> dict:
    try:
        return json.loads((raw_dir / MANIFEST_FILE_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def shared_chunk_dir(cache_root: Path, source_hash: str, chunk_pages: int) -> Path:
    """Shared chunk cache directory for all tasks：The same original text, the same model, and the same number of pages for each section are all required to have the same table of contents."""
    return cache_root / source_hash / f"{glm_ocr_api.GLM_OCR_MODEL}-p{chunk_pages}"


def _cached_chunk(path: Path, expected_pages: int) -> dict | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return payload if _chunk_is_complete(payload, expected_pages) else None


def _chunk_is_complete(payload: dict, expected_pages: int) -> bool:
    layout = payload.get("layout_details") if isinstance(payload, dict) else None
    pages = ((payload.get("data_info") or {}).get("pages") if isinstance(payload, dict) else None) or []
    return isinstance(layout, list) and len(layout) == expected_pages and len(pages) == expected_pages


def _chunk_bytes(source: fitz.Document, start: int, end: int) -> bytes:
    return page_subset_bytes(source, list(range(start, end)))


def request_chunks(
    source_pdf: Path,
    raw_dir: Path,
    *,
    api_key: str,
    chunk_pages: int,
    workers: int,
    parse=None,
    on_prefix: Callable[[list[dict]], None] | None = None,
    cache_root: Path | None = None,
) -> list[dict]:
    """Request per frame（Do not interrupt or request segments that share a common cache），Return the original results, sorted by page order.`parse` Provide only a fake interface for testing.

    `on_prefix`：If the number of completed pieces increases, adjust the settings once，Share these films（When resuming, first pass through the connected segments in the breakpoint）.
    `cache_root`：Shared fragment cache for all tasks（`paths.GLM_OCR_CHUNK_CACHE_DIR`）；None No."""
    parse = parse or glm_ocr_api.parse_pdf
    raw_dir.mkdir(parents=True, exist_ok=True)
    source_hash = _sha256(source_pdf)
    shared_dir = shared_chunk_dir(cache_root, source_hash, chunk_pages) if cache_root is not None else None
    manifest = _load_manifest(raw_dir)
    reuse = manifest.get("source_sha256") == source_hash and manifest.get("chunk_pages") == chunk_pages
    save_json(raw_dir / MANIFEST_FILE_NAME, {"source_sha256": source_hash, "chunk_pages": chunk_pages})
    with fitz.open(source_pdf) as source:
        page_count = source.page_count
        ranges = chunk_ranges(page_count, chunk_pages)
        results: dict[int, dict] = {}
        todo: list[tuple[int, int, int, bytes]] = []
        shared_hits = 0
        for index, (start, end) in enumerate(ranges):
            local_path = _chunk_path(raw_dir, index, start, end)
            cached = _cached_chunk(local_path, end - start) if reuse else None
            if cached is None and shared_dir is not None:
                cached = _cached_chunk(_chunk_path(shared_dir, index, start, end), end - start)
                if cached is not None:
                    shared_hits += 1
                    save_json(local_path, cached)  # The project directory still contains all the original footage
            if cached is not None:
                results[index] = cached
            else:
                todo.append((index, start, end, _chunk_bytes(source, start, end)))
    done_pages = sum(ranges[index][1] - ranges[index][0] for index in results)
    print(
        f"glm-ocr: pages={page_count} chunks={len(ranges)} cached={len(results)} shared={shared_hits} todo={len(todo)} workers={workers}",
        flush=True,
    )
    _emit_progress(done_pages, page_count, f"GLM-OCR Identify 中：{done_pages}/{page_count} Page")
    published = 0

    def publish_prefix() -> None:
        nonlocal published
        prefix = 0
        while prefix in results:
            prefix += 1
        if on_prefix is not None and prefix > published:
            published = prefix
            on_prefix([results[index] for index in range(prefix)])

    publish_prefix()

    def one(task: tuple[int, int, int, bytes]) -> tuple[int, dict]:
        index, start, end, pdf_bytes = task
        try:
            payload = parse(pdf_bytes, api_key=api_key)
        except glm_ocr_api.GlmOcrServerError as err:
            # The server is always running 5xx I'll open it up and then send it；Rejected（key、Credit limit）、 Timeout, Unable to connect, Proceed with failure as normal
            print(f"glm-ocr: chunk {start + 1}-{end} failed ({err}); retrying page by page", flush=True)
            with fitz.open(source_pdf) as source:
                payload = _page_by_page_chunk(source, start, end, parse=parse, api_key=api_key)
        # I only record expenses for actual purchases（Critical moments in life, and shared caching without payment）；When retrying each page individually, the total usage for each page has been aggregated usage Inside
        _record_usage(payload, start, end)
        if not _chunk_is_complete(payload, end - start):
            raise RuntimeError(f"GLM-OCR No. 1 {start + 1}-{end} The number of pages in the results page is incorrect（Should be {end - start} Page）")
        if any(item.get("mode") == "failed" for item in payload.get("_page_fallbacks") or []):
            # The last page didn't reveal the answer：No breakpoints and shared cache，I will try these pages again next time
            return index, payload
        save_json(_chunk_path(raw_dir, index, start, end), payload)
        if shared_dir is not None:
            # Several tasks may be performed simultaneously on the same document：Write it out completely, then put it on，The person reading only saw half of the document written
            save_json_atomic(_chunk_path(shared_dir, index, start, end), payload)
        return index, payload

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        for index, payload in pool.map(one, todo):
            results[index] = payload
            start, end = ranges[index]
            done_pages += end - start
            tokens = (payload.get("usage") or {}).get("total_tokens")
            print(f"glm-ocr: chunk {start + 1}-{end} done tokens={tokens}", flush=True)
            _emit_progress(done_pages, page_count, f"GLM-OCR Identify 中：{done_pages}/{page_count} Page")
            publish_prefix()
    return [results[index] for index in range(len(ranges))]


def _record_usage(payload: dict, start: int, end: int) -> None:
    """GLM-OCR Returned token Record the quantity used in the task model's inventory（2026-11-19 Start；Stage ocr，According to Zhipu's valuation, the estimated cost is:）.
    No ledger path configured（Run and unit tests directly from the command line）I won't remember."""
    record_model_usage(
        payload.get("usage") if isinstance(payload.get("usage"), dict) else None,
        model=glm_ocr_api.GLM_OCR_MODEL,
        base_url=glm_ocr_api.api_url(),
        protocol="glm_ocr",
        request_label=f"ocr glm-ocr pages {start + 1}-{end}",
    )


def _page_by_page_chunk(source: fitz.Document, start: int, end: int, *, parse, api_key: str) -> dict:
    """If a complete request consistently fails, try submitting it page by page，Achieving the same result whether formed into a single piece or in multiple pieces.

    2026-11-04 A set 1265 The design drawing for the page：No. 1 61-70 This page is updated every time 500（"Network error，Please try again later"），The entire book remained motionless. After examining each page, I found only:
    No. 1 66 Page（6764×2413 Punctuation,10 More than 10,000 vector graphics elements）How to post an entire page? 500，Original, rendered 2000 Or 4000 The pixelated images are all the same；Cut it in half and send one piece to each person
    I can recognize them all. Therefore,：If the single-page attempt fails, try folding it in half both ways and then reassembling it，If it's not two halves, then leave this page blank and record it `_page_fallbacks`，The rest of the pages are as usual."""
    layout_details: list = []
    pages_meta: list = []
    markdown_parts: list[str] = []
    usage_total: dict[str, int] = {}
    fallbacks: list[dict] = []

    def add_usage(payload: dict) -> None:
        for key, value in (payload.get("usage") or {}).items():
            if isinstance(value, int):
                usage_total[key] = usage_total.get(key, 0) + value

    for page_number in range(start, end):
        offset = page_number - start
        try:
            single = parse(_chunk_bytes(source, page_number, page_number + 1), api_key=api_key)
            if not _chunk_is_complete(single, 1):
                raise RuntimeError("The number of pages in the results is incorrect")
            add_usage(single)
            layout_details.append(single["layout_details"][0])
            pages_meta.append(single["data_info"]["pages"][0])
            markdown_parts.append(_shift_placeholders(str(single.get("md_results") or ""), page=offset))
            continue
        except glm_ocr_api.GlmOcrServerError as err:
            single_error = str(err)
        try:
            halves = [parse(_half_page_bytes(source, page_number, side), api_key=api_key) for side in (0, 1)]
            if not all(_chunk_is_complete(half, 1) for half in halves):
                raise RuntimeError("The number of pages in the results is incorrect")
            for half in halves:
                add_usage(half)
            layout, page_meta, markdown = _join_halves(halves, page=offset)
            layout_details.append(layout)
            pages_meta.append(page_meta)
            markdown_parts.append(markdown)
            fallbacks.append({"page": page_number + 1, "mode": "halves", "error": single_error[:300]})
            print(f"glm-ocr: page {page_number + 1} only recognized as two halves ({single_error})", flush=True)
        except glm_ocr_api.GlmOcrServerError as err:
            rect = source[page_number].rect
            layout_details.append([])
            pages_meta.append({"width": int(round(rect.width)), "height": int(round(rect.height))})
            markdown_parts.append("")
            fallbacks.append({"page": page_number + 1, "mode": "failed", "error": f"{single_error[:200]}; halves: {str(err)[:200]}"})
            print(f"glm-ocr: page {page_number + 1} could not be recognized, left empty ({err})", flush=True)
    return {
        "model": glm_ocr_api.GLM_OCR_MODEL,
        "data_info": {"num_pages": len(pages_meta), "pages": pages_meta},
        "layout_details": layout_details,
        "md_results": "\n\n".join(part for part in markdown_parts if part.strip()),
        "usage": usage_total,
        "_page_fallbacks": fallbacks,
    }


def _half_page_bytes(source: fitz.Document, page_number: int, side: int) -> bytes:
    """The left half of this page（side=0）Or right half，Render as an image and insert into a single page PDF（The page size refers to that half-page）."""
    page = source[page_number]
    rect = page.rect
    middle = rect.x0 + rect.width / 2
    clip = fitz.Rect(rect.x0, rect.y0, middle, rect.y1) if side == 0 else fitz.Rect(middle, rect.y0, rect.x1, rect.y1)
    zoom = min(CROP_DPI / 72, HALF_PAGE_MAX_PIXELS / max(clip.width, clip.height))
    pixmap = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=clip)
    with fitz.open() as out:
        half = out.new_page(width=clip.width, height=clip.height)
        half.insert_image(half.rect, stream=pixmap.tobytes("jpeg", jpg_quality=85))
        return out.tobytes(deflate=True)


def _join_halves(halves: list[dict], *, page: int) -> tuple[list, dict, str]:
    """Combine the left and right halves into one page：The coordinates have all been changed to the left half of the pixel scale，The right half should be as wide as the left half, shifted to the right."""
    left_meta = halves[0]["data_info"]["pages"][0]
    right_meta = halves[1]["data_info"]["pages"][0]
    width, height = float(left_meta["width"]), float(left_meta["height"])
    scale_x = width / float(right_meta["width"] or width)
    scale_y = height / float(right_meta["height"] or height)

    def move(bbox: list, side: int) -> list:
        if side == 0 or not isinstance(bbox, list) or len(bbox) != 4:
            return bbox
        x0, y0, x1, y1 = (float(v) for v in bbox)
        return [round(width + x0 * scale_x), round(y0 * scale_y), round(width + x1 * scale_x), round(y1 * scale_y)]

    layout: list = []
    for side, half in enumerate(halves):
        for block in half["layout_details"][0]:
            moved = dict(block)
            moved["bbox_2d"] = move(block.get("bbox_2d"), side)
            moved["index"] = len(layout)
            layout.append(moved)
    markdown = "\n\n".join(
        part
        for part in (
            _shift_placeholders(str(half.get("md_results") or ""), page=page, bbox=lambda b, side=side: move(b, side))
            for side, half in enumerate(halves)
        )
        if part.strip()
    )
    return layout, {"width": int(round(width * 2)), "height": int(round(height))}, markdown


def _shift_placeholders(markdown: str, *, page: int, bbox=None) -> str:
    """Image placeholder in the single-page results（page=0）Replace the page number with the one from this section；`bbox` If you're giving it, replace the frame as well."""

    def replace(match: re.Match) -> str:
        box = [float(match.group(i)) for i in range(2, 6)]
        if bbox is not None:
            box = bbox(box)
        return f"![](page={page},bbox=[{', '.join(str(int(round(float(v)))) for v in box)}])"

    return _PLACEHOLDER_RE.sub(replace, markdown)


def _report_page_fallbacks(fallbacks: list[dict]) -> None:
    """Some pages are not recognized（Leave blank）Please specify which pages are mentioned in the progress update；I only log the ones that I can identify after cutting them in half."""
    failed = [int(item["page"]) for item in fallbacks if item.get("mode") == "failed"]
    if not failed:
        return
    shown = ",".join(str(page) for page in failed[:20]) + ("……" if len(failed) > 20 else "")
    message = f"GLM-OCR There are {len(failed)} Unable to identify the page，These pages are left blank：No. 1 {shown} Page"
    print(f"glm-ocr: {message}", flush=True)
    emit_stage_progress(
        stage="ocr_processing",
        substage="glm_ocr",
        message=message,
        stage_detail=message,
        provider=PROVIDER_GLM_OCR,
        payload={"failed_pages": failed},
    )


def _emit_progress(current: int, total: int, message: str) -> None:
    emit_stage_progress(
        stage="ocr_processing",
        substage="glm_ocr",
        message=message,
        stage_detail=message,
        provider=PROVIDER_GLM_OCR,
        progress_current=current,
        progress_total=total,
        payload={"progress_unit": "page"},
    )


def merge_chunks(chunks: list[dict], *, chunk_pages: int) -> dict:
    """Assemble each piece to form a single, identical result（The adapter only recognizes this type）.`md_results` Replace the placeholder page number in the image with the full page number of the book 0 The page number at the top."""
    layout_details: list = []
    pages_meta: list = []
    markdown_parts: list[str] = []
    meta_chunks: list[dict] = []
    usage_total: dict[str, int] = {}
    page_fallbacks: list[dict] = []
    for index, chunk in enumerate(chunks):
        offset = index * chunk_pages
        page_fallbacks.extend(chunk.get("_page_fallbacks") or [])
        count = len(chunk.get("layout_details") or [])
        layout_details.extend(chunk.get("layout_details") or [])
        pages_meta.extend((chunk.get("data_info") or {}).get("pages") or [])
        markdown = str(chunk.get("md_results") or "")
        markdown_parts.append(
            _PLACEHOLDER_RE.sub(lambda m, offset=offset: m.group(0).replace(f"page={m.group(1)},", f"page={int(m.group(1)) + offset},", 1), markdown)
        )
        usage = dict(chunk.get("usage") or {})
        for key, value in usage.items():
            if isinstance(value, int):
                usage_total[key] = usage_total.get(key, 0) + value
        meta_chunks.append(
            {"start_page": offset + 1, "end_page": offset + count, "request_id": chunk.get("request_id") or chunk.get("id") or "", "usage": usage}
        )
    return {
        "model": (chunks[0].get("model") if chunks else "") or glm_ocr_api.GLM_OCR_MODEL,
        "data_info": {"num_pages": len(pages_meta), "pages": pages_meta},
        "layout_details": layout_details,
        "md_results": "\n\n".join(part for part in markdown_parts if part.strip()),
        "usage": usage_total,
        "_meta": {"chunks": meta_chunks, "chunk_pages": chunk_pages, "page_fallbacks": page_fallbacks},
    }


def _clamp(bbox: list, width: float, height: float) -> tuple[float, float, float, float] | None:
    if width <= 0 or height <= 0 or len(bbox) != 4:
        return None
    x1, y1, x2, y2 = (float(value) for value in bbox)
    x1, x2 = max(0.0, min(x1, width)), max(0.0, min(x2, width))
    y1, y2 = max(0.0, min(y1, height)), max(0.0, min(y2, height))
    return (x1, y1, x2, y2) if x2 > x1 and y2 > y1 else None


def crop_images(payload: dict, source_pdf: Path, job_root: Path, *, first_page: int = 0) -> dict[str, str]:
    """Crop the image based on the bounding box of each image block from the original text. Return {`page-<N>/<Key>`: Relative `md/` The path}；Cannot be dismissed（The box is empty and out of bounds）Skip and log.

    `first_page`：From this page（0 Start）Cut，The previous page has already been reviewed and approved."""
    images_root = job_markdown_images_dir(job_root)
    pages_meta = (payload.get("data_info") or {}).get("pages") or []
    cropped: dict[str, str] = {}
    skipped = 0
    with fitz.open(source_pdf) as source:
        for page_index, blocks in enumerate(payload.get("layout_details") or []):
            if page_index < first_page:
                continue
            if page_index >= source.page_count or page_index >= len(pages_meta):
                break
            meta = pages_meta[page_index] or {}
            width, height = float(meta.get("width") or 0), float(meta.get("height") or 0)
            page = source[page_index]
            for block in blocks or []:
                label = str(block.get("native_label") or block.get("label") or "")
                if label not in IMAGE_LABELS:
                    continue
                bbox = list(block.get("bbox_2d") or [])
                clip = _clamp(bbox, width, height)
                if clip is None:
                    skipped += 1
                    continue
                key = image_asset_key(label, bbox)
                relative = Path(f"page-{page_index + 1}") / key
                target = images_root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                rect = page.rect
                x1, y1, x2, y2 = clip
                pixmap = page.get_pixmap(
                    dpi=CROP_DPI,
                    clip=fitz.Rect(x1 / width * rect.width, y1 / height * rect.height, x2 / width * rect.width, y2 / height * rect.height),
                )
                pixmap.save(target, output="jpeg")
                cropped[relative.as_posix()] = (Path("images") / relative).as_posix()
    if skipped:
        print(f"glm-ocr: skipped {skipped} image blocks with empty bbox", flush=True)
    return cropped


def write_full_markdown(payload: dict, cropped: dict[str, str], job_root: Path) -> Path | None:
    markdown = str(payload.get("md_results") or "")
    if not markdown.strip():
        return None
    layout_details = payload.get("layout_details") or []

    def replace(match: re.Match) -> str:
        page_index = int(match.group(1))
        bbox = [float(match.group(i)) for i in range(2, 6)]
        for block in layout_details[page_index] if page_index < len(layout_details) else []:
            label = str(block.get("native_label") or block.get("label") or "")
            if label in IMAGE_LABELS and [round(float(v)) for v in block.get("bbox_2d") or []] == [round(v) for v in bbox]:
                path = cropped.get(f"page-{page_index + 1}/{image_asset_key(label, block['bbox_2d'])}")
                if path:
                    return f"![]({path})"
        return match.group(0)

    markdown_dir = job_markdown_dir(job_root)
    markdown_dir.mkdir(parents=True, exist_ok=True)
    full_md_path = markdown_dir / "full.md"
    full_md_path.write_text(_PLACEHOLDER_RE.sub(replace, markdown).strip() + "\n", encoding="utf-8")
    return full_md_path


def _normalize(payload: dict, *, document_id: str, source_json_path: Path, source_pdf: Path) -> tuple[dict, dict]:
    document, report = adapt_payload_to_document_v1_with_report(
        payload=payload,
        provider=PROVIDER_GLM_OCR,
        document_id=document_id,
        source_json_path=source_json_path,
        provider_version=str(payload.get("model") or ""),
    )
    return finalize_normalized_document(document, report, source_pdf)


def _pruned_chunk_cache() -> Path:
    """Shared shard cache，First, delete anything written a year ago（Saving OCR the money，Deadline for the long-term；RETAIN_GLM_OCR_CHUNK_CACHE_TTL_DAYS=0 Not clear）."""
    root = paths.GLM_OCR_CHUNK_CACHE_DIR
    prune_expired_once(root, ttl=ttl_seconds("RETAIN_GLM_OCR_CHUNK_CACHE_TTL_DAYS", 365), label="glm-ocr chunk cache")
    return root


def run_glm_ocr_to_job_dir(args: SimpleNamespace, *, parse=None) -> OcrProviderResult:
    job_dirs = job_dirs_from_explicit_args(args)
    job_dirs.source_dir.mkdir(parents=True, exist_ok=True)
    source_pdf = prepare_source_pdf(args, job_dirs.source_dir)
    raw_dir = job_dirs.ocr_dir / RAW_DIR_NAME
    chunk_pages = _env_int(CHUNK_PAGES_ENV, DEFAULT_CHUNK_PAGES, low=1, high=glm_ocr_api.GLM_OCR_MAX_PAGES_PER_REQUEST)
    workers = _env_int(WORKERS_ENV, DEFAULT_WORKERS, low=1, high=MAX_WORKERS)
    provider_result_json_path = job_dirs.ocr_dir / RESULT_FILE_NAME
    document_id = job_dirs.root.name
    with fitz.open(source_pdf) as source:
        total_pages = source.page_count
    stream = OcrStreamWriter(job_dirs.ocr_dir, provider=PROVIDER_GLM_OCR, total_pages=total_pages)
    cropped: dict[str, str] = {}
    cropped_pages = 0

    def publish(prefix_chunks: list[dict]) -> None:
        nonlocal cropped_pages
        prefix = merge_chunks(prefix_chunks, chunk_pages=chunk_pages)
        split_cross_column_blocks(prefix, source_pdf)
        cropped.update(crop_images(prefix, source_pdf, job_dirs.root, first_page=cropped_pages))
        cropped_pages = len(prefix["layout_details"])
        prefix["_images"] = dict(cropped)
        document, _report = _normalize(prefix, document_id=document_id, source_json_path=provider_result_json_path, source_pdf=source_pdf)
        stream.publish(document)  # done Only at the very end of the entire document,full.md Once everything is written, label it

    try:
        chunks = request_chunks(
            source_pdf,
            raw_dir,
            api_key=str(getattr(args, "ocr_credential", "") or "").strip(),
            chunk_pages=chunk_pages,
            workers=workers,
            parse=parse,
            on_prefix=publish,
            cache_root=_pruned_chunk_cache(),
        )
        payload = merge_chunks(chunks, chunk_pages=chunk_pages)
        _report_page_fallbacks(payload["_meta"]["page_fallbacks"])
        split_cross_column_blocks(payload, source_pdf)
        cropped.update(crop_images(payload, source_pdf, job_dirs.root, first_page=cropped_pages))
        payload["_images"] = dict(cropped)
        markdown_path = write_full_markdown(payload, cropped, job_dirs.root)
        save_json(provider_result_json_path, payload)

        normalized_json_path = job_dirs.ocr_dir / "normalized" / "document.v1.json"
        normalized_report_json_path = normalized_json_path.with_name(DOCUMENT_SCHEMA_REPORT_FILE_NAME)
        normalized_json_path.parent.mkdir(parents=True, exist_ok=True)
        document, report = _normalize(payload, document_id=document_id, source_json_path=provider_result_json_path, source_pdf=source_pdf)
        save_json_atomic(normalized_json_path, document)
        save_json_atomic(normalized_report_json_path, report)
        stream.publish(document, done=True)
    except BaseException as error:
        # The party reading the stream（Translation）Don't wait any longer：Marking failed，The reason is to only write the type and the first line（Without key，parse_pdf The error message itself doesn't contain）
        stream.fail(
            f"{type(error).__name__}: {str(error).splitlines()[0] if str(error) else ''}",
            upstream=upstream_info(error, context_provider="glm_ocr"),
        )
        raise
    usage = payload.get("usage") or {}
    print(f"glm-ocr: done pages={len(payload['layout_details'])} images={len(cropped)} total_tokens={usage.get('total_tokens')}", flush=True)
    return OcrProviderResult(
        job_dirs=job_dirs,
        source_pdf_path=source_pdf,
        provider_result_json_path=provider_result_json_path,
        normalized_json_path=normalized_json_path,
        normalized_report_json_path=normalized_report_json_path,
        provider_raw_dir=raw_dir,
        raw_main_payload_path=provider_result_json_path,
        markdown_dir=markdown_path.parent if markdown_path else None,
        image_dir=job_markdown_images_dir(job_dirs.root) if cropped else None,
    )


__all__ = [
    "RAW_DIR_NAME",
    "RESULT_FILE_NAME",
    "chunk_ranges",
    "crop_images",
    "merge_chunks",
    "parse_page_ranges",
    "prepare_source_pdf",
    "request_chunks",
    "run_glm_ocr_to_job_dir",
    "shared_chunk_dir",
]
