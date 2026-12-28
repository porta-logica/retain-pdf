"""Table agent The handover format between the caller and the callee（Add only, do not modify）.

``chat_fn(messages, *, purpose, response_format)`` Provided by the caller：Actual use in cable bundles
``retainpdf_table_agent_engine.llm.table_chat_fn``，In the test, I inject a fake one. It returns ``ChatResult``（Or, return the string directly）.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True)
class ChatResult:
    """One model response：The main content and the amount used this time（If I can't get it, then None）."""

    content: str
    usage: dict[str, Any] | None = None


@dataclass(frozen=True)
class StructureSource:
    """Define structure（G4）Provided by the calling function：Text layers within the table frame, initial table structure draft, reconstructing the table based on the structure, screenshot of the original table.

    - ``lines``：Each line of text, from top to bottom（Subscript means: L Number）；
    - ``draft``：Draft Structure（Please refer to the format guidelines in the workflow ``ocr/tables/structure.py``：The starting row and column span for each cell, and the number of rows each table occupies……）；
    - ``rebuild(draft) -> table.v1``：Retrieve the original grid data again, recalculate based on the modified structure issues（Bring a lot ``suspect_rows``）；
    - ``screenshot() -> Fragment of information``：Screenshot of the original table，Focus on the core elements, not the content itself，Place the original model exactly as it is user News（Standard implementation for the caller，
      For example OpenAI Chat of ``image_url`` Excerpt）；Unable to return None. Adjust only when necessary.
    """

    lines: list[str]
    draft: dict[str, Any]
    rebuild: Callable[[dict[str, Any]], dict[str, Any]]
    screenshot: Callable[[], Any]


__all__ = ["ChatResult", "StructureSource"]
