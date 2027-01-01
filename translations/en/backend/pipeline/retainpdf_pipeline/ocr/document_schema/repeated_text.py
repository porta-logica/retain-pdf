"""Identify rotation：When the same sentence is repeated many times, only one instance remains（2026-12-27 Start）.

Model for recognizing characters from images（PaddleOCR-VL,GLM-OCR）I sometimes find myself unable to stop eating a particular food，Keep writing the same sentence over and over again. This is a real-life example：One sentence connected to 533 Spanning,
Another sentence following 98 Spread，The original text only mentions it once. These words will still be translated and will cost money，The translation is also unreadable.

The rules are very strict，It's better to miss the content than to display incorrect information：

- Focus only on the main text, titles, and comments（`PROSE_LABELS`）；Ignore tables, code, formulas, and the table of contents，It is normal for that entire line to be repeated.
- Continuously `MIN_REPEATS` That's the minimum requirement. This device 128 Identification results, approximately 14.8 Within the 10,000 main content blocks，Normal content, all on one line, repeating at most once 3 Widest coverage within the industry 9 All over.
- The repeated section should be phrased as a complete sentence（Remove LaTeX After the command, there are several other different words），Dot, placeholder `XXXX` Not included.

In two passes：First, search across the entire row（One line，Or, arrange them in rows, alternating between the two），Search again within each line.OCR The original results remain unchanged；How much was deducted?
`metadata.repeated_text_collapsed`，Which pages are recorded in the document? `derived.repeated_text` And in the normalization report.
"""

from __future__ import annotations

import re

MIN_REPEATS = 10
# When repeating in groups of a few lines，A maximum of a few lines.
MAX_CYCLE_LINES = 8
METADATA_KEY = "repeated_text_collapsed"

PROSE_LABELS = frozenset(
    {
        "abstract",
        "aside_text",
        "chart_title",
        "doc_title",
        "figure_title",
        "footer",
        "footnote",
        "header",
        "paragraph_title",
        "reference",
        "reference_content",
        "table_title",
        "text",
        "vertical_text",
        "vision_footnote",
    }
)

_INLINE_RE = re.compile(r"(\S.{3,199}?)\1{%d,}" % (MIN_REPEATS - 1))
_LATEX_COMMAND_RE = re.compile(r"\\[A-Za-z]+")
_EXCERPT_CHARS = 80


def _reads_like_words(unit: str) -> bool:
    letters = [char for char in _LATEX_COMMAND_RE.sub(" ", unit) if char.isalpha()]
    # One Chinese character replaces two letters.
    weight = sum(2 if ord(char) >= 0x2E80 else 1 for char in letters)
    return weight >= 6 and len(set(letters)) >= 4


def _collapse_lines(lines: list[str], runs: list[dict]) -> list[str]:
    # When comparing, don't consider blank lines or whitespace at the beginning or end of lines；The original lines remain as they are.
    filled = [(index, line.strip()) for index, line in enumerate(lines) if line.strip()]
    keys = [key for _index, key in filled]
    dropped: set[int] = set()
    start = 0
    while start < len(keys):
        for size in range(1, MAX_CYCLE_LINES + 1):
            unit = keys[start : start + size]
            end = start + size
            while len(unit) == size and keys[end : end + size] == unit:
                end += size
            count = (end - start) // size
            if count >= MIN_REPEATS and _reads_like_words(" ".join(unit)):
                runs.append({"text": " ".join(unit)[:_EXCERPT_CHARS], "count": count})
                # Remove the empty lines in the middle of each pair.
                dropped.update(range(filled[start + size - 1][0] + 1, filled[end - 1][0] + 1))
                start = end
                break
        else:
            start += 1
    return [line for index, line in enumerate(lines) if index not in dropped]


def _collapse_inline(line: str, runs: list[dict]) -> str:
    def keep_one(match: re.Match) -> str:
        unit = match.group(1)
        if not _reads_like_words(unit):
            return match.group(0)
        runs.append({"text": unit.strip()[:_EXCERPT_CHARS], "count": len(match.group(0)) // len(unit)})
        return unit

    return _INLINE_RE.sub(keep_one, line)


def collapse_repeated_text(text: str) -> tuple[str, list[dict]]:
    """Return the text after removing duplicates，What was removed?：`[{"text": The beginning of that sentence, "count": It was played several times in a row}]`If the item is not found, return it as is, or an empty list."""
    runs: list[dict] = []
    lines = _collapse_lines(text.split("\n"), runs)
    lines = [_collapse_inline(line, runs) for line in lines]
    return ("\n".join(lines), runs) if runs else (text, runs)


def collapse_repeated_blocks(parsing_res_list: list) -> tuple[list, dict[int, dict]]:
    """One page Paddle The block-like shape：Remove duplicate entries within the text block. Return the new list（The information received remains unchanged）And `{Block number: Combine into blocks metadata Content}`."""
    blocks = list(parsing_res_list)
    collapsed: dict[int, dict] = {}
    for order, block in enumerate(blocks):
        if not isinstance(block, dict) or str(block.get("block_label") or "").strip().lower() not in PROSE_LABELS:
            continue
        text, runs = collapse_repeated_text(str(block.get("block_content") or ""))
        if not runs:
            continue
        blocks[order] = {**block, "block_content": text}
        collapsed[order] = {
            METADATA_KEY: {"removed_count": sum(run["count"] - 1 for run in runs), "runs": runs},
        }
    return blocks, collapsed


def record_repeated_text(document: dict) -> dict:
    """Consolidate records from each section into `derived.repeated_text`：Which pages?（From 1 Number）、Several blocks, remove it several times. If not, don't write anything，Return an empty dictionary."""
    pages: list[int] = []
    block_count = removed_count = 0
    for page in document.get("pages") or []:
        records = [
            record
            for block in page.get("blocks") or []
            if isinstance(record := (block.get("metadata") or {}).get(METADATA_KEY), dict)
        ]
        if records:
            pages.append(int(page.get("page_index", 0) or 0) + 1)
            block_count += len(records)
            removed_count += sum(int(record.get("removed_count", 0) or 0) for record in records)
    if not pages:
        return {}
    summary = {"pages": pages, "block_count": block_count, "removed_count": removed_count}
    document.setdefault("derived", {})["repeated_text"] = summary
    return summary


__all__ = [
    "METADATA_KEY",
    "MIN_REPEATS",
    "PROSE_LABELS",
    "collapse_repeated_blocks",
    "collapse_repeated_text",
    "record_repeated_text",
]
