"""Rebuild the directory after disassembly（2026-11-29）The marking file：Translation phase: write, rendering phase: read，Both sides agree on this.

Re-translate and reuse existing, normalized documentation and directories that were not originally structured according to the current rules，Translation Stage（``retainpdf_pipeline.translate.toc_upgrade_stage``）
Save the documents resulting from the post-audit to this task ``ocr/normalized/document.v1.json``，Finally, write this tag（``ocr/normalized/toc-upgrade.v1.json``），
Remember that it was derived from that particular document. Render（``render/workflow/prepare_stage.document_path_for_render``）Received spec It also pointed to the original document，
Refer to the markings ``from`` If it matches, use this version for this task——The translation was done by referring to the block numbers after the "补拆" (patching) process. It only relies on the standard library.
"""
from __future__ import annotations

import json
from pathlib import Path

from retainpdf_base.output_layout import OCR_DIR_NAME

NORMALIZED_DIR_NAME = "normalized"
DOCUMENT_FILE_NAME = "document.v1.json"
MARKER_FILE_NAME = "toc-upgrade.v1.json"
MARKER_SCHEMA = "retainpdf.toc_upgrade.v1"


def own_document_path(job_root: Path | str) -> Path:
    """Specify the location of the standardized documentation for each task（Documents related to the post-demolition should be written here）。"""
    return Path(job_root) / OCR_DIR_NAME / NORMALIZED_DIR_NAME / DOCUMENT_FILE_NAME


def marker_path(job_root: Path | str) -> Path:
    return Path(job_root) / OCR_DIR_NAME / NORMALIZED_DIR_NAME / MARKER_FILE_NAME


def read_marker(job_root: Path | str) -> dict | None:
    """Read mark；No, I can't read it, the format is incorrect, please re-send None。"""
    try:
        payload = json.loads(marker_path(job_root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(payload, dict) or payload.get("schema") != MARKER_SCHEMA:
        return None
    return payload


def upgraded_document_for(job_root: Path | str, original: Path | str) -> Path | None:
    """``original`` The documents that have been re-revised and re-revised are still present in this task，Reply to it；Otherwise, please reply None。"""
    marker = read_marker(job_root)
    if marker is None or str(marker.get("from") or "") != str(Path(original).resolve()):
        return None
    document = own_document_path(job_root)
    return document if document.is_file() else None


__all__ = [
    "DOCUMENT_FILE_NAME",
    "MARKER_FILE_NAME",
    "MARKER_SCHEMA",
    "NORMALIZED_DIR_NAME",
    "marker_path",
    "own_document_path",
    "read_marker",
    "upgraded_document_for",
]
