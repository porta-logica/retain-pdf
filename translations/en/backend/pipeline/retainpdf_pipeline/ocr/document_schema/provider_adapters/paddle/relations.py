from __future__ import annotations

from html import unescape
import re

from retainpdf_pipeline.ocr.document_schema.provider_adapters.common import classify_with_previous_anchor
from retainpdf_pipeline.ocr.document_schema.provider_adapters.paddle.block_labels import map_block_kind


_PADDLE_METADATA_TEXT_RE = re.compile(
    r"(?:^doi:|^cite this article as:|submit your manuscript here|open access|copyright|"
    r"authors declare|competing interests?|competing financial interest|funded by|received:|accepted:|published:|"
    r"supporting information is available free of charge|e-mail:|orcid)",
    re.I,
)
_PADDLE_METADATA_BULLET_RE = re.compile(
    r"^[•▪◦]\s*(?:doi:|cite this article as:|submit your manuscript here|open access|copyright|"
    r"authors declare|competing interests?|competing financial interest|funded by|received:|accepted:|published:|"
    r"supporting information is available free of charge|e-mail:|orcid)",
    re.I,
)
_ASCII_WORD_RE = re.compile(r"[A-Za-z0-9]+(?:[-'][A-Za-z0-9]+)?")
# In the reference section at the end of the article, only the title "References" is left in the original Chinese：The items below it don't need to be translated（reference_content → skip_translation），
# Keep the title and entries in English. Acknowledgements / Author contributions / Disclaimer / The main text below each subheading, such as "Funding," will also be translated，
# Subheadings must also be translated——I had previously taken some of them（Furthermore, it only recognizes American spelling）Verdict metadata，Mixed English and Chinese on the same page，
# Also, and MinerU（All cases will be judged heading And translate）Inconsistent.
# "Keywords: …" "Similarity is no longer a metadata clue."：MinerU Verdict body And translate.
_REFERENCE_SECTION_HEADINGS = {
    "reference",
    "references",
    "references and notes",
    "bibliography",
    "works cited",
    "literature cited",
}


def classify_page_blocks(parsing_res_list: list[dict]) -> list[tuple[str, str, list[str], dict]]:
    body_flow_start_order = _body_flow_start_order(parsing_res_list)

    def resolver(block: dict, previous_anchor: tuple[str, int] | None) -> tuple[str, str, list[str], dict]:
        return _resolve_block_kind(
            block,
            previous_anchor,
            order=int(block.get("__rp_order__", -1) or -1),
            body_flow_start_order=body_flow_start_order,
        )

    enriched_blocks = [
        {
            **dict(block or {}),
            "__rp_order__": order,
        }
        for order, block in enumerate(parsing_res_list or [])
    ]
    return classify_with_previous_anchor(
        enriched_blocks,
        label_getter=lambda block: str(block.get("block_label", "") or ""),
        resolver=resolver,
        anchor_getter=lambda kind: (kind[0], kind[1]),
    )


def _resolve_block_kind(
    block: dict,
    previous_anchor: tuple[str, int] | None,
    *,
    order: int,
    body_flow_start_order: int,
) -> tuple[str, str, list[str], dict]:
    raw_label = str(block.get("block_label", "") or "")
    text = str(block.get("block_content", "") or "").strip()
    label = raw_label.strip().lower()
    if label == "text" and body_flow_start_order >= 0 and 0 <= order < body_flow_start_order:
        return "text", "metadata", ["metadata", "skip_translation"], {"front_matter_text": True}
    if label == "text" and _looks_like_metadata_text(text):
        return "text", "metadata", ["metadata", "skip_translation"], {"metadata_text_cue": True}
    if label == "paragraph_title" and _looks_like_reference_section_heading(text):
        return "text", "metadata", ["metadata", "skip_translation"], {"reference_section_heading": True}
    if label == "figure_title":
        return resolve_figure_title(text=text, previous_anchor=previous_anchor)
    if label == "vision_footnote":
        return resolve_vision_footnote(text=text, previous_anchor=previous_anchor)
    return map_block_kind(raw_label, text=text)


def resolve_figure_title(
    *,
    text: str,
    previous_anchor: tuple[str, int] | None,
) -> tuple[str, str, list[str], dict]:
    del previous_anchor
    plain_text = " ".join(unescape(re.sub(r"<[^>]+>", " ", text or "")).split())
    if re.match(r"^(?:table\b|Table(?:Grid)?\s*\d)", plain_text, flags=re.IGNORECASE):
        return "text", "table_caption", ["caption", "table_caption"], {"caption_target": "table"}
    return "text", "figure_caption", ["caption", "figure_caption"], {"caption_target": "figure"}


def resolve_vision_footnote(
    *,
    text: str,
    previous_anchor: tuple[str, int] | None,
) -> tuple[str, str, list[str], dict]:
    # First, let's look at the marker at the beginning，Now, let's look at the immediately preceding block，Finally, I check to see if the entire word is present in the text table / figure。Previously, we used substrings `"table" in Text`
    # First：stable,suitable,notable All figures are treated as table captions；Caption: "See" Table 2"Will also be included in the table name."（2026-10-29 Modify）.
    plain_text = " ".join(unescape(re.sub(r"<[^>]+>", " ", text or "")).split())
    lowered = plain_text.lower()
    table_footnote = ("text", "table_footnote", ["footnote", "table_footnote"], {"footnote_target": "table"})
    image_footnote = ("text", "image_footnote", ["footnote", "image_footnote"], {"footnote_target": "image"})
    if lowered.startswith("Note:") or re.match(r"^(?:table|tab\.)(?![a-z])", lowered):
        return table_footnote
    if lowered.startswith("Caption") or re.match(r"^(?:figure|fig\.)(?![a-z])", lowered):
        return image_footnote
    if previous_anchor:
        target = previous_anchor[0]
        if target in {"table_html", "table"}:
            return table_footnote
        if target in {"image_body", "image"}:
            return image_footnote
    if re.search(r"\btables?\b", lowered):
        return table_footnote
    if re.search(r"\b(?:figures?|fig\.)(?![a-z])", lowered):
        return image_footnote
    return "text", "footnote", ["footnote"], {"footnote_target": "unknown"}


def _body_flow_start_order(parsing_res_list: list[dict]) -> int:
    has_front_matter = False
    front_matter_end_order = -1
    for order, block in enumerate(parsing_res_list or []):
        label = str((block.get("block_label", "") or "")).strip().lower()
        text = " ".join(str(block.get("block_content", "") or "").split()).strip().lower()
        if label in {"doc_title", "abstract"}:
            has_front_matter = True
            front_matter_end_order = order
            continue
        if label == "paragraph_title" and text == "abstract":
            has_front_matter = True
            front_matter_end_order = order
            continue
    if not has_front_matter:
        return -1

    for order, block in enumerate(parsing_res_list or []):
        if order <= front_matter_end_order:
            continue
        label = str((block.get("block_label", "") or "")).strip().lower()
        text = " ".join(str(block.get("block_content", "") or "").split()).strip().lower()
        if label == "paragraph_title" and text and text != "abstract" and not _looks_like_reference_section_heading(text):
            return order
        if label in {"text", "abstract"} and text and not _looks_like_metadata_text(text):
            return order
    return -1


# The key phrase appears within the paragraph，Only short sentences are considered metadata. Copyright / Funding / The disclaimer itself is supposed to be just a couple of sentences；
# The main text also mentioned a phrase: "copyrighted by""funded by""open access"Very common"，I used to not consider the length，
# The entire text（Actual test segment 189 Methodological description of terms）It is treated as metadata and skipped/not translated.
# The clue appears at the beginning（"Received: …","Funding: …"）The statement can be longer，The upper limit has been relaxed.
_METADATA_CUE_MID_MAX_WORDS = 40
_METADATA_CUE_START_MAX_WORDS = 80


def _looks_like_metadata_text(text: str) -> bool:
    compact = " ".join((text or "").split()).strip()
    if not compact:
        return False
    if _is_short_metadata_bullet(compact):
        return True
    match = _PADDLE_METADATA_TEXT_RE.search(compact)
    if not match:
        return False
    words = _ascii_word_count(compact)
    if match.start() == 0:
        return words <= _METADATA_CUE_START_MAX_WORDS
    return words <= _METADATA_CUE_MID_MAX_WORDS


def _looks_like_reference_section_heading(text: str) -> bool:
    compact = " ".join((text or "").split()).strip().lower()
    return compact in _REFERENCE_SECTION_HEADINGS


def _ascii_word_count(text: str) -> int:
    return len(_ASCII_WORD_RE.findall(text or ""))


def _is_short_metadata_bullet(text: str) -> bool:
    compact = " ".join((text or "").split()).strip()
    if not compact or not _PADDLE_METADATA_BULLET_RE.search(compact):
        return False
    return _ascii_word_count(compact) <= 24
