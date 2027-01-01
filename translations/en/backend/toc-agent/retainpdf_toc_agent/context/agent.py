"""Understand the context：Show the model screenshots of the table of contents page and the draft rules，Use tools to modify character and ownership in the model，After making the changes, check them，Maximum 3 Wheels.

2026-11-29 User specifies: "Make the model see the box on each page repeatedly."：``always_ask=True``（Jumper cable model File）I ask every page，The rules are encoded as signals and incorporated into the material；
``always_ask=False`` Shi Zhao 2026-11-28 Procedure，Only ask about pages with signal.

One page of results（``PageOutcome.status``）：

| Status | When? | Regarding the document（``effect``） |
|---|---|---|
| ``rules`` | No signal, and also didn't ask every page，I don't care about the model | Unmoved |
| ``not_asked`` | Signal detected，However, the "model" step was not enabled（R3 Default setting is turned off before testing） | Unmoved |
| ``model`` | The model has passed inspection after modifications | If you modify it, rebuild the entries for this page（``rebuild``）；If you encounter a block that doesn't follow the rules, simply separate it；The pages of the scanned document have also been reconstructed（Note: The text layer is not visible） |
| ``not_toc`` | The model says that this page is not a table of contents | Keep the entire page with the original text if the rules have been acknowledged（``keep_page``），Those who don't abide by the rules will face consequences |
| ``rules_fallback`` | 3 Wheel has not completed or model abandoned，The draft rules have passed the review | Unmoved（This is a draft of the rules） |
| ``keep_original`` | Same as above，The draft rules are also quite simple | Keep the entire page as is（``keep_page``） |
| ``unchanged`` | Same as above，The rules don't recognize this area anyway | Unmoved（As before, provide a complete translation of the entire text） |
| ``request_failed`` | Request failed（Network,Key……） | Unmoved；Do not cache，Try again next time |
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from dataclasses import field
from typing import Any, Callable

from retainpdf_toc_agent.context.checks import check_draft
from retainpdf_toc_agent.context.draft import TEXT_LAYER_VISIBLE
from retainpdf_toc_agent.context.draft import PageDraft
from retainpdf_toc_agent.context.signals import SIGNAL_HINTS
from retainpdf_toc_agent.context.tools import apply_actions
from retainpdf_toc_agent.contract import ChatResult
from retainpdf_toc_agent.prompts import load_prompt

CONTEXT_PROMPT = "toc_context_system.txt"
CONTEXT_PROMPT_VERSION = "toc_context.v3"
CONTEXT_PURPOSE = "toc_context"
CONTEXT_RESPONSE_FORMAT = {"type": "json_object"}
MAX_CONTEXT_ROUNDS = 3

STATUS_RULES = "rules"
STATUS_NOT_ASKED = "not_asked"
STATUS_MODEL = "model"
STATUS_NOT_TOC = "not_toc"
STATUS_RULES_FALLBACK = "rules_fallback"
STATUS_KEEP_ORIGINAL = "keep_original"
STATUS_UNCHANGED = "unchanged"
STATUS_REQUEST_FAILED = "request_failed"

EFFECT_NONE = "none"
EFFECT_REBUILD = "rebuild"
EFFECT_KEEP_PAGE = "keep_page"

ChatFn = Callable[..., Any]


@dataclass
class PageOutcome:
    page_index: int
    status: str
    signals: list[str]
    draft: PageDraft  # Final draft（Model modified，Or, a draft of the rules）
    effect: str = EFFECT_NONE
    rounds: int = 0
    requests: int = 0
    usage: dict[str, int] = field(default_factory=dict)
    problems: list[dict] = field(default_factory=list)  # The failed checks from the final round
    action_errors: list[str] = field(default_factory=list)
    give_up: str = ""
    error: str = ""

    def to_record(self) -> dict:
        return {
            "page_index": self.page_index,
            "status": self.status,
            "effect": self.effect,
            "signals": list(self.signals),
            "rounds": self.rounds,
            "requests": self.requests,
            "usage": dict(self.usage),
            **({"problems": self.problems} if self.problems else {}),
            **({"action_errors": self.action_errors[:20]} if self.action_errors else {}),
            **({"give_up": self.give_up} if self.give_up else {}),
            **({"error": self.error} if self.error else {}),
            "draft": self.draft.to_dict(),
        }

    @classmethod
    def from_record(cls, record: dict) -> "PageOutcome":
        return cls(page_index=int(record.get("page_index") or 0), status=str(record.get("status") or ""),
                   signals=list(record.get("signals") or []), draft=PageDraft.from_dict(record.get("draft") or {}),
                   effect=str(record.get("effect") or EFFECT_NONE), rounds=int(record.get("rounds") or 0),
                   requests=int(record.get("requests") or 0), usage=dict(record.get("usage") or {}),
                   problems=list(record.get("problems") or []), action_errors=list(record.get("action_errors") or []),
                   give_up=str(record.get("give_up") or ""), error=str(record.get("error") or ""))


def page_view(draft: PageDraft, signals: list[str]) -> dict:
    """Draft for the model：Each segment of a visual row（Characters,x、Font size, Bold, Italic, Character, Belong to which line）And the corresponding item."""
    entry_of = draft.entry_of()
    lines: dict[int, list[dict]] = {}
    for fragment in draft.fragments:
        row = {"id": fragment.id, "t": fragment.text, "x": round(fragment.bbox[0], 1), "s": round(fragment.size, 1),
               "role": fragment.role}
        if fragment.bold:
            row["b"] = 1
        if fragment.italic:
            row["i"] = 1
        if fragment.id in entry_of:
            row["e"] = entry_of[fragment.id]
        lines.setdefault(fragment.line, []).append(row)
    entries = []
    for entry in draft.entries:
        row = {"id": entry.id, "level": entry.level, "title": draft.role_text(entry, "title")}
        page = draft.role_text(entry, "page")
        if page:
            row["page"] = page
        if entry.keep:
            row["keep"] = entry.keep
        if entry.continues_prev_page:
            row["continues_prev_page"] = True
        entries.append(row)
    return {
        "page": draft.page_index + 1,
        "rules": "accepted" if draft.accepted else f"rejected: {draft.reason or 'unknown'}",
        "text_layer": draft.text_layer,
        "boxes": draft.box_source,
        "signals": list(signals),
        # 规则 believes there may be a problem here（2026-11-29 Use the signal only as a prompt）
        "hints": [SIGNAL_HINTS[signal] for signal in signals if signal in SIGNAL_HINTS],
        "lines": [{"line": line, "frags": rows} for line, rows in sorted(lines.items())],
        "entries": entries,
    }


def _parse_actions(content: str) -> list | None:
    text = str(content or "").strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        payload = json.loads(text[start : end + 1])
    except ValueError:
        return None
    actions = payload.get("actions") if isinstance(payload, dict) else None
    return actions if isinstance(actions, list) else None


def _add_usage(total: dict[str, int], usage: dict[str, Any] | None) -> None:
    for key, value in (usage or {}).items():
        if isinstance(value, int) and not isinstance(value, bool):
            total[key] = total.get(key, 0) + value


def _same_structure(a: PageDraft, b: PageDraft) -> bool:
    def shape(draft: PageDraft):
        return ([(f.id, f.role) for f in draft.fragments],
                [(tuple(e.fragments), e.level, e.keep, e.continues_prev_page) for e in draft.entries])

    return shape(a) == shape(b)


def _fallback(base: PageDraft, outcome: PageOutcome) -> PageOutcome:
    """The model has not been changed：Once the rules have been reviewed and the checks have been passed, follow the draft rules；The draft rules only require that the original text be preserved on an entire page；Rules that were previously not enforced should remain unchanged."""
    outcome.draft = base.copy()
    if not base.accepted:
        outcome.status, outcome.effect = STATUS_UNCHANGED, EFFECT_NONE
    elif not check_draft(base, base):
        outcome.status, outcome.effect = STATUS_RULES_FALLBACK, EFFECT_NONE
    else:
        outcome.status, outcome.effect = STATUS_KEEP_ORIGINAL, EFFECT_KEEP_PAGE
    return outcome


def resolve_page(
    draft: PageDraft,
    *,
    signals: list[str],
    chat_fn: ChatFn | None,
    image: dict | None = None,
    ask_model: bool = True,
    always_ask: bool = False,
) -> PageOutcome:
    """Identify one page. The "Model" step is not enabled（``ask_model=False``、None ``chat_fn``）Just follow the rules as outlined in the draft，No request sent；Opened at ``always_ask`` Ask a question on each page，
    Otherwise, just ask about pages with signal.

    ``image`` This is a snippet of a screenshot（OpenAI Chat Format ``{"type": "image_url", …}``，Cable ties, cut）；If there's no image, just send the text.
    If the request fails, do not throw an exception：The result is ``request_failed``，This page is a draft according to the rules."""
    base = draft.copy()
    outcome = PageOutcome(page_index=draft.page_index, status=STATUS_RULES, signals=list(signals), draft=base.copy())
    if not signals and not (always_ask and ask_model and chat_fn is not None):
        return outcome
    if not ask_model or chat_fn is None:
        outcome.status = STATUS_NOT_ASKED
        return outcome
    working = base.copy()
    view = json.dumps(page_view(working, signals), ensure_ascii=False)
    user: Any = [image, {"type": "text", "text": view}] if image else view
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": load_prompt(CONTEXT_PROMPT)},
        {"role": "user", "content": user},
    ]
    try:
        for round_index in range(1, MAX_CONTEXT_ROUNDS + 1):
            outcome.rounds += 1
            outcome.requests += 1
            reply = chat_fn(messages, purpose=CONTEXT_PURPOSE, response_format=CONTEXT_RESPONSE_FORMAT)
            content = reply.content if isinstance(reply, ChatResult) else str(reply or "")
            _add_usage(outcome.usage, reply.usage if isinstance(reply, ChatResult) else None)
            actions = _parse_actions(content)
            if actions is None:
                applied_errors = ["The return {\"actions\": [...]} Like this JSON"]
                problems: list[dict] = []
                applied = None
            else:
                applied = apply_actions(working, actions)
                applied_errors = applied.errors
                if applied.not_toc:
                    outcome.status = STATUS_NOT_TOC
                    outcome.effect = EFFECT_KEEP_PAGE if base.accepted else EFFECT_NONE
                    outcome.draft = base.copy()
                    outcome.draft.not_toc = True
                    return outcome
                if applied.give_up:
                    outcome.give_up = applied.give_up
                    return _fallback(base, outcome)
                problems = check_draft(working, base)
            outcome.problems, outcome.action_errors = problems, list(applied_errors)
            last_round = round_index == MAX_CONTEXT_ROUNDS
            if applied is not None and not problems and (not applied_errors or last_round):
                outcome.status = STATUS_MODEL
                outcome.draft = working
                changed = not _same_structure(working, base)
                # If a block violates the rules, it should be split according to the model；Pages of the scanned document（The segments are the boxes on the diagram）Rebuild it from scratch，Note the text layers on each item（The in-place replacement should cover the base color on the image）
                rebuild = changed or not base.accepted or base.text_layer != TEXT_LAYER_VISIBLE
                outcome.effect = EFFECT_REBUILD if rebuild else EFFECT_NONE
                return outcome
            if last_round:
                break
            retry = {
                "problems": [{"code": p["code"], "hint": p["hint"], "where": p["where"]} for p in problems],
                "action_errors": applied_errors,
                "now": page_view(working, signals),
            }
            messages = [
                *messages,
                {"role": "assistant", "content": content},
                {"role": "user", "content": "No pass，Then, modify it（Make changes to the current draft，Respond only actions）：\n" + json.dumps(retry, ensure_ascii=False)},
            ]
    except Exception as error:  # noqa: BLE001 - Failure to understand the context simply means following the rules，Do not translate
        outcome.status = STATUS_REQUEST_FAILED
        outcome.effect = EFFECT_NONE
        outcome.draft = base.copy()
        outcome.error = f"{type(error).__name__}: {error}"[:500]
        return outcome
    return _fallback(base, outcome)


__all__ = [
    "CONTEXT_PROMPT_VERSION",
    "CONTEXT_PURPOSE",
    "EFFECT_KEEP_PAGE",
    "EFFECT_NONE",
    "EFFECT_REBUILD",
    "MAX_CONTEXT_ROUNDS",
    "PageOutcome",
    "page_view",
    "resolve_page",
]
