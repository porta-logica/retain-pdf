"""translations/tools/translation_status.py: English paths, manifest migration, link retargeting, checks."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "translation_status.py"


@pytest.fixture()
def ts(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("translation_status_under_test", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    monkeypatch.setattr(mod, "REPO", tmp_path)
    monkeypatch.setattr(mod, "ROOT", tmp_path / "translations")
    monkeypatch.setattr(mod, "EN", tmp_path / "translations" / "en")
    monkeypatch.setattr(mod, "MANIFEST", tmp_path / "translations" / "manifest.json")
    return mod


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_proposal_uses_known_folder_names(ts):
    m = {"dirs": {"docs/api/00-接口目录": "docs/api/00-API Index"}, "files": {}}
    assert ts.en_path(m, "docs/api/00-接口目录/03-凭据.md") == "docs/api/00-API Index/03-凭据.md"
    assert ts.en_path(m, "docs/core/README.md") == "docs/core/README.md"


def test_set_en_registers_new_folders_and_rejects_bad_names(ts):
    m = {"dirs": {}, "files": {}}
    assert ts.set_en(m, "docs/api/00-接口目录/01-登录.md", "docs/api/00-API Index/01-Login.md") == []
    assert m["dirs"] == {"docs/api/00-接口目录": "docs/api/00-API Index"}
    # the folder already has an English name
    assert ts.set_en(m, "docs/api/00-接口目录/02-账号.md", "docs/api/00-Index/02-Accounts.md")
    # colon, missing extension, Chinese left, different depth
    assert ts.set_en(m, "docs/a/x.md", "docs/a/Step 1: X.md")
    assert ts.set_en(m, "docs/a/说明.md", "docs/a/Notes.txt")
    assert ts.set_en(m, "docs/a/说明.md", "docs/a/说明.md")
    assert ts.set_en(m, "docs/a/说明.md", "docs/Notes.md")
    # unchanged names are fine even with a leading dot (upstream's own ".env" folder)
    assert ts.set_en(m, "backend/.env/说明.md", "backend/.env/Notes.md") == []


def test_old_flat_manifest_is_migrated(ts, tmp_path):
    write(tmp_path / "docs/api/00-接口目录/01-登录.md", "x")
    write(ts.MANIFEST, json.dumps({
        "docs/api/00-接口目录": {"source_blob": "x", "translated": "d", "en": "docs/api/00-API Index"},
        "docs/api/00-接口目录/01-登录.md": {"source_blob": "b", "translated": "d", "en": "docs/api/00-API Index/01-Login.md"},
        "README.md": {"source_blob": "c", "translated": "d"},
    }))
    m = ts.load()
    assert m["dirs"] == {"docs/api/00-接口目录": "docs/api/00-API Index"}
    assert m["files"]["README.md"]["en"] == "README.md"
    assert m["files"]["docs/api/00-接口目录/01-登录.md"]["en"] == "docs/api/00-API Index/01-Login.md"


def test_links_point_to_english_translations_or_originals(ts, tmp_path):
    write(tmp_path / "docs/api/00-接口目录.md", "[登录](00-接口目录/01-登录.md) [代码](../../src/main.rs)\n")
    write(tmp_path / "docs/api/00-接口目录/01-登录.md", "登录\n")
    write(tmp_path / "src/main.rs", "")
    write(ts.EN / "docs/api/00-API Index.md",
          "> English translation of [docs/api/00-接口目录.md](x). The Chinese original is authoritative.\n\n"
          "[Login](00-接口目录/01-登录.md) [code](../../src/main.rs)\n")
    write(ts.EN / "docs/api/00-API Index/01-Login.md", "> English translation of [x](y). …\n\nLogin\n")
    m = {"dirs": {}, "files": {}}
    ts.set_en(m, "docs/api/00-接口目录.md", "docs/api/00-API Index.md")
    ts.set_en(m, "docs/api/00-接口目录/01-登录.md", "docs/api/00-API Index/01-Login.md")
    for entry in m["files"].values():
        entry["source_blob"] = "b"
    ts.save(m)
    ts.fix_links(ts.load())
    text = (ts.EN / "docs/api/00-API Index.md").read_text(encoding="utf-8")
    assert "(../../../../docs/api/00-接口目录.md)" in text.splitlines()[0], "header links to the original"
    assert "[Login](00-API%20Index/01-Login.md)" in text, "links to the English translation"
    assert "[code](../../../../src/main.rs)" in text, "links to untranslated files reach the original"
    assert ts.check(ts.load()) == 0


def test_link_target_translated_by_a_translator_is_repaired_by_number(ts, tmp_path):
    write(tmp_path / "docs/a/索引.md", "[一](00-目录/01-登录.md) [二](00-目录/02-账号.md) [三](00-目录/03-凭据.md)\n")
    for name in ("01-登录", "02-账号", "03-凭据"):
        write(tmp_path / f"docs/a/00-目录/{name}.md", "x\n")
    write(ts.EN / "docs/a/Index.md", "> English translation of [x](y). …\n\n[one](00-Directory/01-Login.md)\n")
    m = {"dirs": {}, "files": {}}
    ts.set_en(m, "docs/a/索引.md", "docs/a/Index.md")
    m["files"]["docs/a/索引.md"]["source_blob"] = "b"
    ts.save(m)
    ts.fix_links(ts.load())
    assert "[one](../../../../docs/a/00-目录/01-登录.md)" in (ts.EN / "docs/a/Index.md").read_text(encoding="utf-8")


def test_check_reports_unknown_files_and_incomplete_translations(ts, tmp_path):
    write(tmp_path / "docs/x.md", "说明 " + " ".join(f"[{i}](x.md)" for i in range(10)) + "\n")
    write(ts.EN / "docs/x.md", "> English translation of [x](../../../docs/x.md). …\n\nNotes [0](../../../docs/x.md)\n")
    write(ts.EN / "docs/stray.md", "x")
    m = {"dirs": {}, "files": {"docs/x.md": {"en": "docs/x.md", "source_blob": "b", "translated": "d"}}}
    ts.save(m)
    assert ts.check(ts.load()) == 1  # stray.md is nobody's translation
    (ts.EN / "docs/stray.md").unlink()
    assert ts.check(ts.load()) == 0  # incomplete translation is only a warning


def test_retranslate_queues_but_keeps_the_english_path(ts, tmp_path):
    write(tmp_path / "docs/说明.md", "说明\n")
    write(ts.EN / "docs/Notes.md", "x")
    m = {"dirs": {}, "files": {"docs/说明.md": {"en": "docs/Notes.md", "source_blob": "b", "translated": "d"}}}
    ts.save(m)
    assert ts.main(["--retranslate", "docs/说明.md"]) == 0
    m = ts.load()
    assert m["files"]["docs/说明.md"] == {"en": "docs/Notes.md"}
    assert "docs/说明.md" not in ts.recorded(m)
    assert ts.check(m) == 0


def test_rename_moves_the_file_and_links_follow(ts, tmp_path):
    write(tmp_path / "docs/a/说明.md", "说明\n")
    write(tmp_path / "docs/a/索引.md", "[说明](说明.md)\n")
    write(ts.EN / "docs/a/Bad Name.md", "> English translation of [x](y). …\n\nNotes\n")
    write(ts.EN / "docs/a/Index.md", "> English translation of [x](y). …\n\n[Notes](Bad%20Name.md#top)\n")
    m = {"dirs": {}, "files": {
        "docs/a/说明.md": {"en": "docs/a/Bad Name.md", "source_blob": "b", "translated": "d"},
        "docs/a/索引.md": {"en": "docs/a/Index.md", "source_blob": "b", "translated": "d"},
    }}
    ts.save(m)
    assert ts.rename(ts.load(), "docs/a/说明.md", "docs/a/Other/Notes.md")  # folder change refused
    assert ts.rename(ts.load(), "docs/a/说明.md", "docs/a/Index.md")         # taken
    assert ts.main(["--rename", "docs/a/说明.md", "docs/a/Notes.md"]) == 0
    assert (ts.EN / "docs/a/Notes.md").is_file() and not (ts.EN / "docs/a/Bad Name.md").exists()
    assert ts.load()["files"]["docs/a/说明.md"]["en"] == "docs/a/Notes.md"
    assert "[Notes](Notes.md#top)" in (ts.EN / "docs/a/Index.md").read_text(encoding="utf-8")
