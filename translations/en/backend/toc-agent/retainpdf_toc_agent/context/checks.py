"""Run a check after each modification：However, the reason was returned to the model. The draft of the rules also passed the same review（I should have taken it as a backup when the model wasn't changed，It simply retains the entire original page）.

1. Each word has a role（``ROLES`` One of），The number of characters and fragments is either one more or one less（Tools can't change the words，Let's double-check this again）；
2. Title, chapter number, tags, lines, page numbers, and the author's words should all be associated with a single entry，Moreover, it only belongs to one line；Header, and the rest don't belong to which line?；
3. Each entry has exactly one title（The words in the title are connected，There should not be a line separating the author's name from the text）；
4. Each page can have at most one page number；The words on the page are formatted like page numbers, and the words on the chapter headings are formatted like chapter numbers（Exactly as is，Instead of marking the words in the title with page numbers）；The page numbers are not fewer than those on a draft. Scanned documents（The text layer is not visible
   No text layer）The words on top are: OCR Recognized，Page numbers are often misread（"XVli""4]"）：In the page number column, the page number is represented by a short string, similar to a number，The principle applies to all chapters（2026-11-29 R3：
   I used to get stuck between "page numbers are less than drafts" and "page numbers are less than drafts"，The model can only give up）；
5. The page numbers are in the correct order, unlike the draft：In order（The model's final output is:，``move`` Can be adjusted）Turn back a few pages，Count each column separately（A draft is considered complete only when it includes page numbers for at least two pages）；
6. Level 1–6；"Previous Page" can only be the first item on this page.
"""
from __future__ import annotations

from retainpdf_toc_agent.context.draft import ENTRY_ROLES
from retainpdf_toc_agent.context.draft import FREE_ROLES
from retainpdf_toc_agent.context.draft import NUMBER_RE
from retainpdf_toc_agent.context.draft import PAGE_RE
from retainpdf_toc_agent.context.draft import ROLES
from retainpdf_toc_agent.context.draft import TEXT_LAYER_VISIBLE
from retainpdf_toc_agent.context.draft import PageDraft
from retainpdf_toc_agent.context.draft import page_descents
from retainpdf_toc_agent.context.tools import MAX_LEVEL

PROBLEM_ROLE = "role_missing"
PROBLEM_TEXT_CHANGED = "text_changed"
PROBLEM_OUTSIDE_ENTRY = "outside_entry"
PROBLEM_FREE_IN_ENTRY = "free_role_in_entry"
PROBLEM_TWO_ENTRIES = "in_two_entries"
PROBLEM_NO_TITLE = "no_title"
PROBLEM_TITLE_SPLIT = "title_split"
PROBLEM_TWO_PAGES = "two_pages"
PROBLEM_PAGE_FORMAT = "page_format"
PROBLEM_NUMBER_FORMAT = "number_format"
PROBLEM_PAGES_DROPPED = "pages_dropped"
PROBLEM_PAGES_DISORDERED = "pages_disordered"
PROBLEM_LEVEL = "level_range"
PROBLEM_CONTINUE = "continue_not_first"

# Scanned copy：OCR Identify incorrect page numbers and chapter numbers，Even a short string without any spaces can be considered "like a number"
SCAN_TOKEN_MAX = 6
SCAN_PAGE_COLUMN_FRACTION = 0.6
SCAN_PAGE_ALIGN = 6.0


def _looks_like_page(draft: PageDraft, fragment) -> bool:
    text = fragment.text.strip()
    if PAGE_RE.match(text):
        return True
    if draft.text_layer == TEXT_LAYER_VISIBLE or not text or len(text) > SCAN_TOKEN_MAX or any(c.isspace() for c in text):
        return False
    # In the page number column：Table of Contents（The column when it is in a two-column layout）The section on the right，Or align the page number on the right side with the recognized page number
    x0, _y0, x1, _y1 = draft.region
    if draft.column_cut is not None:
        x0, x1 = (x0, draft.column_cut) if fragment.bbox[0] < draft.column_cut else (draft.column_cut, x1)
    if fragment.bbox[0] >= x0 + (x1 - x0) * SCAN_PAGE_COLUMN_FRACTION:
        return True
    rights = [f.bbox[2] for f in draft.fragments if f.role == "page" and PAGE_RE.match(f.text.strip())]
    return any(abs(right - fragment.bbox[2]) <= SCAN_PAGE_ALIGN for right in rights)


def _looks_like_number(draft: PageDraft, fragment) -> bool:
    text = fragment.text.strip()
    if NUMBER_RE.match(text):
        return True
    return draft.text_layer != TEXT_LAYER_VISIBLE and 0 < len(text) <= SCAN_TOKEN_MAX and not any(c.isspace() for c in text)


PROBLEM_HINTS = {
    PROBLEM_ROLE: "These characters do not have a role or the role is incorrect",
    PROBLEM_TEXT_CHANGED: "The number of characters or segments in the fragment has changed（The only options are to change the character and its affiliation）",
    PROBLEM_OUTSIDE_ENTRY: "These characters should all be assigned to a single category（For any words that are not part of a list, please mark them header Or other）",
    PROBLEM_FREE_IN_ENTRY: "header / other The word "的" cannot appear in the item",
    PROBLEM_TWO_ENTRIES: "These words appear in both lines",
    PROBLEM_NO_TITLE: "This line of text, without a title",
    PROBLEM_TITLE_SPLIT: "The title of this line is "被别的字"（Author's signature）Divided into two sections：Split into two pieces，Or, you can change the role of the middle word",
    PROBLEM_TWO_PAGES: "This document has more than two pages：Most likely, it's two lines that have been combined into one",
    PROBLEM_PAGE_FORMAT: "The words marked with page numbers are not like page numbers",
    PROBLEM_NUMBER_FORMAT: "The characters corresponding to the standard chapter number are different from the chapter number itself",
    PROBLEM_PAGES_DROPPED: "The page numbers are fewer than the number recognized by the rules",
    PROBLEM_PAGES_DISORDERED: "In order（Count each column separately），The number of times the page number has been reversed is greater than the number in the draft document；If the order of the items is incorrect, you can use: move Arrange",
    PROBLEM_LEVEL: f"The level should be 1–{MAX_LEVEL}",
    PROBLEM_CONTINUE: ""Previous Page" can only be used on the first line of this page",
}


def check_draft(draft: PageDraft, baseline: PageDraft) -> list[dict]:
    """Return to the question list：``{"code", "hint", "where"}``；Empty = It's over.``baseline`` This is a draft of the rules."""
    problems: list[dict] = []

    def problem(code: str, where: list[str] | str) -> None:
        where = [where] if isinstance(where, str) else list(where)
        problems.append({"code": code, "hint": PROBLEM_HINTS[code], "where": where[:20]})

    base_text = {fragment.id: fragment.text for fragment in baseline.fragments}
    text = {fragment.id: fragment.text for fragment in draft.fragments}
    if text != base_text:
        problem(PROBLEM_TEXT_CHANGED, sorted(set(text) ^ set(base_text)) or [f for f in text if text[f] != base_text.get(f)])
    bad_roles = [fragment.id for fragment in draft.fragments if fragment.role not in ROLES]
    if bad_roles:
        problem(PROBLEM_ROLE, bad_roles)
    seen: dict[str, str] = {}
    twice: list[str] = []
    for entry in draft.entries:
        for fragment_id in entry.fragments:
            if fragment_id in seen:
                twice.append(fragment_id)
            seen[fragment_id] = entry.id
    if twice:
        problem(PROBLEM_TWO_ENTRIES, twice)
    outside = [f.id for f in draft.fragments if f.role in ENTRY_ROLES and f.id not in seen]
    if outside:
        problem(PROBLEM_OUTSIDE_ENTRY, outside)
    free = [f.id for f in draft.fragments if f.role in FREE_ROLES and f.id in seen]
    if free:
        problem(PROBLEM_FREE_IN_ENTRY, free)
    by_id = draft.by_id()
    no_title, split, two_pages = [], [], []
    for entry in draft.entries:
        roles = [by_id[f].role for f in entry.fragments if f in by_id]
        if "title" not in roles:
            no_title.append(entry.id)
        runs = [role for role in roles if role in ("title", "author")]
        if sum(1 for index, role in enumerate(runs) if role == "title" and (index == 0 or runs[index - 1] != "title")) > 1:
            split.append(entry.id)
        if roles.count("page") > 1:
            two_pages.append(entry.id)
        if not 1 <= entry.level <= MAX_LEVEL:
            problem(PROBLEM_LEVEL, entry.id)
    for code, where in ((PROBLEM_NO_TITLE, no_title), (PROBLEM_TITLE_SPLIT, split), (PROBLEM_TWO_PAGES, two_pages)):
        if where:
            problem(code, where)
    bad_pages = [f.id for f in draft.fragments if f.role == "page" and not _looks_like_page(draft, f)]
    if bad_pages:
        problem(PROBLEM_PAGE_FORMAT, bad_pages)
    bad_numbers = [f.id for f in draft.fragments if f.role == "number" and not _looks_like_number(draft, f)]
    if bad_numbers:
        problem(PROBLEM_NUMBER_FORMAT, bad_numbers)
    pages = sum(1 for f in draft.fragments if f.role == "page")
    base_pages = sum(1 for f in baseline.fragments if f.role == "page")
    if pages < base_pages:
        problem(PROBLEM_PAGES_DROPPED, f"{pages} < {base_pages}")
    # A draft rule requires at least two pages to be recognized（Page number on the left，I can't recognize any of the page numbers，Identify models that perform better than it）
    if base_pages >= 2 and page_descents(draft) > page_descents(baseline):
        problem(PROBLEM_PAGES_DISORDERED, f"{page_descents(draft)} > {page_descents(baseline)}")
    late = [entry.id for index, entry in enumerate(draft.entries) if entry.continues_prev_page and index > 0]
    if late:
        problem(PROBLEM_CONTINUE, late)
    return problems


__all__ = ["PROBLEM_HINTS", "check_draft"]
