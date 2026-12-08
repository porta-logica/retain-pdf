#!/usr/bin/env python3
"""Track English translations of the repository's Chinese documents.

Layout: every translation lives under translations/en/ at an *English* path: folder and file names are translated
too (docs/api/00-接口目录.md -> translations/en/docs/api/00-API Index.md). Paths without Chinese keep their names.
Links inside translations point to other translations when those exist (at their English paths), otherwise to the
Chinese original; the first line of each translation links to its original.

translations/manifest.json:
  "dirs":  { "<original folder>": "<English folder>" }            folders whose name contains Chinese
  "files": { "<original file>": { "en": "<English path>",          relative to translations/en/
                                  "source_blob": "<git blob>",     version of the original that was translated
                                  "translated": "YYYY-MM-DD" } }
When upstream changes an original, its blob changes and the translation is reported as stale.

  translation_status.py                       summary: translated / stale / untranslated
  translation_status.py --stale               stale translations (original paths, one per line)
  translation_status.py --untranslated [--prefix docs/core]   Chinese documents without a translation
  translation_status.py --en PATH             English path of PATH's translation (or the proposed one)
  translation_status.py --original EN_PATH    original of a translation path
  translation_status.py --propose PATH        English path from the known folder names; exit 1 if Chinese parts
                                              remain that still need an English name
  translation_status.py --set-en PATH EN_PATH register the English path for PATH (new translation)
  translation_status.py --forget PATH         drop PATH's entry again if it was never recorded
  translation_status.py --rename PATH NEW_EN  give PATH's translation a better English file name (same folder);
                                              the file is moved and every link to it in other translations follows
  translation_status.py --retranslate PATH... keep the English path, but queue PATH as untranslated again
                                              (e.g. an incomplete translation); the weekly job redoes it
  translation_status.py --record PATH...      mark PATH's translation (at its English path) as current
  translation_status.py --diff PATH           what changed in the original since it was translated
  translation_status.py --fix-links           header links -> originals; other links -> translations when they
                                              exist, else originals; link targets a translator translated restored
  translation_status.py --check [--strict]    exit 1 on structural errors (broken links only with --strict)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

REPO = Path(__file__).resolve().parents[2]
ROOT = REPO / "translations"
EN = ROOT / "en"
MANIFEST = ROOT / "manifest.json"
CJK = re.compile("[一-鿿　-〿＀-￯]")
DOC_SUFFIXES = {".md", ".txt"}
# translations/ and build output; the fork's own English documents (they only quote Chinese).
SKIP_PREFIXES = ("translations/", "frontend/web/dist/", "tests/fixtures/", "docs/ops/planning/i18n/", "ops/fork/")
# Not Chinese documents, they only quote Chinese: the fork's own rules and upstream's other-language READMEs.
SKIP_FILES = {"CLAUDE.fork.md", "README.en.md", "README.vi.md"}
# Link targets may contain spaces (translated names, e.g. "00-API Index/01-Login.md"); an optional "title" is split off.
LINK = re.compile(r"(\[[^\]\n]*\]\()([^)\n]+?)(\))")
TITLE = re.compile(r'\s+"[^"]*"$')
HEADER = re.compile(r"^(> English translation of \[[^\]]*\]\()([^)]*)(\))")
EXTERNAL = ("#", "http://", "https://", "mailto:", "data:")
UNSAFE_NAME = re.compile(r'[/\\:*?"<>|]')

# {"dirs": {orig folder: en folder}, "files": {orig file: {"en", "source_blob", "translated"}}}
Manifest = dict


# ----------------------------------------------------------------------------- git, manifest


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, check=True).stdout


def blob(path: str) -> str | None:
    full = REPO / path
    return git("hash-object", str(full)).strip() if full.is_file() else None


def load() -> Manifest:
    raw = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {}
    if "files" in raw or "dirs" in raw:
        return {"dirs": dict(raw.get("dirs", {})), "files": dict(raw.get("files", {}))}
    # Older flat layout {orig: {"source_blob", "translated"[, "en"]}}; folder names were mixed in as entries.
    manifest: Manifest = {"dirs": {}, "files": {}}
    for orig, entry in raw.items():
        if (REPO / orig).is_dir():
            if entry.get("en"):
                manifest["dirs"][orig] = entry["en"]
            continue
        manifest["files"][orig] = {"en": entry.get("en", orig), **{k: v for k, v in entry.items() if k != "en"}}
    return manifest


def save(manifest: Manifest) -> None:
    data = {
        "dirs": dict(sorted(manifest["dirs"].items())),
        "files": {k: dict(sorted(v.items())) for k, v in sorted(manifest["files"].items())},
    }
    MANIFEST.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def recorded(manifest: Manifest) -> dict[str, dict[str, str]]:
    """File entries whose translation was recorded (has a source blob)."""
    return {k: v for k, v in manifest["files"].items() if v.get("source_blob")}


# ----------------------------------------------------------------------------- paths


def has_cjk(path: str) -> bool:
    return bool(CJK.search(path))


def en_dir(manifest: Manifest, orig_dir: str) -> str:
    """English path of an original folder: known folder names applied, unknown Chinese parts left as they are."""
    if orig_dir in ("", "."):
        return ""
    parts = PurePosixPath(orig_dir).parts
    result = ""
    for i in range(1, len(parts) + 1):
        prefix = "/".join(parts[:i])
        result = manifest["dirs"].get(prefix) or (f"{result}/{parts[i - 1]}" if result else parts[i - 1])
    return result


def en_path(manifest: Manifest, orig: str) -> str:
    """English path of a file's translation: registered, or proposed from the known folder names."""
    entry = manifest["files"].get(orig)
    if entry and entry.get("en"):
        return entry["en"]
    p = PurePosixPath(orig)
    folder = en_dir(manifest, str(p.parent))
    return f"{folder}/{p.name}" if folder else p.name


def original_of(manifest: Manifest, en_rel: str) -> str | None:
    for orig, entry in manifest["files"].items():
        if entry.get("en") == en_rel:
            return orig
    return None


def validate_en(manifest: Manifest, orig: str, en: str) -> list[str]:
    o, e = PurePosixPath(orig).parts, PurePosixPath(en).parts
    if len(o) != len(e):
        return [f"{en}: must have as many folder levels as {orig}"]
    problems = []
    if has_cjk(en):
        problems.append(f"{en}: English path still contains Chinese")
    if PurePosixPath(orig).suffix != PurePosixPath(en).suffix:
        problems.append(f"{en}: must keep the file extension of {orig}")
    for orig_part, part in zip(o, e):
        if part == orig_part:
            continue  # unchanged names (e.g. upstream's own ".env" folder) are fine as they are
        if not part.strip() or part.startswith(".") or part != part.strip() or UNSAFE_NAME.search(part):
            problems.append(f"{en}: invalid name '{part}' (no leading dot, no / \\ : * ? \" < > |)")
    for i in range(1, len(o)):
        prefix, en_prefix = "/".join(o[:i]), "/".join(e[:i])
        known = manifest["dirs"].get(prefix)
        if known is None and has_cjk(o[i - 1]):
            continue  # a new Chinese folder: this registration names it
        expected = known if known is not None else en_dir(manifest, prefix)
        if expected != en_prefix:
            problems.append(f"{en}: folder {prefix} is {expected}, not {en_prefix}")
    taken = original_of(manifest, en)
    if taken and taken != orig:
        problems.append(f"{en}: already used by the translation of {taken}")
    return problems


def set_en(manifest: Manifest, orig: str, en: str) -> list[str]:
    problems = validate_en(manifest, orig, en)
    if problems:
        return problems
    o, e = PurePosixPath(orig).parts, PurePosixPath(en).parts
    for i in range(1, len(o)):
        if has_cjk(o[i - 1]):
            manifest["dirs"].setdefault("/".join(o[:i]), "/".join(e[:i]))
    manifest["files"].setdefault(orig, {})["en"] = en
    return []


# ----------------------------------------------------------------------------- documents


def chinese_documents(prefix: str = "") -> list[str]:
    out = []
    for path in git("ls-files", "-z").split("\0"):
        if not path or not path.startswith(prefix) or path.startswith(SKIP_PREFIXES) or path in SKIP_FILES:
            continue
        if Path(path).suffix not in DOC_SUFFIXES:
            continue
        try:
            if CJK.search((REPO / path).read_text(encoding="utf-8")):
                out.append(path)
        except (UnicodeDecodeError, FileNotFoundError):
            continue
    return sorted(out)


def stale(manifest: Manifest) -> list[str]:
    return sorted(p for p, entry in recorded(manifest).items() if blob(p) != entry["source_blob"])


def translations(manifest: Manifest):
    """(original, translation file) for every recorded translation that exists."""
    for orig, entry in sorted(recorded(manifest).items()):
        path = EN / entry["en"]
        if path.is_file():
            yield orig, path


# ----------------------------------------------------------------------------- links


def split_target(target: str) -> tuple[str, str]:
    target = TITLE.sub("", target.strip())
    path, _, anchor = target.partition("#")
    return unquote(path.strip("<>")), anchor


def encode(path: str) -> str:
    return path.replace(" ", "%20")  # link targets must not contain spaces; everything else stays readable


def header_and_body(text: str) -> tuple[str, str]:
    if text.startswith("> English translation of"):
        header, sep, body = text.partition("\n")
        return header + sep, body
    return "", text


def fix_header(header: str, orig: str, translation: Path) -> str:
    target = encode(os.path.relpath(REPO / orig, translation.parent))
    return HEADER.sub(lambda m: f"{m.group(1)}{target}{m.group(3)}", header, count=1)


def restore_translated_targets(orig: str, translation: Path, body: str) -> str:
    """Undo link targets a translator translated (00-接口目录.md -> 00-API-Directory.md): only when the translation
    has exactly as many links as the original, so link i corresponds to link i; broken targets take the original's."""
    original = REPO / orig
    ours = list(LINK.finditer(body))
    theirs = [m.group(2) for m in LINK.finditer(original.read_text(encoding="utf-8"))]
    if len(ours) != len(theirs):
        return body
    index = iter(range(len(ours)))

    def repl(match: re.Match[str]) -> str:
        i = next(index)
        target = match.group(2)
        if target.startswith(EXTERNAL) or target == theirs[i]:
            return match.group(0)
        path, _ = split_target(target)
        if path and ((translation.parent / path).exists() or (original.parent / path).exists()):
            return match.group(0)
        return f"{match.group(1)}{theirs[i]}{match.group(3)}"

    return LINK.sub(repl, body)


NUMBER_PREFIX = re.compile(r"^(\d+)[-_ .]")


def number_key(path: str) -> tuple[str, ...] | None:
    """Leading numbers of every path part ("00-接口目录/01-登录.md" -> ("00", "01")); None if a part has none."""
    parts = [p for p in PurePosixPath(path).parts if p not in (".", "..")]
    keys = [m.group(1) for m in (NUMBER_PREFIX.match(p) for p in parts) if m]
    return tuple(keys) if parts and len(keys) == len(parts) else None


def restore_by_number(orig: str, translation: Path, body: str) -> str:
    """Repair a broken link whose name a translator translated, when the original document has exactly one link
    with the same leading numbers ("00-API Directory/01-Login.md" -> "00-接口目录/01-登录和健康检查.md")."""
    original = REPO / orig
    candidates: dict[tuple[str, ...], list[str]] = {}
    for m in LINK.finditer(original.read_text(encoding="utf-8")):
        target = m.group(2)
        if target.startswith(EXTERNAL):
            continue
        key = number_key(split_target(target)[0])
        if key and target not in candidates.setdefault(key, []):
            candidates[key].append(target)

    def repl(match: re.Match[str]) -> str:
        target = match.group(2)
        if target.startswith(EXTERNAL):
            return match.group(0)
        path, anchor = split_target(target)
        if not path or (translation.parent / path).exists() or (original.parent / path).exists():
            return match.group(0)
        found = candidates.get(number_key(path) or ())
        if not found or len(found) != 1:
            return match.group(0)
        fixed = split_target(found[0])[0]
        return f"{match.group(1)}{fixed}{'#' + anchor if anchor else ''}{match.group(3)}"

    return LINK.sub(repl, body)


def meant_original(orig: str, translation: Path, path: str) -> str | None:
    """Repo-relative original a link means; None to leave the link alone. Links may be written for the
    original's folder (as copied from upstream) or for the translation's folder (already rewritten)."""
    repo, en = REPO.resolve(), EN.resolve()
    here = (translation.parent / path).resolve()
    if here.exists():
        if here.is_relative_to(en):
            return None  # already points to a translation
        return here.relative_to(repo).as_posix() if here.is_relative_to(repo) else None
    there = ((REPO / orig).parent / path).resolve()
    if there.exists() and there.is_relative_to(repo) and not there.is_relative_to(en):
        return there.relative_to(repo).as_posix()
    return None


def retarget(manifest: Manifest, orig: str, translation: Path, body: str) -> str:
    done = recorded(manifest)

    def repl(match: re.Match[str]) -> str:
        target = match.group(2)
        if target.startswith(EXTERNAL):
            return match.group(0)
        path, anchor = split_target(target)
        meant = meant_original(orig, translation, path) if path else None
        if meant is None:
            return match.group(0)
        if meant in done and (EN / done[meant]["en"]).is_file():
            dest = EN / done[meant]["en"]
        elif (REPO / meant).is_dir() and (EN / en_dir(manifest, meant)).is_dir():
            dest = EN / en_dir(manifest, meant)
        else:
            dest = REPO / meant
        new = encode(os.path.relpath(dest, translation.parent)) + (f"#{anchor}" if anchor else "")
        return f"{match.group(1)}{new}{match.group(3)}"

    return LINK.sub(repl, body)


def fix_links(manifest: Manifest) -> int:
    changed = 0
    for orig, translation in translations(manifest):
        text = translation.read_text(encoding="utf-8")
        header, body = header_and_body(text)
        if header:
            header = fix_header(header, orig, translation)
        body = restore_translated_targets(orig, translation, body)
        body = restore_by_number(orig, translation, body)
        body = retarget(manifest, orig, translation, body)
        if header + body != text:
            translation.write_text(header + body, encoding="utf-8")
            changed += 1
    print(f"links rewritten in {changed} file(s)")
    return 0


def rename(manifest: Manifest, orig: str, new_en: str) -> list[str]:
    entry = recorded(manifest).get(orig)
    if not entry:
        return [f"{orig}: no recorded translation"]
    old_en = entry["en"]
    if new_en == old_en:
        return []
    if PurePosixPath(new_en).parent != PurePosixPath(old_en).parent:
        return [f"{new_en}: --rename changes the file name only; keep the folder {PurePosixPath(old_en).parent}"]
    problems = validate_en(manifest, orig, new_en)
    if (EN / new_en).exists():
        problems.append(f"translations/en/{new_en} exists already")
    if not (EN / old_en).is_file():
        problems.append(f"translations/en/{old_en} is missing")
    if problems:
        return problems
    old_abs, new_abs = (EN / old_en).resolve(), EN / new_en
    # Links to the old name in other translations follow the file.
    for _, translation in translations(manifest):
        text = translation.read_text(encoding="utf-8")
        head, body = header_and_body(text)

        def repl(match: re.Match[str]) -> str:
            target = match.group(2)
            if target.startswith(EXTERNAL):
                return match.group(0)
            path, anchor = split_target(target)
            if not path or (translation.parent / path).resolve() != old_abs:
                return match.group(0)
            new = encode(os.path.relpath(new_abs, translation.parent)) + (f"#{anchor}" if anchor else "")
            return f"{match.group(1)}{new}{match.group(3)}"

        new_body = LINK.sub(repl, body)
        if new_body != body:
            translation.write_text(head + new_body, encoding="utf-8")
    tracked = subprocess.run(["git", "ls-files", "--error-unmatch", str(EN / old_en)], cwd=REPO,
                             capture_output=True).returncode == 0
    if tracked:
        git("mv", str(EN / old_en), str(new_abs))
    else:
        (EN / old_en).rename(new_abs)
    entry["en"] = new_en
    save(manifest)
    return []


# ----------------------------------------------------------------------------- check


def check(manifest: Manifest, strict: bool = False) -> int:
    problems: list[str] = []
    warnings: list[str] = []
    known = {entry["en"] for entry in manifest["files"].values() if entry.get("en")}
    for path in sorted(EN.rglob("*")):
        rel = path.relative_to(EN).as_posix()
        if path.is_file() and rel not in known:
            problems.append(f"translations/en/{rel}: not the translation of any manifest entry")
    for orig, entry in sorted(manifest["files"].items()):
        if not entry.get("source_blob"):
            continue  # queued for (re)translation: counted as untranslated
        if not (EN / entry["en"]).is_file():
            problems.append(f"{orig}: translations/en/{entry['en']} is missing")
            continue
        problems += [f"{orig}: {p}" for p in validate_en(manifest, orig, entry["en"])]
        o = PurePosixPath(orig).parts
        for i in range(1, len(o)):
            if has_cjk(o[i - 1]) and "/".join(o[:i]) not in manifest["dirs"]:
                problems.append(f"{orig}: folder {'/'.join(o[:i])} has no English name in dirs")
    for orig_dir, en in sorted(manifest["dirs"].items()):
        if has_cjk(en):
            problems.append(f"dirs: {orig_dir} -> {en} still contains Chinese")
    for orig, translation in translations(manifest):
        _, body = header_and_body(translation.read_text(encoding="utf-8"))
        ours = sum(1 for m in LINK.finditer(body) if not m.group(2).startswith("http"))
        theirs = sum(1 for m in LINK.finditer((REPO / orig).read_text(encoding="utf-8")) if not m.group(2).startswith("http"))
        if theirs - ours >= 3 and ours < theirs * 0.9:
            warnings.append(f"translations/en/{translation.relative_to(EN).as_posix()}: {ours} links, original has "
                            f"{theirs}: translation probably incomplete (retranslate)")
        for match in LINK.finditer(body):
            target = match.group(2)
            if target.startswith(EXTERNAL):
                continue
            path, _ = split_target(target)
            if path and not (translation.parent / path).exists():
                (problems if strict else warnings).append(
                    f"translations/en/{translation.relative_to(EN).as_posix()}: broken link {target}")
    for line in warnings:
        print(f"warning: {line}", file=sys.stderr)
    for line in problems:
        print(f"error: {line}", file=sys.stderr)
    return 1 if problems else 0


# ----------------------------------------------------------------------------- main


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--stale", action="store_true")
    parser.add_argument("--untranslated", action="store_true")
    parser.add_argument("--prefix", default="")
    parser.add_argument("--en", metavar="PATH")
    parser.add_argument("--original", metavar="EN_PATH")
    parser.add_argument("--propose", metavar="PATH")
    parser.add_argument("--set-en", nargs=2, metavar=("PATH", "EN_PATH"))
    parser.add_argument("--forget", metavar="PATH")
    parser.add_argument("--retranslate", nargs="+", metavar="PATH")
    parser.add_argument("--rename", nargs=2, metavar=("PATH", "NEW_EN_PATH"))
    parser.add_argument("--record", nargs="+", metavar="PATH")
    parser.add_argument("--diff", metavar="PATH")
    parser.add_argument("--fix-links", action="store_true")
    parser.add_argument("--check", action="store_true", help="fail on structural errors; broken links warn")
    parser.add_argument("--strict", action="store_true", help="with --check: broken links fail too")
    args = parser.parse_args(argv)
    manifest = load()

    if args.en:
        print(en_path(manifest, args.en))
        return 0
    if args.original:
        orig = original_of(manifest, args.original)
        print(orig or "")
        return 0 if orig else 1
    if args.propose:
        proposal = en_path(manifest, args.propose)
        print(proposal)
        return 1 if has_cjk(proposal) else 0
    if args.set_en:
        orig, en = args.set_en
        problems = set_en(manifest, orig, en)
        for line in problems:
            print(f"error: {line}", file=sys.stderr)
        if problems:
            return 1
        save(manifest)
        return 0
    if args.forget:
        entry = manifest["files"].get(args.forget)
        if entry is not None and not entry.get("source_blob"):
            del manifest["files"][args.forget]
            folders = {str(PurePosixPath(o).parent) for o in manifest["files"]}
            manifest["dirs"] = {d: e for d, e in manifest["dirs"].items()
                                if any(f == d or f.startswith(d + "/") for f in folders)}
            save(manifest)
        return 0
    if args.rename:
        problems = rename(manifest, *args.rename)
        for line in problems:
            print(f"error: {line}", file=sys.stderr)
        return 1 if problems else 0
    if args.retranslate:
        for orig in args.retranslate:
            entry = manifest["files"].get(orig)
            if not entry:
                print(f"error: {orig} has no translation", file=sys.stderr)
                return 1
            entry.pop("source_blob", None)
            entry.pop("translated", None)
        save(manifest)
        return 0
    if args.record:
        today = dt.date.today().isoformat()
        for orig in args.record:
            en = en_path(manifest, orig)
            if has_cjk(en):
                print(f"error: {orig}: no English path yet (use --set-en first)", file=sys.stderr)
                return 1
            if not (EN / en).is_file():
                print(f"error: translations/en/{en} does not exist", file=sys.stderr)
                return 1
            problems = set_en(manifest, orig, en)
            if problems:
                for line in problems:
                    print(f"error: {line}", file=sys.stderr)
                return 1
            manifest["files"][orig].update({"source_blob": blob(orig) or "", "translated": today})
        save(manifest)
        return 0
    if args.diff:
        entry = recorded(manifest).get(args.diff)
        if not entry:
            print(f"error: {args.diff} has no translation", file=sys.stderr)
            return 1
        old = git("cat-file", "-p", entry["source_blob"])
        tmp = ROOT / ".old-source.tmp"
        tmp.write_text(old, encoding="utf-8")
        try:
            result = subprocess.run(["git", "diff", "--no-index", "--", str(tmp), str(REPO / args.diff)],
                                    cwd=REPO, capture_output=True, text=True)
            sys.stdout.write(result.stdout)
        finally:
            tmp.unlink()
        return 0
    if args.fix_links:
        return fix_links(manifest)
    if args.check:
        return check(manifest, strict=args.strict)
    if args.stale:
        print("\n".join(stale(manifest)))
        return 0
    done = recorded(manifest)
    untranslated = [p for p in chinese_documents(args.prefix) if p not in done]
    if args.untranslated:
        print("\n".join(untranslated))
        return 0
    old = stale(manifest)
    print(f"translated: {len(done)} (stale: {len(old)}), untranslated Chinese documents: {len(untranslated)}")
    for path in old:
        print(f"  stale: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
