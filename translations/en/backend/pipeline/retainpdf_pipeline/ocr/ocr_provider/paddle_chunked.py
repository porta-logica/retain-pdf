"""Paddle Submit in parallel per film，Once a movie is finished, announce it（OCR Use translation in parallel）.

Paddle The official API is"Submit Task → Polling → I will only provide the results once all tasks are completed"，It was impossible to identify and extract the completed pages simultaneously. Therefore, we had to manually cut the original document into smaller sections，Submit each one as a separate task.
2026-11-01 Actual test（34 Research paper，To ensure that each file content is different and avoid server-side caching）：The entire task 46 Seconds,94 Second；Cut 4 Submit simultaneously 10.9 Seconds,23.8 Second
——The same token Some of the tasks are truly parallel（GLM Not）.However, the waiting time varies greatly，One-time payment 4 The page has been formatted 79 Start immediately. User："Okay"。

- Each `RETAIN_PADDLE_CHUNK_PAGES` Page（Default 10），Also, a maximum of `RETAIN_PADDLE_CHUNK_WORKERS` Movie（Default 4）.
- **Preventing queues from getting stuck**：There are no more submissions pending; one submission has exceeded the deadline `RETAIN_PADDLE_HEDGE_SECONDS`（Default 15）The page recognition failed completely，Submit the same document again，
  Whichever person finishes first wins（Each piece can only be added once，The only thing that's been affected is this small amount）.
- Failed film delivery，Maximum 3 Number two.
- The result for each piece exists `ocr/paddle_raw_chunks/`，According to the original text sha256 Continuing to run the page count for the split pages（And GLM Same），Re-running no longer costs money. When selecting a page, the original text is cut out PDF，
  It's similar to each piece PDF Each byte is determined individually（`glm_ocr_driver.page_subset_bytes`），Even when re-running a page selection task, it can still identify the point where it stopped.
- Assemble：For each region `global_block_id` / `global_group_id` All from 0 Weave，If the different pieces are put back together exactly as they were, they will be considered a single, continuous unit
  （Paddle Adapter specifications `global_group_id` Group），So, each page includes a "Home" page × 1000"（`ID_STRIDE_PER_PAGE`）. The offset only refers to the starting page of the document，
  The first part is the same as the previous one，The page number and the document number at the end must match. Seamless transition between sections Paddle I don't know，Leave the translation to the translators to determine.
- After completing each slice, consolidate it once and then publish it to `ocr/stream/`：The final results of the film，If a scene is incomplete, use blank pages of the same size to fill the space，The list should specify which pages are ready
  （`retainpdf_base.ocr_stream`）。Previously, only the pages that had been completed were published，2026-11-01 Development stack verified: 21–34 Page 7 Quick and easy, Step 1 1–10 Queue up for the page 46 Second，
  Translation waiting 46 Second；Now, please translate the pages that have already been translated. Include the images（Paddle The link provided includes a signature）Download the entire file once.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from typing import Callable

import fitz

from retainpdf_base.events import emit_stage_progress
from retainpdf_base.io import save_json
from retainpdf_base.ocr_stream import OcrStreamWriter
from retainpdf_base.upstream import upstream_info
from retainpdf_pipeline.foundation.shared.job_dirs import job_dirs_from_explicit_args
from retainpdf_pipeline.ocr.document_schema import DOCUMENT_SCHEMA_REPORT_FILE_NAME
from retainpdf_pipeline.ocr.ocr_provider import paddle_api
from retainpdf_pipeline.ocr.ocr_provider.glm_ocr_driver import chunk_ranges
from retainpdf_pipeline.ocr.ocr_provider.glm_ocr_driver import prepare_source_pdf
from retainpdf_pipeline.ocr.ocr_provider.glm_ocr_driver import write_page_subset
from retainpdf_pipeline.ocr.ocr_provider.paddle_markdown import materialize_paddle_markdown_artifacts
from retainpdf_pipeline.ocr.ocr_provider.paddle_normalize import build_normalized_document_for_paddle
from retainpdf_pipeline.ocr.ocr_provider.paddle_normalize import save_normalized_document_for_paddle

CHUNK_PAGES_ENV = "RETAIN_PADDLE_CHUNK_PAGES"
WORKERS_ENV = "RETAIN_PADDLE_CHUNK_WORKERS"
HEDGE_SECONDS_ENV = "RETAIN_PADDLE_HEDGE_SECONDS"
DEFAULT_CHUNK_PAGES = 10
DEFAULT_WORKERS = 4
DEFAULT_HEDGE_SECONDS = 15.0
MAX_SUBMITS_PER_CHUNK = 3
POLL_SECONDS = 1.0
RAW_DIR_NAME = "paddle_raw_chunks"
MANIFEST_FILE_NAME = "chunks.json"
# The global number for each sheet plus "First page" × "This number"：One page is too far to reach 1000 One piece
ID_STRIDE_PER_PAGE = 1000


def chunk_pages() -> int:
    """How many pages per sheet?；0 It's not necessary（The entire task，Publish the data in a streaming manner, as before）."""
    raw = str(os.environ.get(CHUNK_PAGES_ENV, "") or "").strip()
    try:
        value = int(raw) if raw else DEFAULT_CHUNK_PAGES
    except ValueError:
        value = DEFAULT_CHUNK_PAGES
    return max(0, value)


def _env_number(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, "") or default)
    except ValueError:
        return default


@dataclass
class _Chunk:
    index: int
    start: int
    end: int
    path: Path
    jobs: list[tuple[str, float]] = field(default_factory=list)  # (job_id, Submission time)
    submits: int = 0
    hedged: bool = False
    progressed: bool = False
    payload: dict | None = None

    @property
    def pages(self) -> int:
        return self.end - self.start


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _chunk_result_path(raw_dir: Path, chunk: _Chunk) -> Path:
    return raw_dir / f"chunk-{chunk.index:03d}-{chunk.start + 1}-{chunk.end}.json"


def _complete(payload: object, pages: int) -> bool:
    return isinstance(payload, dict) and len(payload.get("layoutParsingResults") or []) == pages


def merge_paddle_chunks(payloads: list[dict]) -> dict:
    """Combine the results from each piece into one（The same shape as the result of the entire task）；Global numbering with "first page" × ID_STRIDE_PER_PAGE"，Prevent different sections from colliding."""
    layout: list = []
    pages_meta: list = []
    chunks_meta = []
    for payload in payloads:
        payload = json.loads(json.dumps(payload))  # Do not modify the original results obtained by the calling function
        offset = len(layout) * ID_STRIDE_PER_PAGE
        for page in payload.get("layoutParsingResults") or []:
            for block in ((page or {}).get("prunedResult") or {}).get("parsing_res_list") or []:
                for key in ("global_block_id", "global_group_id"):
                    if isinstance(block.get(key), int):
                        block[key] += offset
        layout.extend(payload.get("layoutParsingResults") or [])
        pages_meta.extend((payload.get("dataInfo") or {}).get("pages") or [])
        chunks_meta.append(dict(payload.get("_meta") or {}))
    first_info = dict((payloads[0].get("dataInfo") if payloads else {}) or {})
    first_info.pop("pages", None)
    return {
        "layoutParsingResults": layout,
        "dataInfo": {**first_info, "numPages": len(pages_meta), "pages": pages_meta},
        "_meta": {
            "source": "paddle_jsonl",
            "dataInfoComplete": len(pages_meta) == len(layout) and all(m.get("dataInfoComplete", True) for m in chunks_meta),
            "chunks": chunks_meta,
        },
    }


def placeholder_chunk(page_sizes: list[tuple[float, float]]) -> dict:
    """Placeholder for unfinished films：Also, blank pages with the same number of pages，Original dimensions PDF of（Tap），The scaling ratio during normalization is: 1."""
    return {
        "layoutParsingResults": [
            {"prunedResult": {"width": w, "height": h, "parsing_res_list": []}, "markdown": {"text": "", "images": {}}}
            for w, h in page_sizes
        ],
        "dataInfo": {"type": "pdf", "numPages": len(page_sizes), "pages": [{"width": w, "height": h} for w, h in page_sizes]},
        "_meta": {"source": "placeholder", "dataInfoComplete": True},
    }


def _emit_progress(done_pages: int, total: int) -> None:
    message = f"Paddle Identify 中：{done_pages}/{total} Page"
    emit_stage_progress(
        stage="ocr_processing",
        substage="paddle_chunks",
        message=message,
        stage_detail=message,
        provider="paddle",
        progress_current=done_pages,
        progress_total=total,
        payload={"progress_unit": "page"},
    )


def request_chunks(
    source_pdf: Path,
    raw_dir: Path,
    *,
    token: str,
    model: str,
    optional_payload: dict,
    base_url: str,
    pages_per_chunk: int,
    workers: int,
    hedge_seconds: float,
    on_ready: Callable[[list[dict | None]], None] | None = None,
    submit=paddle_api.submit_local_file,
    query=paddle_api.query_job,
    download=paddle_api.download_jsonl_result,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> list[dict]:
    """Submit by title, polling, download；Return the results sorted by page order.

    Adjust once every time you complete a layer `on_ready(Results for each slice)`，The unfinished film is None。 The following parameters are only used for testing the fake API interface."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    source_hash = _sha256(source_pdf)
    manifest_path = raw_dir / MANIFEST_FILE_NAME
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        manifest = {}
    reuse = manifest.get("source_sha256") == source_hash and manifest.get("chunk_pages") == pages_per_chunk
    save_json(manifest_path, {"source_sha256": source_hash, "chunk_pages": pages_per_chunk})
    chunks: list[_Chunk] = []
    with fitz.open(source_pdf) as source:
        total = source.page_count
        for index, (start, end) in enumerate(chunk_ranges(total, pages_per_chunk)):
            # Each slice of PDF Also, it determines byte by byte（The same bytes are transmitted over the same high-speed and low-speed connections），And GLM A function for cutting
            path = write_page_subset(source, list(range(start, end)), raw_dir / f"chunk-{index:03d}.pdf")
            chunk = _Chunk(index=index, start=start, end=end, path=path)
            if reuse:
                try:
                    cached = json.loads(_chunk_result_path(raw_dir, chunk).read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    cached = None
                if _complete(cached, chunk.pages):
                    chunk.payload = cached
            chunks.append(chunk)
    print(
        f"paddle-chunks: pages={total} chunks={len(chunks)} cached={sum(c.payload is not None for c in chunks)} "
        f"workers={workers} hedge_after={hedge_seconds}s",
        flush=True,
    )
    published = 0

    def publish_ready() -> None:
        nonlocal published
        ready = sum(chunk.payload is not None for chunk in chunks)
        if on_ready is not None and ready > published:
            published = ready
            on_ready([chunk.payload for chunk in chunks])

    def submit_chunk(chunk: _Chunk) -> None:
        job_id, _trace = submit(token=token, file_path=chunk.path, model=model, optional_payload=optional_payload, base_url=base_url)
        chunk.jobs.append((job_id, clock()))
        chunk.submits += 1
        print(f"paddle-chunks: chunk {chunk.start + 1}-{chunk.end} submitted job={job_id} (submit #{chunk.submits})", flush=True)

    done_pages = sum(c.pages for c in chunks if c.payload is not None)
    _emit_progress(done_pages, total)
    publish_ready()
    waiting = [c for c in chunks if c.payload is None]
    while any(c.payload is None for c in chunks):
        active = [c for c in chunks if c.payload is None and c.jobs]
        while waiting and len(active) < workers:
            chunk = waiting.pop(0)
            submit_chunk(chunk)
            active.append(chunk)
        for chunk in active:
            for job_id, _submitted in list(chunk.jobs):
                if chunk.payload is not None:
                    break
                data = query(token=token, job_id=job_id, base_url=base_url)
                state = str(data.get("state", "") or "").strip()
                progress = dict(data.get("extractProgress") or {})
                if int(progress.get("extractedPages") or 0) > 0:
                    chunk.progressed = True
                if state == "done":
                    jsonl_url = str((data.get("resultUrl") or {}).get("jsonUrl", "") or "").strip()
                    payload = download(jsonl_url=jsonl_url) if jsonl_url else None
                    if not _complete(payload, chunk.pages):
                        raise RuntimeError(f"Paddle No. 1 {chunk.start + 1}-{chunk.end} The number of pages in the results page is incorrect（Should be {chunk.pages} Page）")
                    chunk.payload = payload
                    chunk.jobs.clear()
                    save_json(_chunk_result_path(raw_dir, chunk), payload, compact=True)
                    done_pages += chunk.pages
                    print(f"paddle-chunks: chunk {chunk.start + 1}-{chunk.end} done job={job_id}", flush=True)
                    _emit_progress(done_pages, total)
                    publish_ready()
                elif state == "failed":
                    chunk.jobs.remove((job_id, _submitted))
                    print(f"paddle-chunks: chunk {chunk.start + 1}-{chunk.end} job={job_id} failed: {data.get('errorMsg', '')}", flush=True)
                    if not chunk.jobs:
                        if chunk.submits >= MAX_SUBMITS_PER_CHUNK:
                            raise paddle_api.task_failed_error(
                                f"Paddle No. 1 {chunk.start + 1}-{chunk.end} Payment has been made {chunk.submits} Failed again：{data.get('errorMsg', '')}",
                                str(data.get("errorMsg", "") or ""),
                                code=data.get("errorCode"),
                            )
                        waiting.insert(0, chunk)
        # Preventing queues from getting stuck：There are no more films to submit，One of the documents I submitted was not recognized at all, and it was still incomplete after a long time，Please submit another one
        if not waiting:
            for chunk in chunks:
                if chunk.payload is None and chunk.jobs and not chunk.hedged and not chunk.progressed:
                    if clock() - chunk.jobs[0][1] >= hedge_seconds and chunk.submits < MAX_SUBMITS_PER_CHUNK:
                        chunk.hedged = True
                        print(f"paddle-chunks: chunk {chunk.start + 1}-{chunk.end} still queued after {hedge_seconds}s; submitting again", flush=True)
                        submit_chunk(chunk)
        if any(c.payload is None for c in chunks):
            sleep(POLL_SECONDS)
    return [chunk.payload for chunk in chunks]


def run_paddle_chunked_to_job_dir(args: SimpleNamespace, *, api=None) -> tuple[Path, Path, Path, Path]:
    """Return value and `paddle_runner.run_paddle_to_job_dir` Same：(Task Directory, Original text, Original results, Normalize the document).`api` Provide only a fake interface for testing."""
    token = paddle_api.get_paddle_token(explicit_value=getattr(args, "paddle_token", ""))
    if not token:
        raise RuntimeError("Missing Paddle token. Set RETAIN_PADDLE_API_TOKEN or backend/pipeline/.env/paddle.env.")
    job_dirs = job_dirs_from_explicit_args(args)
    job_dirs.source_dir.mkdir(parents=True, exist_ok=True)
    source_pdf = prepare_source_pdf(args, job_dirs.source_dir)
    model = paddle_api.normalize_model_name(getattr(args, "paddle_model", ""))
    optional_payload = paddle_api.build_optional_payload(getattr(args, "paddle_model", ""))
    base_url = str(getattr(args, "paddle_api_url", "") or "").strip() or paddle_api.PADDLE_BASE_URL
    provider_result_json_path = job_dirs.ocr_dir / "result.json"
    normalized_json_path = job_dirs.ocr_dir / "normalized" / "document.v1.json"
    normalized_report_json_path = normalized_json_path.with_name(DOCUMENT_SCHEMA_REPORT_FILE_NAME)
    with fitz.open(source_pdf) as source:
        total_pages = source.page_count
        page_sizes = [(float(page.rect.width), float(page.rect.height)) for page in source]
    stream = OcrStreamWriter(job_dirs.ocr_dir, provider="paddle", total_pages=total_pages)
    pages_per_chunk = chunk_pages() or total_pages
    ranges = chunk_ranges(total_pages, pages_per_chunk)

    def publish(chunk_payloads: list[dict | None]) -> None:
        filled = [
            payload if payload is not None else placeholder_chunk(page_sizes[start:end])
            for payload, (start, end) in zip(chunk_payloads, ranges)
        ]
        ready = [
            index
            for payload, (start, end) in zip(chunk_payloads, ranges)
            if payload is not None
            for index in range(start, end)
        ]
        document, _report = build_normalized_document_for_paddle(
            provider_result_json_path=provider_result_json_path,
            source_pdf_path=source_pdf,
            document_id=job_dirs.root.name,
            provider_version=model,
            provider_payload=merge_paddle_chunks(filled),
        )
        stream.publish(document, ready_page_indices=ready)

    api_kwargs = dict(api or {})
    try:
        payloads = request_chunks(
            source_pdf,
            job_dirs.ocr_dir / RAW_DIR_NAME,
            token=token,
            model=model,
            optional_payload=optional_payload,
            base_url=base_url,
            pages_per_chunk=pages_per_chunk,
            workers=max(1, int(_env_number(WORKERS_ENV, DEFAULT_WORKERS))),
            hedge_seconds=_env_number(HEDGE_SECONDS_ENV, DEFAULT_HEDGE_SECONDS),
            on_ready=publish,
            **api_kwargs,
        )
        payload = merge_paddle_chunks(payloads)
        payload["_meta"]["provider"] = "paddle"
        payload["_meta"]["transport"] = "official_http_chunked"
        save_json(provider_result_json_path, payload, compact=True)
        markdown_path = materialize_paddle_markdown_artifacts(payload=payload, job_root=job_dirs.root)
        if markdown_path is not None:
            print(f"published markdown: {markdown_path}", flush=True)
        save_normalized_document_for_paddle(
            provider_result_json_path=provider_result_json_path,
            source_pdf_path=source_pdf,
            normalized_json_path=normalized_json_path,
            normalized_report_json_path=normalized_report_json_path,
            document_id=job_dirs.root.name,
            provider_version=model,
            provider_payload=payload,
        )
        stream.publish(json.loads(normalized_json_path.read_text(encoding="utf-8")), done=True)
    except BaseException as error:
        stream.fail(
            f"{type(error).__name__}: {str(error).splitlines()[0] if str(error) else ''}",
            upstream=upstream_info(error, context_provider="paddle"),
        )
        raise
    print(f"job dir: {job_dirs.root}", flush=True)
    return job_dirs.root, source_pdf, provider_result_json_path, normalized_json_path


__all__ = [
    "chunk_pages",
    "merge_paddle_chunks",
    "placeholder_chunk",
    "request_chunks",
    "run_paddle_chunked_to_job_dir",
]
