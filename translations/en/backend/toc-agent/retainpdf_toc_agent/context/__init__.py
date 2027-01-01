"""Understand the context（R2，2026-11-28）：Index page with unclear rules，The model examines the screenshots and the draft of the rules，Only modify the roles and items to reflect their new ownership.

- ``draft``：Draft of the rules (one page)（Excerpt + Item），Assembly line ``toc_pages.page_draft`` To:；
- ``signals``：Signals that are unclear or ambiguous，Pages without signal are not relevant to the model；
- ``tools``：Model tools（Change role, merge, split, hang, don't flip, level, go to the previous page, not a table of contents）；
- ``checks``：Run inspection after each modification；
- ``agent``：Loop（Maximum 3 Wheel），Not using the standard template anymore，The draft rules also stipulate that the original text must be preserved on an entire page.

Use only standard libraries；Taking screenshots, extracting text layers, adjusting models, and reading/writing documents are all done within the cable bundle ``retainpdf_toc_agent_engine.context``.
"""
from retainpdf_toc_agent.context.agent import CONTEXT_PROMPT_VERSION
from retainpdf_toc_agent.context.agent import EFFECT_KEEP_PAGE
from retainpdf_toc_agent.context.agent import EFFECT_NONE
from retainpdf_toc_agent.context.agent import EFFECT_REBUILD
from retainpdf_toc_agent.context.agent import MAX_CONTEXT_ROUNDS
from retainpdf_toc_agent.context.agent import PageOutcome
from retainpdf_toc_agent.context.agent import page_view
from retainpdf_toc_agent.context.agent import resolve_page
from retainpdf_toc_agent.context.checks import check_draft
from retainpdf_toc_agent.context.draft import ROLES
from retainpdf_toc_agent.context.draft import TEXT_LAYER_INVISIBLE
from retainpdf_toc_agent.context.draft import TEXT_LAYER_VISIBLE
from retainpdf_toc_agent.context.draft import DraftEntry
from retainpdf_toc_agent.context.draft import Fragment
from retainpdf_toc_agent.context.draft import PageDraft
from retainpdf_toc_agent.context.signals import SIGNALS
from retainpdf_toc_agent.context.signals import heading_keys_of
from retainpdf_toc_agent.context.signals import page_signals
from retainpdf_toc_agent.context.tools import TOOLS
from retainpdf_toc_agent.context.tools import apply_actions

__all__ = [
    "CONTEXT_PROMPT_VERSION",
    "EFFECT_KEEP_PAGE",
    "EFFECT_NONE",
    "EFFECT_REBUILD",
    "MAX_CONTEXT_ROUNDS",
    "ROLES",
    "SIGNALS",
    "TEXT_LAYER_INVISIBLE",
    "TEXT_LAYER_VISIBLE",
    "TOOLS",
    "DraftEntry",
    "Fragment",
    "PageDraft",
    "PageOutcome",
    "apply_actions",
    "check_draft",
    "heading_keys_of",
    "page_signals",
    "page_view",
    "resolve_page",
]
