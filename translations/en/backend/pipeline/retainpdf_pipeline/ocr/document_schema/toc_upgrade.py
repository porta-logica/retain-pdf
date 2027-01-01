"""Old Identification Results - Deletion Directory（2026-11-29）：When re-translating and reusing existing task specifications，The table of contents hasn't been organized into sections according to the current rules，As is PDF Let's disassemble it again.

Users in the DevStack environment clicked "Re-translate" on the old book，The translation and typesetting of the new task should be based on the original task 11-25 Normalization document.v1.json：The table of contents is still a single, unbroken block
``table_of_contents``，In-place replacement（``render/output/toc_replace``）No items available for exchange，Return the entire piece for re-layout. The repair method is to automatically re-sew when re-laying
（``translate/toc_upgrade_stage.py`` Adjust here，The results are saved within this specific task，Do not modify the original task file），Record of seeing
docs/ops/planning/toc-agent/20261129-Rebuild the directory after disassembly.md.

Two directories to be updated：

- **The entire table of contents**（``_is_toc_block``，11-25 Previously, it was standardized）：Just like when normalizing，Payment ``split_toc_blocks_with_text_layer`` Disassemble；
- **Items recovered using the old dismantling method**（11-25 To 11-28 Methods for disassembly：There are ``toc_entry``，None ``toc_entry_title_lines``，In-place replacement is not necessary）：
  Press ``toc_split_parent_block_id`` Combine a set of items and page numbers into a single directory（Frame ``toc_split_parent_bbox``，The old format used a combination of title and page number within a single box，
  Use the same method as when reading aloud with context ``_group_region``），Let's break it down again according to the current rules. The resulting items are fewer than before（The frame is assembled，May have missed something），This group will not move，
  It's the same as the old item（Layout, return to original, rearrange）.

The text layer cannot be read（Scanned documents, etc.）The situation remains unchanged. Only the incoming documents are modified，Do not read or write files.
"""
from __future__ import annotations

import copy

from retainpdf_pipeline.ocr.document_schema.toc_pages import ENTRY_STRUCTURE_ROLE
from retainpdf_pipeline.ocr.document_schema.toc_pages import SPLIT_STRUCTURE_ROLES
from retainpdf_pipeline.ocr.document_schema.toc_pages import _group_region
from retainpdf_pipeline.ocr.document_schema.toc_pages import _is_toc_block
from retainpdf_pipeline.ocr.document_schema.toc_pages import split_toc_blocks_with_text_layer

# The current method of recording the demolition process includes this field for each record（In-place replacement: Simply tap to erase and write）；The entries for the old dismantling method are missing
TITLE_LINES_KEY = "toc_entry_title_lines"
_TEMP_PARENT_PREFIX = "toc-upgrade-parent-"


def _metadata(block: dict) -> dict:
    metadata = block.get("metadata")
    return metadata if isinstance(metadata, dict) else {}


def _legacy_groups(document: dict) -> dict[tuple[int, str], list[dict]]:
    """The list of items obtained from the old dismantling method：(Page number, Original directory block number) → The items and page number blocks in this set（In the order specified on the page）."""
    groups: dict[tuple[int, str], list[dict]] = {}
    for page_index, page in enumerate(document.get("pages") or []):
        blocks = page.get("blocks") or []
        legacy_parents = {
            str(_metadata(block).get("toc_split_parent_block_id") or "")
            for block in blocks
            if block.get("structure_role") == ENTRY_STRUCTURE_ROLE and TITLE_LINES_KEY not in _metadata(block)
        }
        legacy_parents.discard("")
        for block in blocks:
            parent_id = str(_metadata(block).get("toc_split_parent_block_id") or "")
            if block.get("structure_role") in SPLIT_STRUCTURE_ROLES and parent_id in legacy_parents:
                groups.setdefault((page_index, parent_id), []).append(block)
    return groups


def toc_upgrade_needs(document: dict) -> dict[str, int]:
    """Should we dismantle it again?：The complete table of contents includes several sections, and each section contains a number of older, outdated methods. Both are… 0 No need to refill."""
    whole = sum(
        1 for page in document.get("pages") or [] for block in page.get("blocks") or [] if _is_toc_block(block)
    )
    return {"whole_blocks": whole, "legacy_groups": len(_legacy_groups(document))}


def _restored_parent(group: list[dict], temp_id: str) -> dict | None:
    """Consolidate a set of items from the old method into a single directory（When unzipping, the items are copied directly from the original directory structure，Copy all fields, remove the item's own fields）."""
    region = _group_region(group)
    if region is None:
        return None
    base = next((block for block in group if block.get("structure_role") == ENTRY_STRUCTURE_ROLE), group[0])
    parent = copy.deepcopy({key: value for key, value in base.items() if key not in ("lines", "segments")})
    metadata = {
        key: value
        for key, value in _metadata(base).items()
        if not key.startswith("toc_") and not key.startswith("fixed_translation")
    }
    metadata.update(structure_role="table_of_contents", layout_role="toc", semantic_role="table_of_contents")
    texts = [
        str(block.get("text") or "") for block in group if block.get("structure_role") == ENTRY_STRUCTURE_ROLE
    ]
    text = "\n".join(value for value in texts if value)
    box = [round(float(value), 3) for value in region]
    parent.update(
        block_id=temp_id,
        bbox=list(box),
        geometry={"bbox": list(box)},
        text=text,
        sub_type="table_of_contents",
        structure_role="table_of_contents",
        layout_role="toc",
        semantic_role="table_of_contents",
        tags=["table_of_contents", "toc"],
        content={"kind": "text", "text": text, "line_texts": [value for value in texts if value]},
        metadata=metadata,
    )
    return parent


def _restore_groups(document: dict, groups: dict[tuple[int, str], list[dict]],
                    attempt: set[tuple[int, str]]) -> dict[tuple[int, str], str]:
    """In the document, replace the group to be disassembled with a complete directory（Place it in the first position of this set），Reply Group → Temporary block number."""
    temp_ids: dict[tuple[int, str], str] = {}
    pages = document.get("pages") or []
    for number, key in enumerate(sorted(attempt)):
        page_index, parent_id = key
        page = pages[page_index]
        members = {id(block) for block in groups[key]}
        temp_id = f"{_TEMP_PARENT_PREFIX}{number}"
        parent = _restored_parent(groups[key], temp_id)
        if parent is None:
            continue
        rebuilt: list[dict] = []
        placed = False
        for block in page.get("blocks") or []:
            if id(block) in members:
                if not placed:
                    rebuilt.append(parent)
                    placed = True
                continue
            rebuilt.append(block)
        page["blocks"] = rebuilt
        temp_ids[key] = temp_id
    return temp_ids


def _resplit_entries(document: dict, page_index: int, temp_id: str) -> int:
    page = (document.get("pages") or [])[page_index]
    return sum(
        1
        for block in page.get("blocks") or []
        if block.get("structure_role") == ENTRY_STRUCTURE_ROLE
        and _metadata(block).get("toc_split_parent_block_id") == temp_id
        and TITLE_LINES_KEY in _metadata(block)
    )


def upgrade_toc_blocks(document: dict, pdf) -> dict[str, int]:
    """As is PDF Text-level directory structure，Modify directly ``document``. Revert to statistics：``split``（I have disassembled a few directories，Old assembly with heavy dismantling）,
    ``legacy_groups``（Number of groups in the old dismantling method）,``legacy_resplit``（Number of successful disassemblies）.``split`` For 0 The document remained completely unchanged.

    First, completely reassemble the old group, then disassemble it again；The items that were re-assembled had fewer pieces than the original assembly, and the remaining pieces were re-assembled from scratch（Full-page re-formatting with block-style structure，Broken groups cannot be rolled back individually），
    Until there are no more losing teams."""
    groups = _legacy_groups(document)
    old_counts = {
        key: sum(1 for block in blocks if block.get("structure_role") == ENTRY_STRUCTURE_ROLE)
        for key, blocks in groups.items()
    }
    attempt = set(groups)
    while True:
        trial = copy.deepcopy(document)
        trial_groups = _legacy_groups(trial)
        temp_ids = _restore_groups(trial, trial_groups, attempt)
        split = split_toc_blocks_with_text_layer(trial, pdf)
        failed = {
            key for key in attempt
            if key not in temp_ids or _resplit_entries(trial, key[0], temp_ids[key]) < old_counts[key]
        }
        if not failed:
            break
        attempt -= failed
    if not split:
        return {"split": 0, "legacy_groups": len(groups), "legacy_resplit": 0}
    # Revert the temporary block number to the original directory block number（Organize by context: Group items on a single page）
    for key, temp_id in temp_ids.items():
        page = (trial.get("pages") or [])[key[0]]
        for block in page.get("blocks") or []:
            metadata = _metadata(block)
            if metadata.get("toc_split_parent_block_id") == temp_id:
                metadata["toc_split_parent_block_id"] = key[1]
    document.clear()
    document.update(trial)
    return {"split": split, "legacy_groups": len(groups), "legacy_resplit": len(temp_ids)}


__all__ = ["TITLE_LINES_KEY", "toc_upgrade_needs", "upgrade_toc_blocks"]
