"""Signals that are unclear or ambiguous.2026-11-28 When it decides to ask, "When in doubt, ask," it decides whether or not to ask；2026-11-29 User changed it to "Let the model view the bounding box repeatedly on each page."，
The signal no longer determines whether or not to ask，As a reminder（``SIGNAL_HINTS``）Materials to be fed into the model："The rules suggest that there might be a problem here."：…」。``rules`` Previously, I only focused on the signal strength.

Each signal is a short code，Record the results in the output file, page by page. The thresholds are all located here，Adjusted based on the regression set（docs/ops/planning/toc-agent/20261128-R2：Understand the contextagent.md）.
"""
from __future__ import annotations

import re
import statistics

from retainpdf_toc_agent.context.draft import PAGE_RE
from retainpdf_toc_agent.context.draft import TEXT_LAYER_VISIBLE
from retainpdf_toc_agent.context.draft import PageDraft
from retainpdf_toc_agent.context.draft import page_descents
from retainpdf_toc_agent.match import title_key
from retainpdf_toc_agent.match import title_variants

SIGNAL_RULES_REJECTED = "rules_rejected"  # The rules don't apply here（Too few entries, incorrect page numbering, and many pages missing page numbers），Please provide only the candidates
SIGNAL_FEW_ENTRIES = "few_entries"  # Fewer items 3 Line
SIGNAL_FEW_PAGE_LABELS = "few_page_labels"  # There are fewer than half the items with page numbers
SIGNAL_PAGES_NOT_MONOTONIC = "pages_not_monotonic"  # Go back to the previous page
SIGNAL_TWO_COLUMNS = "two_columns"  # Two page number columns / Two-column
SIGNAL_PAGE_LEFT = "page_left"  # Page numbers on the left
SIGNAL_MANY_FONTS = "many_fonts"  # The words in the title have been used 3 More than 种 above fonts
SIGNAL_AUTHOR_LINE = "author_line_unrecognized"  # Text in italics or a smaller font size，I couldn't recognize the author
SIGNAL_MULTILINE_WITHOUT_PAGE = "multiline_without_page"  # Items with no page numbers
SIGNAL_INVISIBLE_TEXT = "invisible_text_layer"  # Scanned copy：The text layer is not visible（OCR Layer）Or, it may lack textual content（The boxes represent the detections found in the image）
SIGNAL_HEADINGS_UNMATCHED = "headings_unmatched"  # There are too few instances where the title and the content are perfectly aligned
SIGNAL_TRANSLATION_REJECTED = "translation_rejected"  # Table of Contents Translation Check Return Over（The numbers don't match：Chapter number and page number are mixed into the title）

SIGNALS = (
    SIGNAL_RULES_REJECTED,
    SIGNAL_FEW_ENTRIES,
    SIGNAL_FEW_PAGE_LABELS,
    SIGNAL_PAGES_NOT_MONOTONIC,
    SIGNAL_TWO_COLUMNS,
    SIGNAL_PAGE_LEFT,
    SIGNAL_MANY_FONTS,
    SIGNAL_AUTHOR_LINE,
    SIGNAL_MULTILINE_WITHOUT_PAGE,
    SIGNAL_INVISIBLE_TEXT,
    SIGNAL_HEADINGS_UNMATCHED,
    SIGNAL_TRANSLATION_REJECTED,
)

# Prompt for the model：Rules: Please point out any potential issues
SIGNAL_HINTS = {
    SIGNAL_RULES_REJECTED: "The rules don't apply here（Too few entries, reversed or missing page numbers），The following are just candidates，It's possible that the entire document is not a table of contents",
    SIGNAL_FEW_ENTRIES: "Fewer items 3 Line",
    SIGNAL_FEW_PAGE_LABELS: "There are fewer than half the items with page numbers：This could be because the title was split into multiple lines due to line wrapping，Or, the author's name or the column heading may be mistaken for the item title",
    SIGNAL_PAGES_NOT_MONOTONIC: "Go back to the previous page：Possible issues: incorrect splitting of entries, columns mixed together，Or, the entire page might not be a table of contents",
    SIGNAL_TWO_COLUMNS: "Similar to a two-column layout：The page numbers in the left sidebar are aligned in a single line in the middle，The words that were used as the title",
    SIGNAL_PAGE_LEFT: "The page numbers may be on the left，Was mistaken for a chapter heading",
    SIGNAL_MANY_FONTS: "The words in the title have been used 3 More than 种 above fonts：The tags, author line, and column name might be mixed in with the title",
    SIGNAL_AUTHOR_LINE: "There are lines that are all in italics, or lines that are one size smaller，It's possible that the author's name was mistakenly used as the title",
    SIGNAL_MULTILINE_WITHOUT_PAGE: "Items with multiple lines and no page numbers：They may have been connected together，Or, the title and the next line are connected",
    SIGNAL_INVISIBLE_TEXT: "Scanned copy：The bounding box was detected on the image，The characters are: OCR Recognized，There may be typos and inaccuracies",
    SIGNAL_HEADINGS_UNMATCHED: "The titles of the items and the main text often don't match：The item may have been split incorrectly",
    SIGNAL_TRANSLATION_REJECTED: "The numbers didn't match in the previous translation：Chapter numbers and page numbers may have been included in the title",
}

MIN_ENTRIES = 3
# Font：By gene family（"Times-Roman""Times-Bold"is a clan"，"LMRoman10""LMRoman12"is a clan"），This lineage can be considered to have at least two distinct branches；
# Title, tags, and author's name used 3 From family name above. When counting by font name，Bold + Regular + Italic + The standard math font directory will also illuminate（Returning set 20 Page）
MANY_FONTS = 3
MANY_FONTS_MIN_FRAGMENTS = 2
# Author's signature：Entire line in italics（The titles on this page are mostly not in italics），Or, it could be significantly smaller than this row
AUTHOR_SIZE_DROP = 1.0
# Two-column：A line of page number-like characters is placed on the left side，There are also words with a title on the right
TWO_COLUMN_SPLIT = 0.55
TWO_COLUMN_LINES = 3
# Page numbers on the left：The first part of each of these lines consists only of numbers, and this line does not have a page number
PAGE_LEFT_LINES = 3
# Compared to the main title：The main title must be at least this many characters long in order to...；Eligible items（More than two words）At least this many；If the proportion is less than this, it's considered low
HEADINGS_MIN = 10
HEADINGS_MIN_ENTRIES = 3
HEADINGS_MIN_SHARE = 0.3
# Reasons for returning a translation check，Related to the item（The numbers don't match：The chapter number and page numbers have been mixed in with the title，Or, the title has been split incorrectly）
TRANSLATION_REJECT_REASONS = frozenset({"number_changed", "number_missing"})
_PLAIN_NUMBER = re.compile(r"^\d{1,4}$")
_SUBSET_PREFIX = re.compile(r"^[A-Z]{6}\+")
_STYLE_WORDS = re.compile(
    r"(bold|italic|oblique|regular|roman|light|medium|semibold|demibold|black|heavy|book|condensed|narrow|mt|ps|psmt|std|pro)$")


def _font_family(font: str) -> str:
    """Font Name → Gene family：Remove the prefix "子集"-Bold"These include the style suffix and the font size number.""""
    name = _SUBSET_PREFIX.sub("", str(font or "")).strip().lower()
    name = re.split(r"[-,+_ ]", name, maxsplit=1)[0]
    previous = None
    while previous != name:
        previous = name
        name = _STYLE_WORDS.sub("", name.rstrip("0123456789")).rstrip("0123456789")
    return name or previous or ""


def _title_lines(draft: PageDraft):
    """Each title should be divided into lines：{Item number: {Line number: [Excerpt]}}."""
    by_id = draft.by_id()
    found: dict[str, dict[int, list]] = {}
    for entry in draft.entries:
        for fragment_id in entry.fragments:
            fragment = by_id.get(fragment_id)
            if fragment is not None and fragment.role == "title":
                found.setdefault(entry.id, {}).setdefault(fragment.line, []).append(fragment)
    return found


def _two_columns(draft: PageDraft) -> bool:
    x0, _y0, x1, _y1 = draft.region
    width = x1 - x0
    if width <= 0:
        return False
    split = x0 + width * TWO_COLUMN_SPLIT
    lines: dict[int, list] = {}
    for fragment in draft.fragments:
        lines.setdefault(fragment.line, []).append(fragment)
    hits = 0
    for fragments in lines.values():
        fragments.sort(key=lambda item: item.bbox[0])
        for index, fragment in enumerate(fragments[:-1]):
            if fragment.bbox[2] <= split and PAGE_RE.match(fragment.text.strip()) and any(
                    other.bbox[0] >= x0 + width * 0.45 and not PAGE_RE.match(other.text.strip())
                    and other.role in ("title", "number", "label", "other") for other in fragments[index + 1:]):
                hits += 1
                break
    return hits >= TWO_COLUMN_LINES


def _page_left(draft: PageDraft) -> bool:
    lines: dict[int, list] = {}
    for fragment in draft.fragments:
        lines.setdefault(fragment.line, []).append(fragment)
    hits = 0
    for fragments in lines.values():
        fragments.sort(key=lambda item: item.bbox[0])
        if len(fragments) >= 2 and _PLAIN_NUMBER.match(fragments[0].text.strip()) and not any(
                fragment.role == "page" for fragment in fragments):
            hits += 1
    labeled = sum(1 for entry in draft.entries if draft.role_text(entry, "page"))
    return hits >= PAGE_LEFT_LINES and labeled * 2 < max(1, len(draft.entries))


def _many_fonts(draft: PageDraft) -> bool:
    counts: dict[str, int] = {}
    for fragment in draft.fragments:
        if fragment.role in ("title", "label", "author") and fragment.font:
            family = _font_family(fragment.font)
            counts[family] = counts.get(family, 0) + 1
    return sum(1 for count in counts.values() if count >= MANY_FONTS_MIN_FRAGMENTS) >= MANY_FONTS


def _author_line(draft: PageDraft) -> bool:
    if any(fragment.role == "author" for fragment in draft.fragments):
        return False
    titles = [fragment for fragment in draft.fragments if fragment.role == "title"]
    if not titles:
        return False
    italic_share = sum(1 for fragment in titles if fragment.italic) / len(titles)
    if italic_share < 0.5:
        # Most of them are not in italics：The entire line of slanted titles is like the author's line
        for lines in _title_lines(draft).values():
            for fragments in lines.values():
                if all(fragment.italic for fragment in fragments):
                    return True
    for lines in _title_lines(draft).values():
        if len(lines) < 2:
            continue
        sizes = {line: statistics.median(f.size for f in fragments) for line, fragments in lines.items()}
        if max(sizes.values()) - min(sizes.values()) >= AUTHOR_SIZE_DROP:
            return True
    return False


def _multiline_without_page(draft: PageDraft) -> bool:
    lines = _title_lines(draft)
    return any(len(lines.get(entry.id, {})) >= 2 and not draft.role_text(entry, "page") for entry in draft.entries)


def _headings_unmatched(draft: PageDraft, heading_keys: set[str] | frozenset[str]) -> bool:
    eligible = matched = 0
    for entry in draft.entries:
        title = draft.role_text(entry, "title")
        if len(title.split()) < 2:
            continue
        eligible += 1
        if title_variants(title) & heading_keys:
            matched += 1
    return eligible >= HEADINGS_MIN_ENTRIES and matched < eligible * HEADINGS_MIN_SHARE


def heading_keys_of(texts) -> frozenset[str]:
    """Main Title → Comparison key（The entire sentence，Remove the chapter number, "Chapter 1:""Appendix A"All of the above" are included）. Article title is too short ``HEADINGS_MIN`` One
    （Only a few pages from the table of contents, excerpts from papers）Return to empty：There's no point in arguing，This signal is not active."""
    texts = [text for text in texts or [] if str(text or "").strip()]
    if len(texts) < HEADINGS_MIN:
        return frozenset()
    keys: set[str] = set()
    for text in texts:
        keys |= title_variants(text)
    return frozenset(keys)


def page_signals(
    draft: PageDraft,
    *,
    heading_keys: set[str] | frozenset[str] = frozenset(),
    rejected_title_keys: set[str] | frozenset[str] = frozenset(),
) -> list[str]:
    """The signal on this page（``SIGNALS`` Short codes within，In a fixed order）. Empty list = The rules are clear，Irrespective of the model.

    ``heading_keys``：Comparison key for the main title（``heading_keys_of``，Titles outside the table of contents）；``rejected_title_keys``：Previous directory translation
    Check return（The numbers don't match）The key for comparing titles."""
    found = set()
    if not draft.accepted:
        found.add(SIGNAL_RULES_REJECTED)
    entries = draft.entries
    if len(entries) < MIN_ENTRIES:
        found.add(SIGNAL_FEW_ENTRIES)
    labeled = sum(1 for entry in entries if draft.role_text(entry, "page"))
    if entries and labeled * 2 < len(entries):
        found.add(SIGNAL_FEW_PAGE_LABELS)
    if page_descents(draft):
        found.add(SIGNAL_PAGES_NOT_MONOTONIC)
    if draft.column_cut is not None or _two_columns(draft):
        found.add(SIGNAL_TWO_COLUMNS)
    if _page_left(draft):
        found.add(SIGNAL_PAGE_LEFT)
    if _many_fonts(draft):
        found.add(SIGNAL_MANY_FONTS)
    if _author_line(draft):
        found.add(SIGNAL_AUTHOR_LINE)
    if _multiline_without_page(draft):
        found.add(SIGNAL_MULTILINE_WITHOUT_PAGE)
    if draft.text_layer != TEXT_LAYER_VISIBLE:
        found.add(SIGNAL_INVISIBLE_TEXT)
    if heading_keys and _headings_unmatched(draft, heading_keys):
        found.add(SIGNAL_HEADINGS_UNMATCHED)
    if rejected_title_keys and any(title_key(draft.role_text(entry, "title")) in rejected_title_keys for entry in entries):
        found.add(SIGNAL_TRANSLATION_REJECTED)
    return [signal for signal in SIGNALS if signal in found]


__all__ = [
    "SIGNAL_HINTS",
    "SIGNALS",
    "TRANSLATION_REJECT_REASONS",
    "heading_keys_of",
    "page_signals",
]
