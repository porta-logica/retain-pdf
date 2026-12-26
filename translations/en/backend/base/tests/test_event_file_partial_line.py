"""Half-line at the end of the event file（2026-11-26，State Management Z5 / S29、Appendix B-N1）。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from retainpdf_base.contracts import PIPELINE_EVENTS_FILE_NAME
from retainpdf_base.events import PipelineEventWriter


def _writer(tmp_path: Path) -> PipelineEventWriter:
    return PipelineEventWriter(job_id="job-1", job_root=tmp_path, logs_dir=tmp_path / "logs")


def _emit(writer: PipelineEventWriter, count: int) -> list[int]:
    return [
        writer.emit(level="info", stage="translating", event_type="stage_progress", message="m")["seq"]
        for _ in range(count)
    ]


def test_partial_trailing_event_line_is_dropped_so_resumes_keep_seq_increasing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A Send 1–5，Write the next 6 Murdered during the performance（One line）；B Continuing run 3 Line；C Let's continue running.Rust Requirement: Same attempt、At the same stage seq Strictly increasing，
    Before the repair C The first item equals B The last one，Verdict seq Failed completely, from start to finish."""
    seqs = _emit(_writer(tmp_path), 5)
    events = tmp_path / "logs" / PIPELINE_EVENTS_FILE_NAME
    with events.open("ab") as handle:
        handle.write(b'{"job_id": "job-1", "seq": 6, "ts": "2026-11-')
    seqs += _emit(_writer(tmp_path), 3)
    seqs += _emit(_writer(tmp_path), 1)
    capsys.readouterr()

    assert seqs == sorted(set(seqs)), f"seq Rewind or repeat: {seqs}"
    lines = events.read_bytes().split(b"\n")
    assert lines[-1] == b"", "The file must end with a newline character"
    records = [json.loads(line) for line in lines[:-1]]
    assert [record["seq"] for record in records] == seqs, "Cut off half a line，Each line represents a complete sentence"


def test_event_file_without_partial_line_is_left_as_is(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _emit(_writer(tmp_path), 2)
    events = tmp_path / "logs" / PIPELINE_EVENTS_FILE_NAME
    before = events.read_bytes()
    assert _emit(_writer(tmp_path), 1) == [3]
    assert events.read_bytes().startswith(before)
    capsys.readouterr()
