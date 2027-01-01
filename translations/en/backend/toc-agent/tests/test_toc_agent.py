"""Table of Contents agent Core：Once finished, same text, same translation, check each item individually, verify the main text title, and if there's a failure, return to the standard translation."""
from __future__ import annotations

import json

from retainpdf_toc_agent import ChatResult
from retainpdf_toc_agent import GlossaryTerm
from retainpdf_toc_agent import Heading
from retainpdf_toc_agent import TocEntry
from retainpdf_toc_agent import translate_toc
from retainpdf_toc_agent.match import heading_translation
from retainpdf_toc_agent.match import title_key
from retainpdf_toc_agent.validate import check_title
from retainpdf_toc_agent.validate import tidy

ENTRIES = [
    TocEntry("p001-b0001", "Analyzing the Audience", "1", 1),
    TocEntry("p001-b0002", "Analyze who your audience is", "", 2),
    TocEntry("p001-b0003", "References", "", 2),
    TocEntry("p001-b0004", "Balancing Precision and Clarity", "2", 1),
    TocEntry("p001-b0005", "References", "", 2),
]
ZH = {
    "Analyzing the Audience": "Analyze the target audience",
    "Analyze who your audience is": "Analyze your target audience",
    "References": "References",
    "Balancing Precision and Clarity": "Achieving a balance between precision and clarity",
}


class FakeModel:
    def __init__(self, answers):
        self.answers = list(answers)
        self.calls = []

    def __call__(self, messages, *, purpose, response_format=None):
        self.calls.append(messages)
        answer = self.answers.pop(0)
        if callable(answer):
            answer = answer(messages)
        return ChatResult(content=json.dumps(answer, ensure_ascii=False), usage={"total_tokens": 10})


def _sent_titles(messages):
    payload = json.loads(messages[1]["content"])
    return [row["title"] for row in payload["entries"]]


def _all_right(messages):
    return {"translations": [{"k": i, "zh": ZH[t]} for i, t in enumerate(_sent_titles(messages))]}


def test_translates_each_title_once_and_composes_numbers():
    model = FakeModel([_all_right])
    result = translate_toc(ENTRIES, chat_fn=model)
    assert result.status == "translated" and result.requests == 1
    # The original text asks only once
    assert _sent_titles(model.calls[0]).count("References") == 1
    assert result.fixed_translations == {
        "p001-b0001": "1 Analyze the target audience",
        "p001-b0002": "Analyze your target audience",
        "p001-b0003": "References",
        "p001-b0004": "2 Achieving a balance between precision and clarity",
        "p001-b0005": "References",
    }
    assert result.usage == {"total_tokens": 10}


def test_rejected_titles_are_sent_back_with_the_reason():
    def first(messages):
        rows = _all_right(messages)["translations"]
        rows[0]["zh"] = "Analyzing the Audience"  # Not translated
        rows[1]["zh"] = "Analyze your target audience 3"  # Insert page numbers
        return {"translations": rows}

    def second(messages):
        retry = json.loads(messages[-1]["content"].split("\n", 1)[1])
        assert [row["k"] for row in retry] == [0, 1]
        assert "Not translated into Chinese" in retry[0]["problem"] and "Number" in retry[1]["problem"]
        return {"translations": [{"k": 0, "zh": "Analyze the target audience"}, {"k": 1, "zh": "Analyze your target audience"}]}

    model = FakeModel([first, second])
    result = translate_toc(ENTRIES, chat_fn=model)
    assert result.status == "translated" and result.requests == 2
    assert result.fixed_translations["p001-b0001"] == "1 Analyze the target audience"


def test_titles_still_wrong_after_the_last_round_are_left_to_normal_translation():
    def stubborn(messages):
        rows = _all_right(messages)["translations"] if len(messages) == 2 else []
        for row in rows:
            if row["k"] == 0:
                row["zh"] = ""
        return {"translations": rows or [{"k": 0, "zh": ""}]}

    result = translate_toc(ENTRIES, chat_fn=FakeModel([stubborn] * 3))
    assert result.status == "partial" and result.requests == 3
    assert "p001-b0001" not in result.fixed_translations
    assert result.rejected == {"Analyzing the Audience": "empty"}


def test_body_headings_get_the_same_wording():
    headings = [
        Heading("p010-b0000", "1 Analyzing the Audience"),
        Heading("p011-b0004", "ANALYZE WHO YOUR AUDIENCE IS"),
        Heading("p013-b0002", "References"),
        Heading("p014-b0001", "Chapter 1"),
        Heading("p001-b0001", "Analyzing the Audience"),  # The item itself is not a title
    ]
    result = translate_toc(ENTRIES, headings, chat_fn=FakeModel([_all_right]))
    assert result.fixed_translations["p010-b0000"] == "1 Analyze the target audience"
    assert result.fixed_translations["p011-b0004"] == "Analyze your target audience"
    assert result.fixed_translations["p013-b0002"] == "References"
    assert "p014-b0001" not in result.fixed_translations
    assert result.fixed_translations["p001-b0001"] == "1 Analyze the target audience"
    assert result.matched_headings == 3


def test_request_failure_keeps_what_was_settled():
    def broken(messages, **kwargs):
        raise RuntimeError("upstream 500")

    result = translate_toc(ENTRIES, chat_fn=broken)
    assert result.status == "request_failed" and result.fixed_translations == {}
    assert "upstream 500" in result.error


def test_no_entries_sends_nothing():
    result = translate_toc([], chat_fn=lambda *a, **k: (_ for _ in ()).throw(AssertionError("no call")))
    assert result.status == "no_entries"


def test_long_contents_are_split_into_requests(monkeypatch):
    import retainpdf_toc_agent.agent as agent

    monkeypatch.setattr(agent, "MAX_TITLES_PER_REQUEST", 2)
    model = FakeModel([_all_right, _all_right])
    result = translate_toc(ENTRIES, chat_fn=model)
    assert [len(_sent_titles(call)) for call in model.calls] == [2, 2]
    assert len(result.fixed_translations) == 5


def test_glossary_terms_are_sent_and_enforced():
    entries = [TocEntry("p1", "Choose the Right Word", "", 1)]
    glossary = [GlossaryTerm("word", "Wording"), GlossaryTerm("unrelated", "Irrelevant")]

    def first(messages):
        payload = json.loads(messages[1]["content"])
        assert payload["glossary"] == [{"source": "word", "target": "Wording"}]
        return {"translations": [{"k": 0, "zh": "Choose the correct word"}]}

    model = FakeModel([first, {"translations": [{"k": 0, "zh": "Choose the appropriate wording"}]}])
    result = translate_toc(entries, chat_fn=model, glossary=glossary)
    assert result.fixed_translations == {"p1": "Choose the appropriate wording"} and result.requests == 2


def test_checks_and_tidying():
    assert tidy(""1 Analyze the target audience.", number="1") == "Analyze the target audience"
    assert tidy("No. 11Chapter Analyze the target audience", number="1") == "Analyze the target audience"
    assert tidy("2 Analyze the target audience", number="1") == "2 Analyze the target audience"
    assert tidy("4-2 Analyze the target audience", number="4-2") == "Analyze the target audience"
    assert check_title("Top 10 Mistakes", "Top 10 Mistakes") == "number_missing"
    assert check_title("Top 10 Mistakes", "10 Major mistake") == ""
    assert check_title("Using Python", "Using Python") == "not_translated"
    assert check_title("Python", "Python") == ""
    assert check_title("API", "API") == ""
    assert check_title("Index", "Index" * 20) == "too_long"
    assert check_title("Index", "索\nIntroduction") == "multiline"


def test_heading_keys_ignore_case_spacing_and_edge_punctuation():
    assert title_key("  Analyzing   the Audience: ") == title_key("analyzing the audience")
    assert title_key("Writer’s Guide") == title_key("Writer's guide")
    by_key = {title_key("Choose the right word"): "Choose the right word"}
    assert heading_translation("2.3 Choose the right word", by_key) == "2.3 Choose the right word"
    assert heading_translation("2.3. Choose the right word", by_key) == "2.3 Choose the right word"
    # Book with a horizontal number（"4-2""4–2"）
    assert heading_translation("4-2 Choose the right word", by_key) == "4-2 Choose the right word"
    assert heading_translation("4–2 Choose the right word", by_key) == "4–2 Choose the right word"
    assert heading_translation("Choose words", by_key) is None
    # Chapter, Appendix Prefix；Emphasis highlighted in separate text layers
    by_key = {title_key("General Properties of the Schr ̈odinger Equation"): "General properties of the Schrödinger equation", title_key("Matlab Code"): "Matlab Code"}
    assert heading_translation("Chapter 1: General Properties of the Schrödinger Equation", by_key) == "No. 11Chapter General properties of the Schrödinger equation"
    assert heading_translation("CHAPTER 1 General Properties of the Schrodinger Equation", by_key) == "No. 11Chapter General properties of the Schrödinger equation"
    assert heading_translation("Appendix g: Matlab Code", by_key) == "AppendixG Matlab Code"
    assert heading_translation("Chapter 1", by_key) is None
    assert title_key("Continuity: What It Isn't") == title_key("Continuity: What It Isn’t")
