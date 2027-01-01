"""Model tools：Only modify the roles and items in the selected section，Cannot be edited, cannot be moved.

One complete cycle of the model ``{"actions": [{"tool": …, …}, …]}``，Reorder the draft in the correct order；If you don't recognize it or the parameters are incorrect, skip that step，Write down the reason and return it to the model.

| Tools | Parameters | What to do |
|---|---|---|
| ``set_role`` | ``fragments``（Or ``fragment``）,``role`` | Characters in the revised segment；Change to header / other While removing the item |
| ``merge`` | ``entries``（Two or more） | Follow the first item and then the subsequent items |
| ``split`` | ``entry``，``at``（Excerpt）Or ``line``（Line number） | From this excerpt / This line should be split into a new line |
| ``attach`` | ``fragments`` Or ``line``，``entry``（``"new"`` Start a new one） | Hang these words on a string（Remove from the original list） |
| ``keep`` | ``entry``,``reason`` | This cannot be translated（Code name, name, author……），Original text unchanged |
| ``set_level`` | ``entry``,``level``（1–6） | Reclass |
| ``continue_from_prev_page`` | ``entry`` | This is the continuation of the last, unfinished title from the previous page |
| ``move`` | ``entry``,``after``（Item，Or ``"start"``） | Move this to the end of the sentence（Return to normal two-column page layout for reading：First, the left sidebar, then the right sidebar） |
| ``move`` | ``entry``,``after``（Item，Or ``"start"``） | Move this to the end of the sentence（Return to normal two-column page layout for reading：First, the left sidebar, then the right sidebar） |
| ``not_toc`` | — | This page is not a table of contents |
| ``done`` / ``give_up`` | ``reason``（give_up） | End |
"""
from __future__ import annotations

from dataclasses import dataclass
from dataclasses import field
from typing import Any

from retainpdf_toc_agent.context.draft import FREE_ROLES
from retainpdf_toc_agent.context.draft import ROLES
from retainpdf_toc_agent.context.draft import DraftEntry
from retainpdf_toc_agent.context.draft import PageDraft

TOOLS = ("set_role", "merge", "split", "attach", "keep", "set_level", "continue_from_prev_page", "move", "not_toc", "done",
         "give_up")
MAX_LEVEL = 6
MAX_ACTIONS_PER_ROUND = 200


@dataclass
class Applied:
    errors: list[str] = field(default_factory=list)  # The few steps that were not taken："Number 1" n Step tool："Reasons"
    applied: int = 0
    done: bool = False
    give_up: str = ""
    not_toc: bool = False


def _ids(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [str(item) for item in value if isinstance(item, (str, int))]
    return []


def _fragments_of(draft: PageDraft, action: dict) -> list[str]:
    ids = _ids(action.get("fragments")) + _ids(action.get("fragment"))
    if "line" in action:
        try:
            line = int(action["line"])
        except (TypeError, ValueError):
            line = -1
        ids += [fragment.id for fragment in draft.fragments if fragment.line == line]
    return list(dict.fromkeys(ids))


def _detach(draft: PageDraft, fragment_ids: set[str]) -> None:
    for entry in draft.entries:
        entry.fragments = [f for f in entry.fragments if f not in fragment_ids]


def _apply_one(draft: PageDraft, action: dict, result: Applied) -> str:
    """Take one step；Unable to determine the reason for the failure."""
    tool = str(action.get("tool") or "")
    by_id = draft.by_id()
    if tool == "set_role":
        role = str(action.get("role") or "")
        ids = _fragments_of(draft, action)
        if role not in ROLES:
            return f"None {role!r} This character（Only {', '.join(ROLES)}）"
        missing = [f for f in ids if f not in by_id]
        if not ids or missing:
            return f"The fragment does not exist：{', '.join(missing) or '（Not given）'}"
        for fragment_id in ids:
            by_id[fragment_id].role = role
        if role in FREE_ROLES:
            _detach(draft, set(ids))
        return ""
    if tool == "merge":
        ids = list(dict.fromkeys(_ids(action.get("entries"))))
        entries = [draft.entry(entry_id) for entry_id in ids]
        if len(ids) < 2 or any(entry is None for entry in entries):
            return f"Items that exist in two or more instances：{ids}"
        first = entries[0]
        for other in entries[1:]:
            first.fragments += other.fragments
            other.fragments = []
        draft.tidy()
        return ""
    if tool == "split":
        entry = draft.entry(str(action.get("entry") or ""))
        if entry is None:
            return "The item does not exist"
        at = str(action.get("at") or "")
        if at:
            if at not in entry.fragments:
                return f"{at} Not applicable {entry.id} Inside"
            cut = entry.fragments.index(at)
        else:
            try:
                line = int(action.get("line"))
            except (TypeError, ValueError):
                return "To give at（Excerpt）Or line（Line number）"
            cut = next((index for index, f in enumerate(entry.fragments) if by_id[f].line >= line), len(entry.fragments))
        if cut <= 0 or cut >= len(entry.fragments):
            return "The places to open should be on this middle section"
        new = DraftEntry(id=draft.next_entry_id(), fragments=entry.fragments[cut:], level=entry.level)
        entry.fragments = entry.fragments[:cut]
        draft.entries.insert(draft.entries.index(entry) + 1, new)
        draft.tidy()
        return ""
    if tool == "attach":
        ids = _fragments_of(draft, action)
        missing = [f for f in ids if f not in by_id]
        if not ids or missing:
            return f"The fragment does not exist：{', '.join(missing) or '（Not given）'}"
        target_id = str(action.get("entry") or "")
        _detach(draft, set(ids))
        if target_id == "new":
            draft.tidy()
            draft.insert_by_position(DraftEntry(id=draft.next_entry_id(), fragments=list(ids), level=int(action.get("level") or 1)))
        else:
            target = draft.entry(target_id)
            if target is None:
                return f"The item does not exist：{target_id!r}"
            target.fragments += ids
        for fragment_id in ids:
            if by_id[fragment_id].role in FREE_ROLES:
                by_id[fragment_id].role = "title"  # The default title for a dropped item is the text written in the "drop" field；Incorrect again set_role
        draft.tidy()
        return ""
    if tool == "keep":
        entry = draft.entry(str(action.get("entry") or ""))
        if entry is None:
            return "The item does not exist"
        entry.keep = str(action.get("reason") or "keep")[:40]
        return ""
    if tool == "set_level":
        entry = draft.entry(str(action.get("entry") or ""))
        try:
            level = int(action.get("level"))
        except (TypeError, ValueError):
            level = 0
        if entry is None or not 1 <= level <= MAX_LEVEL:
            return f"The items that must be present: and 1–{MAX_LEVEL} The level"
        entry.level = level
        return ""
    if tool == "continue_from_prev_page":
        entry = draft.entry(str(action.get("entry") or ""))
        if entry is None:
            return "The item does not exist"
        entry.continues_prev_page = True
        return ""
    if tool == "move":
        entry = draft.entry(str(action.get("entry") or ""))
        after = str(action.get("after") or "")
        anchor = None if after == "start" else draft.entry(after)
        if entry is None or (anchor is None and after != "start") or anchor is entry:
            return "The items that must be present: and after（Another，Or \"start\"）"
        draft.entries.remove(entry)
        draft.entries.insert(0 if anchor is None else draft.entries.index(anchor) + 1, entry)
        return ""
    if tool == "move":
        entry = draft.entry(str(action.get("entry") or ""))
        after = str(action.get("after") or "")
        anchor = None if after == "start" else draft.entry(after)
        if entry is None or (anchor is None and after != "start") or anchor is entry:
            return "The items that must be present: and after（Another，Or \"start\"）"
        draft.entries.remove(entry)
        draft.entries.insert(0 if anchor is None else draft.entries.index(anchor) + 1, entry)
        return ""
    if tool == "not_toc":
        result.not_toc = True
        return ""
    if tool == "done":
        result.done = True
        return ""
    if tool == "give_up":
        result.give_up = str(action.get("reason") or "give_up")[:200]
        return ""
    return f"This tool is not available（Only {', '.join(TOOLS)}）"


def apply_actions(draft: PageDraft, actions: Any) -> Applied:
    """Modify in order ``draft``（Rebuild on site），Go back and identify which steps were completed, and which were not."""
    result = Applied()
    if not isinstance(actions, list):
        result.errors.append("actions If the list")
        return result
    for index, action in enumerate(actions[:MAX_ACTIONS_PER_ROUND], start=1):
        if not isinstance(action, dict):
            result.errors.append(f"No. 1 {index} Step：If the object")
            continue
        error = _apply_one(draft, action, result)
        if error:
            result.errors.append(f"No. 1 {index} Step {action.get('tool')}：{error}")
        else:
            result.applied += 1
        if result.not_toc or result.give_up:
            break
    draft.tidy()
    return result


__all__ = ["MAX_LEVEL", "TOOLS", "Applied", "apply_actions"]
