#!/usr/bin/env python3
"""Translate one Chinese document (or path names) into English with the local `tl` CLI (translate-local).

Used by ops/fork/translate-docs.sh (engine "local", the default). Free to run: the model runs on this machine.

  translate_local.py ORIGINAL EN_PATH       translate ORIGINAL into translations/en/EN_PATH
  translate_local.py --name PATH            print PATH with its Chinese folder/file names translated
  translate_local.py --import-glossary      import translations/tools/glossary.csv into tl's glossary

What the helper does around the model, because a local model on its own damages Markdown:
- link targets and URLs are replaced by placeholders (⟦L1⟧ …) before translation and restored afterwards, so they
  can never be translated (translations/tools/translation_status.py --fix-links points them at translations later);
- the document is split into chunks at blank lines and headings (fenced code blocks stay whole); chunks without
  Chinese are copied unchanged; one `tl translate` call per chunk keeps every call small enough for the model;
- every placeholder must come back exactly once per chunk, otherwise the chunk is retried once and then the whole
  document fails (exit 2) instead of being stored incomplete;
- the header line linking the original is written by the helper, not by the model.

Environment: RETAIN_TL (default "tl"), RETAIN_TL_CHUNK (max characters per chunk, default 1500).
"""
from __future__ import annotations

import csv
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path, PurePosixPath

REPO = Path(__file__).resolve().parents[2]
EN = REPO / "translations" / "en"
GLOSSARY = Path(__file__).resolve().parent / "glossary.csv"
TL = shlex.split(os.environ.get("RETAIN_TL", "tl"))
CHUNK = int(os.environ.get("RETAIN_TL_CHUNK", "1500"))
CJK = re.compile("[一-鿿　-〿＀-￯]")
LINK_TARGET = re.compile(r"(\]\()([^)\n]+?)(\))")
URL = re.compile(r"(?<![(\w])https?://[^\s)<>\]]+")
PLACEHOLDER = re.compile(r"⟦[LU]\d+⟧")
FENCE = re.compile(r"^\s*(```|~~~)")
NUMBER_PREFIX = re.compile(r"^(\d+[-_ .])")
BAD_CHARS = re.compile(r'[/\\:*?"<>|]')


class TranslationError(RuntimeError):
    pass


def tl_translate(text: str) -> str:
    result = subprocess.run([*TL, "translate", "--from", "zh", "--to", "en"], input=text, capture_output=True,
                            text=True, timeout=600)
    if result.returncode != 0:
        raise TranslationError(f"tl failed: {result.stderr.strip()[-300:]}")
    return result.stdout.rstrip("\n")


# ----------------------------------------------------------------------------- masking


def mask(text: str) -> tuple[str, dict[str, str]]:
    slots: dict[str, str] = {}

    def link(m: re.Match[str]) -> str:
        key = f"⟦L{len(slots) + 1}⟧"
        slots[key] = m.group(2)
        return f"{m.group(1)}{key}{m.group(3)}"

    def url(m: re.Match[str]) -> str:
        key = f"⟦U{len(slots) + 1}⟧"
        slots[key] = m.group(0)
        return key

    return URL.sub(url, LINK_TARGET.sub(link, text)), slots


def unmask(text: str, slots: dict[str, str]) -> str:
    return PLACEHOLDER.sub(lambda m: slots.get(m.group(0), m.group(0)), text)


# ----------------------------------------------------------------------------- chunks


def blocks(text: str) -> list[str]:
    """Paragraph-like blocks: split at blank lines and before headings; fenced code blocks stay whole."""
    out: list[str] = []
    current: list[str] = []
    in_fence = False
    for line in text.split("\n"):
        if FENCE.match(line):
            if not in_fence and current:
                out.append("\n".join(current))
                current = []
            current.append(line)
            if in_fence:
                out.append("\n".join(current))
                current = []
            in_fence = not in_fence
            continue
        if in_fence:
            current.append(line)
            continue
        if not line.strip() or line.lstrip().startswith("#"):
            if current:
                out.append("\n".join(current))
                current = []
            if not line.strip():
                out.append("")
                continue
        current.append(line)
    if current:
        out.append("\n".join(current))
    return out


def chunks(text: str, limit: int = CHUNK) -> list[str]:
    """Group blocks into chunks of at most `limit` characters (a longer single block stays one chunk)."""
    out: list[str] = []
    current: list[str] = []
    size = 0
    for block in blocks(text):
        if current and size + len(block) + 1 > limit and block != "":
            out.append("\n".join(current))
            current, size = [], 0
        current.append(block)
        size += len(block) + 1
    if current:
        out.append("\n".join(current))
    return out


def translate_chunk(chunk: str) -> str:
    if not CJK.search(chunk):
        return chunk
    expected = sorted(PLACEHOLDER.findall(chunk))
    lead = chunk[: len(chunk) - len(chunk.lstrip("\n"))]
    trail = chunk[len(chunk.rstrip("\n")):]
    for _ in range(2):
        out = tl_translate(chunk.strip("\n"))
        if sorted(PLACEHOLDER.findall(out)) == expected:
            return lead + out + trail
    raise TranslationError(f"links or URLs lost in a chunk starting: {chunk.strip()[:80]!r}")


def translate_document(text: str) -> str:
    masked, slots = mask(text)
    translated = "\n".join(translate_chunk(c) for c in chunks(masked))
    return unmask(translated, slots)


def header(original: str, en_path: str) -> str:
    target = os.path.relpath(REPO / original, (EN / en_path).parent).replace(" ", "%20")
    return f"> English translation of [{original}]({target}). The Chinese original is authoritative.\n\n"


# ----------------------------------------------------------------------------- names


def clean_name(english: str, original: str) -> str:
    """One translated path part: one line, no invalid characters, original number/date prefix and extension kept."""
    name = english.strip().splitlines()[0].strip().strip("`'\"“”‘’.")
    name = name.replace(": ", " - ").replace("：", " - ")
    name = BAD_CHARS.sub("-", name)
    name = re.sub(r"\s+", " ", name).strip(" -")
    prefix = NUMBER_PREFIX.match(original)
    stem_orig, ext = os.path.splitext(original)
    stem, _ = os.path.splitext(name) if ext and name.lower().endswith(ext.lower()) else (name, "")
    if prefix and not stem.startswith(prefix.group(1).rstrip("-_ .")):
        stem = f"{prefix.group(1)}{stem}"
    if not stem or CJK.search(stem):
        raise TranslationError(f"no usable English name for {original!r}: {english!r}")
    return f"{stem}{ext}"


def translate_name(part: str) -> str:
    stem, ext = os.path.splitext(part)
    prefix = NUMBER_PREFIX.match(stem)
    core = stem[prefix.end():] if prefix else stem
    # "标题：" (title:) makes the model answer with a short, title-style phrase instead of a sentence.
    english = re.sub(r"^\s*title\s*[:：]\s*", "", tl_translate(f"标题：{core}"), flags=re.I) if CJK.search(core) else core
    return clean_name(f"{prefix.group(1) if prefix else ''}{english}{ext}", part)


def translate_path(path: str) -> str:
    return "/".join(translate_name(p) if CJK.search(p) else p for p in PurePosixPath(path).parts)


# ----------------------------------------------------------------------------- glossary


def import_glossary() -> int:
    rows = list(csv.reader(GLOSSARY.open(encoding="utf-8")))
    result = subprocess.run([*TL, "glossary", "import", str(GLOSSARY)], capture_output=True, text=True)
    if result.returncode != 0:
        print(f"error: tl glossary import failed: {result.stderr.strip()}", file=sys.stderr)
        return 1
    print(f"glossary: {len(rows) - 1} terms imported")
    return 0


def glossary_terms() -> str:
    """'领域 domain, 任务 job, …' for prompts (the Claude engine uses the same terms)."""
    rows = list(csv.DictReader(GLOSSARY.open(encoding="utf-8")))
    return ", ".join(f"{r['source']} {r['target']}" for r in rows)


# ----------------------------------------------------------------------------- main


def main(argv: list[str]) -> int:
    try:
        if argv[:1] == ["--import-glossary"]:
            return import_glossary()
        if argv[:1] == ["--terms"]:
            print(glossary_terms())
            return 0
        if argv[:1] == ["--name"] and len(argv) == 2:
            print(translate_path(argv[1]))
            return 0
        if len(argv) == 2 and not argv[0].startswith("-"):
            original, en_path = argv
            if PurePosixPath(en_path).is_absolute() or ".." in PurePosixPath(en_path).parts:
                raise TranslationError(f"EN_PATH must be relative to translations/en/: {en_path!r}")
            text = (REPO / original).read_text(encoding="utf-8")
            out = header(original, en_path) + translate_document(text)
            target = EN / en_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(out if out.endswith("\n") else out + "\n", encoding="utf-8")
            left = len(CJK.findall(out)) / max(1, len(CJK.findall(text)))
            print(f"{original} -> translations/en/{en_path} ({len(chunks(mask(text)[0]))} chunks, "
                  f"{left:.0%} of the Chinese characters left)")
            return 0
    except (TranslationError, subprocess.TimeoutExpired, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(__doc__, file=sys.stderr)
    return 64


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
