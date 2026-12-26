"""OCR Public announcement：OCR After completing each section，Take"As of now"The normalization document and the ready checklist should be placed in the task directory，The subsequent stages（Cross-lane and page-wise concatenation and translation）Don't wait for the whole thing OCR Stage.

2026-10-31 User："I think using 3 It is the best，This allows for speeds to reach their maximum potential"——OCR And translate simultaneously. One side is written as: OCR provider（GLM-OCR of
`glm_ocr_driver`、Paddle of `paddle_chunked`，All `retainpdf_pipeline`），One way to read the translation package is in a streaming mode（`retainpdf_translation_classic.workflow.streaming_flow`），
Therefore, it is placed in the base package that relies on both sides.

- `ocr/stream/document.v1.json`：document.v1（Reduced to the original text PDF，The individual pages and the entire document must be consistent page by page）。 Place the page in its original position：
  No. 1 n The page is `pages[n]`；The pages that haven't been filled are blank pages（None），Read only the pages that are marked as ready.
- `ocr/stream/manifest.json`：`schema=ocr_stream_v1`、`seq`（Add once per publication 1；When running the same directory again, continue counting from the previous list，
  The old list was a failed attempt to clear things out at the beginning，Rust Pull up OCR Also, please review and correct the translation before finalizing it）、`ready_page_indices`（Ready page，From 0 Count, ascending order）、
  `ready_pages`（Number of pages ready）、`total_pages`、`done`、`failed`、`error`。
  Both files should be written atomically（First, create a temporary file, then rename it），When reading a document, you always get a complete version. Write the document first, then the checklist：The list indicates that the page is ready，It must be in the document.
- Pages that are ready may not necessarily be connected（2026-11-01 Start）：Paddle Submit in parallel per film，The subsequent films are often completed before the first film（Actual test result: 21–34 Page 7 Done in seconds，
  No. 1 1–10 Queue up for the page 46 Second），Once a movie is finished, announce it，First, translate the pages that have already been translated.GLM-OCR Serial，The first few pages are always ready.
  None `ready_page_indices` The list（What was written before）The following is ready `ready_pages` Page.
- At the end `done=true`，The document is the entire document；When you fail `failed=true`、`error` Write the reason，Those of you who are reading this, don't wait any longer.
  A way to read upstream information when failure occurs `upstream: {provider, http_status, code}`（2026-11-23 Start，No time to write），
  The translation department has thrown it over `OcrStreamFailed` With it，Failure in structured `upstream` That's it OCR The mistake made by the service provider when they returned.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from typing import Callable

from retainpdf_base.io import load_json
from retainpdf_base.io import save_json_atomic
from retainpdf_base.upstream import tag_upstream

OCR_STREAM_SCHEMA = "ocr_stream_v1"
STREAM_DIR_NAME = "stream"
MANIFEST_FILE_NAME = "manifest.json"
DOCUMENT_FILE_NAME = "document.v1.json"


def stream_dir(ocr_dir: Path) -> Path:
    return Path(ocr_dir) / STREAM_DIR_NAME


def manifest_path(ocr_dir: Path) -> Path:
    return stream_dir(ocr_dir) / MANIFEST_FILE_NAME


def document_path(ocr_dir: Path) -> Path:
    return stream_dir(ocr_dir) / DOCUMENT_FILE_NAME


@dataclass(frozen=True)
class OcrStreamState:
    seq: int
    ready_pages: int
    total_pages: int
    done: bool
    failed: bool
    error: str
    document_path: Path
    # Ready page（From 0 Number）；Not necessarily connected，See module description
    ready_page_indices: frozenset[int] = frozenset()
    # When you fail OCR What did the service provider respond with?（{provider, http_status, code}），Without time, there is None
    upstream: dict[str, Any] | None = None


class OcrStreamWriter:
    def __init__(self, ocr_dir: Path, *, provider: str, total_pages: int) -> None:
        self._ocr_dir = Path(ocr_dir)
        self._provider = provider
        self._total_pages = int(total_pages)
        stream_dir(self._ocr_dir).mkdir(parents=True, exist_ok=True)
        # The same directory has been run before（Process killed, restarted OCR）：seq Then, proceed to count down from the old list，The person who read it only recognized the new version they had seen；
        # If the old list contains items that have failed, remove them，To avoid the situation where the first version hasn't been released yet，If one side of the reader encounters a previous failure, they should immediately stop reading（2026-11-26，Z5 / S46）。
        previous = read_ocr_stream(self._ocr_dir)
        self._seq = previous.seq if previous is not None else 0
        if previous is not None and previous.failed:
            manifest_path(self._ocr_dir).unlink(missing_ok=True)

    def publish(self, document: dict, *, done: bool = False, ready_page_indices=None) -> None:
        """`ready_page_indices` If not, it means all the pages in the document（The writing style in the previous few pages, where tasks are completed consecutively）；The only pages that are ready are these，The rest are placeholder pages."""
        page_count = len(document.get("pages") or [])
        if done or ready_page_indices is None:
            ready = list(range(page_count))
        else:
            ready = sorted({int(index) for index in ready_page_indices})
            if ready and (ready[0] < 0 or ready[-1] >= page_count):
                raise ValueError(f"ready pages {ready} out of range for a {page_count}-page stream document")
        save_json_atomic(document_path(self._ocr_dir), document)
        self._write_manifest(ready=ready, done=done)

    def fail(self, error: str, *, upstream: dict[str, Any] | None = None) -> None:
        state = read_ocr_stream(self._ocr_dir)
        ready = sorted(state.ready_page_indices) if state is not None else []
        self._write_manifest(ready=ready, done=False, failed=True, error=error, upstream=upstream)

    def _write_manifest(
        self,
        *,
        ready: list[int],
        done: bool,
        failed: bool = False,
        error: str = "",
        upstream: dict[str, Any] | None = None,
    ) -> None:
        self._seq += 1
        extra = {"upstream": upstream} if isinstance(upstream, dict) else {}
        save_json_atomic(
            manifest_path(self._ocr_dir),
            {
                "schema": OCR_STREAM_SCHEMA,
                "seq": self._seq,
                "provider": self._provider,
                "ready_pages": len(ready),
                "ready_page_indices": ready,
                "total_pages": self._total_pages,
                "done": bool(done),
                "failed": bool(failed),
                "error": str(error or "")[:500],
                "document": f"{STREAM_DIR_NAME}/{DOCUMENT_FILE_NAME}",
                "updated_at": time.time(),
                **extra,
            },
        )


class OcrStreamFailed(RuntimeError):
    """OCR That didn't work out（List `failed=true`）：The waiting party, please stop waiting."""


def wait_for_ocr_stream(
    ocr_dir: Path,
    *,
    after_seq: int = 0,
    poll_seconds: float = 0.5,
    sleep: Callable[[float], None] = time.sleep,
) -> OcrStreamState:
    """Once `after_seq` A new version of the list.OCR If you fail, give up `OcrStreamFailed`。

    Do not set the timeout manually：OCR When it gets stuck OCR Each process has its own"How long has it been since there has been any progress?"Timeout，It fails or is discarded after，The translation process will be stopped along with the task scheduling."""
    while True:
        state = read_ocr_stream(ocr_dir)
        if state is not None and state.failed:
            failed = OcrStreamFailed(f"OCR stream failed after {state.ready_pages}/{state.total_pages} pages: {state.error}")
            upstream = state.upstream or {}
            raise tag_upstream(
                failed,
                provider=str(upstream.get("provider") or ""),
                http_status=upstream.get("http_status"),
                code=upstream.get("code"),
            )
        if state is not None and state.seq > after_seq and state.ready_pages > 0:
            return state
        sleep(poll_seconds)


def read_ocr_stream(ocr_dir: Path) -> OcrStreamState | None:
    """To-do list；No, cannot read, not this version – return None（It hasn't been announced yet）。"""
    try:
        manifest = load_json(manifest_path(ocr_dir))
    except (OSError, ValueError):
        return None
    if not isinstance(manifest, dict) or manifest.get("schema") != OCR_STREAM_SCHEMA:
        return None
    ready_pages = int(manifest.get("ready_pages") or 0)
    indices = manifest.get("ready_page_indices")
    if isinstance(indices, list):
        ready = frozenset(int(index) for index in indices if isinstance(index, int) and index >= 0)
    else:
        ready = frozenset(range(ready_pages))
    return OcrStreamState(
        seq=int(manifest.get("seq") or 0),
        ready_pages=len(ready),
        ready_page_indices=ready,
        total_pages=int(manifest.get("total_pages") or 0),
        done=bool(manifest.get("done")),
        failed=bool(manifest.get("failed")),
        error=str(manifest.get("error") or ""),
        document_path=Path(ocr_dir) / str(manifest.get("document") or f"{STREAM_DIR_NAME}/{DOCUMENT_FILE_NAME}"),
        upstream=manifest.get("upstream") if isinstance(manifest.get("upstream"), dict) else None,
    )


__all__ = [
    "OCR_STREAM_SCHEMA",
    "OcrStreamFailed",
    "OcrStreamState",
    "OcrStreamWriter",
    "document_path",
    "manifest_path",
    "read_ocr_stream",
    "wait_for_ocr_stream",
]
