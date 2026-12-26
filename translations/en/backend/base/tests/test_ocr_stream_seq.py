"""Streamlined list seq Next, clear out the old list numbers and the old list of failures（2026-11-26，State Management Z5 / S46、Appendix A-N3）。"""

from __future__ import annotations

import json
from pathlib import Path

from retainpdf_base.ocr_stream import OcrStreamWriter
from retainpdf_base.ocr_stream import manifest_path
from retainpdf_base.ocr_stream import read_ocr_stream
from retainpdf_base.ocr_stream import wait_for_ocr_stream


def _write_manifest(ocr_dir: Path, **fields: object) -> None:
    path = manifest_path(ocr_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": "ocr_stream_v1",
        "provider": "glm_ocr",
        "ready_pages": 2,
        "ready_page_indices": [0, 1],
        "total_pages": 3,
        "done": False,
        "failed": False,
        "error": "",
        **fields,
    }
    path.write_text(json.dumps(payload), encoding="utf-8")


def _no_wait(_seconds: float) -> None:
    raise AssertionError("The party on one side should not wait any longer")


def test_stream_writer_continues_the_seq_of_an_unfinished_old_manifest(tmp_path: Path) -> None:
    """The old list stopped at seq=4（Process killed，Not written done/failed），The person I was reading with has already read it；New round of full-hit cache, directly write done。
    New list before repair seq Yes 1，The side I'm reading from always expects a proportional increase 4 The new version."""
    _write_manifest(tmp_path, seq=4)
    writer = OcrStreamWriter(tmp_path, provider="glm_ocr", total_pages=3)
    writer.publish({"pages": [{}, {}, {}]}, done=True)
    state = wait_for_ocr_stream(tmp_path, after_seq=4, sleep=_no_wait)
    assert state.seq == 5 and state.done


def test_stream_writer_clears_an_old_failed_manifest_when_it_starts(tmp_path: Path) -> None:
    """The old list is failed：The new round hasn't released the first version yet，If one side reads a previous failure, they will immediately quit. Clear everything when starting a new game."""
    _write_manifest(tmp_path, seq=3, failed=True, error="old run failed")
    writer = OcrStreamWriter(tmp_path, provider="glm_ocr", total_pages=3)
    assert read_ocr_stream(tmp_path) is None
    writer.publish({"pages": [{}, {}, {}]}, ready_page_indices=[0])
    state = read_ocr_stream(tmp_path)
    assert state is not None and state.seq == 4 and not state.failed
