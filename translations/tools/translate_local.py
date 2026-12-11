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
TABLE_ROW = re.compile(r"^\s*\|.*\|\s*$")
NUMBER_PREFIX = re.compile(r"^(\d+[-_ .])")
BAD_CHARS = re.compile(r'[/\\:*?"<>|]')
IN_FENCE = -1
IN_TABLE = 1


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
    """Paragraph-like blocks: split at blank lines and before headings; fenced code blocks stay whole.

        TranslateGemma Best Practices & Edge Cases (Markdown)

        Do not wrap the table by fences (```).
            TranslateGemma treats fenced code blocks as literal code to leave untranslated. Pass the table as raw Markdown.
        Column widths will shift.
            Translated cell text is often longer or shorter than the original. \
            While Markdown renderers will still parse the table properly, run the output through a \
            formatter (like Prettier or mdformat) afterward if you need aligned source pipes.
        Avoid translating giant tables in one pass.
            Because tables repeat structural tokens (|) frequently, \
            very large tables can cause output truncation or row drift. Split tables larger than ~30–40 rows \
            into smaller chunks, repeating the header row in each chunk so the model maintains column context.
        Translating tables from images:
            If your table is inside a screenshot or scanned PDF page, \
            switch "type": "text" to "type": "image" (with "url" or "image"). TranslateGemma extracts and \
            translates image text natively, though converting the image to \
             Markdown first usually yields cleaner pipe formatting.
    """
    out: list[str] = []
    current: list[str] = []
    in_block: int = 0
    heading: str = ""

    def close_current():
        nonlocal out, current, in_block
        out.append("\n".join(current))
        current = []

    for line in text.split("\n"):
        if TABLE_ROW.match(line):
            if not heading:
                heading = line
            else:
                if line.count('|') != heading.count('|'):
                    print(f"broken md columns in source:\n{line}", file=sys.stderr)
            if in_block != IN_TABLE and current:
                close_current()
                current.append(heading)
            in_block = IN_TABLE
            current.append(line.replace("|", "`|`"))
            if len(current) > 5:
                close_current()
            continue
        if FENCE.match(line):
            if in_block != IN_FENCE and current:
                close_current()
            in_block = IN_FENCE
            current.append(line)
            continue
        in_block = 0
        heading = ""
        if not line.strip() or line.lstrip().startswith("#"):
            if current:
                close_current()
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


LINK_SLOT = re.compile(r"\]\(⟦L\d+⟧\)")
LOOSE_LINK_SLOT = re.compile(r" \]\s+\((⟦L\d+⟧)\)")


def repair(out: str) -> str:
    """Harmless model habits that would break Markdown links: "[text] (⟦L1⟧)" -> "[text](⟦L1⟧)"."""
    return LOOSE_LINK_SLOT.sub(r"](\1)", out)


# A small model sometimes answers instead of translating ("Here are some questions regarding …").
CHATTER = re.compile(r"(^|\|)\s*(here (is|are)\b|sure\b|okay\b|ok,|certainly\b|i('m| am) sorry|as an ai\b|"
                     r"i can(not|'t)\b|translation:)", re.I | re.M)  # at the start of a line or table cell


def chatter(source: str, out: str) -> bool:
    return bool(CHATTER.search(out)) and not CHATTER.search(source)


def acceptable(source: str, out: str) -> bool:
    """Every placeholder back exactly once, links still in link syntax; table rows keep their columns;
    no chat reply instead of a translation."""
    if chatter(source, out):
        return False
    if sorted(PLACEHOLDER.findall(out)) != sorted(PLACEHOLDER.findall(source)):
        print(f"\nplaceholder error:\n{source}\n\n{out}", file=sys.stderr)
        return False
    if sorted(LINK_SLOT.findall(out)) != sorted(LINK_SLOT.findall(source)):
        print(f"\nlink error:\n{source}\n\n{out}", file=sys.stderr)
        return False
    src_rows = [line for line in source.split("\n") if line.lstrip().startswith("|")]
    out_rows = [line for line in out.split("\n") if line.lstrip().startswith("|")]
    if src_rows and [r.count("|") for r in src_rows] != [r.count("|") for r in out_rows]:
        print(f"\ncolumn mismatch error:\n{source}\n\n{out}", file=sys.stderr)
        return False
    return True


def split_smaller(chunk: str) -> list[str]:
    """Smaller pieces of a failed chunk: its blocks, or for a single block its lines (table rows, list items)."""
    parts = blocks(chunk)
    if len([p for p in parts if p.strip()]) > 1:
        return parts
    lines = chunk.split("\n")
    return lines if len(lines) > 1 else []


LINK_IN_TEXT = re.compile(r"\[([^\]\n]*)\]\((⟦L\d+⟧)\)")


def translate_plain(text: str) -> str:
    """A text piece without links: translated if it contains Chinese, surrounding spaces kept."""
    core = text.strip()
    if not core or not CJK.search(core):
        return text
    for _ in range(2):
        out = tl_translate(core).strip()
        if not chatter(core, out):
            break
    else:
        raise TranslationError(f"the model answered instead of translating: {core[:80]!r}")
    return text[: len(text) - len(text.lstrip())] + out + text[len(text.rstrip()):]


def translate_around_links(line: str) -> str:
    parts, pos = [], 0
    for m in LINK_IN_TEXT.finditer(line):
        parts.append(translate_plain(line[pos:m.start()]))
        parts.append(f"[{translate_plain(m.group(1))}]({m.group(2)})")
        pos = m.end()
    parts.append(translate_plain(line[pos:]))
    out = "".join(parts)
    if not acceptable(line, out):  # a URL placeholder lost in the plain text: nothing smaller is left to try
        raise TranslationError(f"URLs lost in: {line[:80]!r}")
    return out


def translate_chunk(chunk: str) -> str:
    """Translate one chunk; after two failed attempts (lost link, broken table row, model error such as the
    repeat limit) translate its blocks, then its single lines, one by one; fail only if a single line fails."""
    if not CJK.search(chunk):
        return chunk
    lead = chunk[: len(chunk) - len(chunk.lstrip("\n"))]
    trail = chunk[len(chunk.rstrip("\n")):]
    body = chunk.strip("\n")
    problem = ""
    for _ in range(1):
        try:
            out = repair(tl_translate(body))
        except TranslationError as error:
            problem = str(error)
            continue
        if acceptable(body, out):
            return lead + out + trail
        problem = "links, URLs or table columns lost"
    pieces = split_smaller(body)
    if not pieces and TABLE_ROW.match(body):
        # Last resort for a table row: translate cell by cell, so its columns cannot be merged or lost.
        cells = body.strip().strip("|").split("|")
        return lead + "| " + " | ".join(translate_chunk(c.strip()) if c.strip() else "" for c in cells) + " |" + trail
    if not pieces and LINK_IN_TEXT.search(body):
        # Final fallback for one line or cell: translate only the texts around and inside its links; the link
        # syntax and targets never go through the model.
        return lead + translate_around_links(body) + trail
    if not pieces:
        raise TranslationError(f"{problem} in: {body[:80]!r}")
    return lead + "\n".join(translate_chunk(piece) for piece in pieces) + trail


def translate_document(text: str) -> str:
    masked, slots = mask(text)
    translated = "\n".join(translate_chunk(c) for c in chunks(masked))
    return unmask(translated.replace("`|`", "|"), slots)


def header(original: str, en_path: str) -> str:
    target = os.path.relpath(REPO / original, (EN / en_path).parent).replace(" ", "%20")
    return f"> English translation of [{original}]({target}). The Chinese original is authoritative.\n\n"


# ----------------------------------------------------------------------------- names


def clean_name(english: str, original: str) -> str:
    """One translated path part: one line, no invalid characters, original number/date prefix and extension kept."""
    name = english.strip().splitlines()[0].strip().strip("`'\"“”‘’.")
    name = re.sub(r"[\"“”„«»「」『』`]", "", name)  # quotation marks are dropped, not turned into hyphens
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
