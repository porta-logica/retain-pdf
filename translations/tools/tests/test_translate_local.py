"""translations/tools/translate_local.py with a stand-in for `tl` (no model needed)."""

from __future__ import annotations

import importlib.util
import re
import os
import stat
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "translate_local.py"

FAKE_TL = r'''#!/usr/bin/env python3
import re, sys, os
text = sys.stdin.read()
if os.environ.get("FAKE_TL_DROP"):           # simulate a model that loses a link
    text = re.sub(r"⟦L\d+⟧", "", text, count=1)
if os.environ.get("FAKE_TL_DROP_LONG") and len(text) > 40:   # loses a link only in long inputs
    text = re.sub(r"⟦L\d+⟧", "", text, count=1)
if os.environ.get("FAKE_TL_FAIL_LONG") and len(text) > 40:   # model error on long inputs (repeat limit)
    sys.stderr.write("prediction aborted, token repeat limit reached"); sys.exit(1)
sys.stdout.write(re.sub("[一-鿿]", "Z", text))
'''


@pytest.fixture()
def tl(tmp_path, monkeypatch):
    fake = tmp_path / "tl"
    fake.write_text(FAKE_TL, encoding="utf-8")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("RETAIN_TL", str(fake))
    spec = importlib.util.spec_from_file_location("translate_local_under_test", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_links_and_urls_are_protected(tl):
    text = "详见 [登录](00-接口目录/01-登录.md) 和 https://example.com/文档。\n"
    out = tl.translate_document(text)
    assert "(00-接口目录/01-登录.md)" in out and "https://example.com/文档" in out
    assert "详见" not in out


def test_code_blocks_stay_whole_and_text_without_chinese_is_copied(tl):
    text = "# 标题\n\nplain English\n\n```bash\n# 启动\nrun --x\n```\n"
    blocks = tl.blocks(text)
    assert "```bash\n# 启动\nrun --x\n```" in blocks
    out = tl.translate_document(text)
    assert "plain English" in out and "run --x" in out and "启动" not in out


def test_long_documents_are_split_into_chunks(tl):
    text = "\n\n".join(f"第{i}段。" + "内容" * 100 for i in range(30))
    assert len(tl.chunks(text, limit=1500)) > 1
    assert tl.translate_document(text).count("\n\n") == text.count("\n\n")


def test_a_line_that_keeps_losing_its_link_is_rescued_but_a_lost_url_fails(tl, monkeypatch):
    monkeypatch.setenv("FAKE_TL_DROP", "1")
    assert "[ZZ](a.md)" in tl.translate_document("见 [登录](a.md)。\n")
    monkeypatch.setattr(tl, "tl_translate", lambda text: re.sub("⟦U\\d+⟧", "", text))
    with pytest.raises(tl.TranslationError):
        tl.translate_document("见 [登录](a.md) https://example.com/x 说明\n")


def test_failed_chunks_are_retried_in_smaller_pieces(tl, monkeypatch):
    text = "| 码 | 说明 |\n|---|---|\n| A | 见 [文档](a.md) |\n| B | 见 [文档](b.md) |\n"
    monkeypatch.setenv("FAKE_TL_DROP_LONG", "1")
    out = tl.translate_document(text)
    assert "(a.md)" in out and "(b.md)" in out and "码" not in out
    monkeypatch.delenv("FAKE_TL_DROP_LONG")
    monkeypatch.setenv("FAKE_TL_FAIL_LONG", "1")
    assert "(b.md)" in tl.translate_document(text)


def test_table_rows_must_keep_their_columns(tl):
    assert not tl.acceptable("| 码 | 说明 |", "| Code Description |")
    assert tl.acceptable("| 码 | 说明 |", "| Code | Description |")


def test_names_keep_prefix_and_extension_and_drop_bad_characters(tl):
    assert tl.clean_name("Main dialogue: memory", "20261126-主对话：记忆.md") == "20261126-Main dialogue - memory.md"
    assert tl.clean_name("01-Login.md", "01-登录.md") == "01-Login.md"
    assert tl.clean_name('Improvements to the "Question Window"', "20261127-提问窗七处改进.md") == "20261127-Improvements to the Question Window.md"
    with pytest.raises(tl.TranslationError):
        tl.clean_name("登录", "01-登录.md")


def test_name_translation_asks_for_a_title_and_strips_the_label(tl, monkeypatch):
    monkeypatch.setattr(tl, "tl_translate", lambda text: "Title: AI Control Tree" if text == "标题：AI控制树" else text)
    assert tl.translate_name("03-AI控制树.md") == "03-AI Control Tree.md"


def test_a_table_row_that_keeps_failing_is_translated_cell_by_cell(tl, monkeypatch):
    calls = []

    def fake(text):
        calls.append(text)
        return text.replace("|", "") if text.count("|") > 1 else text.replace("说明", "Notes")  # merges cells
    monkeypatch.setattr(tl, "tl_translate", fake)
    assert tl.translate_chunk("| 2026-10-15 | [说明](⟦L1⟧) | 说明 |") == "| 2026-10-15 | [Notes](⟦L1⟧) | Notes |"


def test_link_syntax_is_repaired_or_rejected(tl):
    assert tl.repair("[Docs] (⟦L1⟧)") == "[Docs](⟦L1⟧)"
    assert not tl.acceptable("[说明](⟦L1⟧)", "Docs ⟦L1⟧")
    assert tl.acceptable("[说明](⟦L1⟧)", "[Docs](⟦L1⟧)")


def test_a_link_that_keeps_breaking_is_translated_around_its_syntax(tl, monkeypatch):
    monkeypatch.setattr(tl, "tl_translate", lambda text: re.sub("[\u4e00-\u9fff]+", "Plan", text).replace("[", "").replace("](", " ("))
    assert tl.translate_chunk("[模块化单体拆包规划](⟦L2⟧)") == "[Plan](⟦L2⟧)"
    assert tl.translate_chunk("见 [规划](⟦L1⟧) 和说明") == "Plan [Plan](⟦L1⟧) Plan"


def test_a_chat_reply_instead_of_a_translation_is_rejected(tl):
    assert not tl.acceptable("| 2026 | 模块化单体拆包规划 |", "| 2026 | Here are some questions regarding microservices: |")
    assert not tl.acceptable("规划", "Sure, here is the translation: Plan")
    assert tl.acceptable("规划", "Plan")
