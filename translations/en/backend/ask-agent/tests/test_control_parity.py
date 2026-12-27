"""With the backend AI Control the tree, exactly as it is（2026-11-29）：`backend/packages/retainpdf-library/tests/fixtures/ai_control/book_cases.json` This is the output of the tool，
Rust of `retainpdf-library` `ai_control` Read the same document. I have made changes to the text for the model（Read page, find words, table of contents, tool instructions），Both sides need to revise and re-record this use case together.
Phase 2, Three Categories agent After switching to the forwarding control tree，Delete this tool and this test together."""
from __future__ import annotations

import json
from pathlib import Path

from retainpdf_ask_agent import memory
from retainpdf_ask_agent import tools

FIXTURE = Path(__file__).resolve().parents[2] / "packages/retainpdf-library/tests/fixtures/ai_control/book_cases.json"


def _book(regions):
    payload = json.dumps({"data": regions}).encode()
    return tools.BookTools(job_id="job-1", document_id="doc-1", http_get=lambda path, timeout: (200, "application/json", payload))


def test_book_tools_match_the_control_tree_fixture():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    book = _book(data["regions"])
    assert book.overview() == data["overview"]
    assert len(data["cases"]) >= 30
    for case in data["cases"]:
        args = case["args"]
        try:
            if case["op"] == "read_pages":
                result = book.read_pages(tools._pages(args), str(args.get("side") or "both"))
            else:
                result = book.search_book(str(args.get("query") or ""), args.get("limit"))
        except tools.ToolInputError as error:
            result = tools.tool_error(str(error))
        assert (result.text, result.is_error) == (case["text"], case["is_error"]), (case["op"], args)
        if not result.is_error:
            assert result.summary == case["summary"], (case["op"], args)


def test_tool_specs_match_the_control_tree_shortcuts():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    specs = [{"name": spec["name"], "description": spec["description"], "parameters": spec["parameters"]}
             for spec in tools.TOOL_SPECS + memory.TOOL_SPECS]
    assert specs == data["shortcuts"]
