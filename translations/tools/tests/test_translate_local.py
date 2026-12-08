"""translations/tools/translate_local.py with a stand-in for `tl` (no model needed)."""

from __future__ import annotations

import importlib.util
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


def test_a_lost_link_fails_the_document(tl, monkeypatch):
    monkeypatch.setenv("FAKE_TL_DROP", "1")
    with pytest.raises(tl.TranslationError):
        tl.translate_document("见 [登录](a.md)。\n")


def test_names_keep_prefix_and_extension_and_drop_bad_characters(tl):
    assert tl.clean_name("Main dialogue: memory", "20261126-主对话：记忆.md") == "20261126-Main dialogue - memory.md"
    assert tl.clean_name("01-Login.md", "01-登录.md") == "01-Login.md"
    with pytest.raises(tl.TranslationError):
        tl.clean_name("登录", "01-登录.md")


def test_name_translation_asks_for_a_title_and_strips_the_label(tl, monkeypatch):
    monkeypatch.setattr(tl, "tl_translate", lambda text: "Title: AI Control Tree" if text == "标题：AI控制树" else text)
    assert tl.translate_name("03-AI控制树.md") == "03-AI Control Tree.md"
