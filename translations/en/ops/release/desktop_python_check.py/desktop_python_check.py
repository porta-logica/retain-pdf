"""The self-contained installation package includes: Python Can it be used?——Run it inside the pre-built package using its built-in interpreter（desktop_python_bundle.py check Adjust it）。

Use only standard libraries，Parameters：--members <Name,Name,...>（Package name for backend workspace members）。 The scan is performed on the file itself, which is inserted：

1. Each package in the workspace contains；It declares its dependencies（Not included extra）They were all installed as well.
2. Each module within each package can import（Missing packages or data files in import This will be reported immediately）。
3. Registration form for translation engine, organized by "module":Both the "function" string loading entry points should be able to load
   （retainpdf-translation-classic / -agent The reason is that it only loads strings, without including them in the dependencies，2026-11-22 Something was missing from the package）。
4. All from the source code import（Includes functions that are only used when needed import of）The third-party libraries that are being referenced have been installed；
   Indeed, it is an option to write it in OPTIONAL_IMPORTS And also, please state the reason.

All achieved through printing desktop_python_check=ok，Exit code 0；Otherwise, list the issues one by one，Exit code 1。
"""
from __future__ import annotations

import argparse
import ast
import importlib
import importlib.metadata as metadata
import importlib.util
import pkgutil
import re
import sys
import traceback

# In the source code import Yes, but there might be third-party libraries that aren't included in the installation package：Only in try Inside use，If a feature is missing, simply skip it.
OPTIONAL_IMPORTS = {
    "fontTools": (
        "foundation/config/fonts.py When reading the name of a font family, first try it out fontTools，Return the default name table without installing it；"
        "render/output/rpr_fit/reader_layout.py For the reading page HTML Page-specific font subset（retainpdf-pipeline[reader-fonts]），Don't install it without checking"
    ),
    "brotli": (
        "render/output/rpr_fit/reader_layout.py Convert font subsets woff2 Get it（retainpdf-pipeline[reader-fonts]），"
        "Do not change the font or list format without installing the font fonts It is empty，HTML Return to the default font on this device"
    ),
    "rapidocr": (
        "ocr/document_schema/formula_number_ocr.py OCR of formula number screenshot from scanned document（retainpdf-pipeline[scan-ocr]），"
        "Skip this step if you haven't installed it yet, and record the results in the "Statistics" section ocr_engine_unavailable"
    ),
}

ENGINE_REGISTRY = "retainpdf_translation.workflow.engines"


def requirement_name(requirement: str) -> str | None:
    """Requires-Dist One line → Package name；Only in a specific extra The return is needed later None。"""
    if re.search(r";\s*.*\bextra\s*==", requirement):
        return None
    match = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)", requirement)
    return match.group(1) if match else None


def top_level_modules(dist: metadata.Distribution) -> list[str]:
    text = dist.read_text("top_level.txt")
    if text:
        return sorted({line.strip() for line in text.splitlines() if line.strip()})
    tops = set()
    for file in dist.files or []:
        parts = file.parts
        if parts and parts[0].endswith((".dist-info", ".egg-info")) or not str(file).endswith(".py"):
            continue
        tops.add(parts[0][:-3] if len(parts) == 1 else parts[0])
    return sorted(tops)


def imported_tops(source: str) -> set[str]:
    tops = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            tops.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            tops.add(node.module.split(".")[0])
    return tops


def main(argv: list[str] | None = None) -> int:
    # Windows The control console for the machine is cp1252，Printing in Chinese will UnicodeEncodeError（2026-11-22 Desktop Python Bundle The first time I ran, I got a red card）。
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--members", required=True, help="Comma-separated work area package names")
    args = parser.parse_args(argv)
    members = [name.strip() for name in args.members.split(",") if name.strip()]
    problems: list[str] = []

    dists: dict[str, metadata.Distribution] = {}
    for name in members:
        try:
            dists[name] = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            problems.append(f"Not installed：{name}")
    for name, dist in dists.items():
        for requirement in dist.requires or []:
            dep = requirement_name(requirement)
            if not dep:
                continue
            try:
                metadata.distribution(dep)
            except metadata.PackageNotFoundError:
                problems.append(f"{name} The required dependencies are not installed：{dep}")

    local_tops = {top for dist in dists.values() for top in top_level_modules(dist)}
    module_count = 0
    for top in sorted(local_tops):
        try:
            package = importlib.import_module(top)
        except BaseException as exc:  # noqa: BLE001
            problems.append(f"import {top} Failure：{type(exc).__name__}: {exc}")
            continue
        if not hasattr(package, "__path__"):
            module_count += 1
            continue
        failed_walk: list[str] = []
        for info in pkgutil.walk_packages(package.__path__, prefix=f"{top}.", onerror=failed_walk.append):
            if ".tests" in info.name or info.name.endswith(".__main__"):
                continue
            module_count += 1
            try:
                importlib.import_module(info.name)
            except BaseException as exc:  # noqa: BLE001
                problems.append(f"import {info.name} Failure：{type(exc).__name__}: {exc}")
        problems.extend(f"Iterate {name} Failure" for name in failed_walk)

    engine_refs = 0
    try:
        engines = importlib.import_module(ENGINE_REGISTRY)
        registry = getattr(engines, "ENGINES", None) or {}
        names = list(registry) if isinstance(registry, dict) else []
        if not names:
            problems.append(f"{ENGINE_REGISTRY} I couldn't find it inside ENGINES Registration Form")
        for name in names:
            spec = engines.engine_spec(name)
            for field, ref in vars(spec).items():
                if isinstance(ref, str) and ":" in ref:
                    engine_refs += 1
                    try:
                        engines.load(ref)
                    except BaseException as exc:  # noqa: BLE001
                        problems.append(f"Translation Engine {name}.{field} = {ref} Failed to load：{type(exc).__name__}: {exc}")
    except BaseException as exc:  # noqa: BLE001
        problems.append(f"Translation engine registration failed：{type(exc).__name__}: {exc}\n{traceback.format_exc()}")

    stdlib = set(sys.stdlib_module_names) | {"__future__"}
    third_party: dict[str, str] = {}
    for name, dist in dists.items():
        for file in dist.files or []:
            if not str(file).endswith(".py") or "/tests/" in f"/{file}":
                continue
            try:
                source = file.read_text(encoding="utf-8")
                tops = imported_tops(source)
            except Exception:  # noqa: BLE001
                continue
            for top in tops - stdlib - local_tops:
                third_party.setdefault(top, f"{name}:{file}")
    for top, where in sorted(third_party.items()):
        if top in OPTIONAL_IMPORTS:
            continue
        if importlib.util.find_spec(top) is None:
            problems.append(f"The third-party library is not installed：{top}（{where} Used）")

    print(
        f"desktop python check: {len(dists)}/{len(members)} One workstation package，{module_count} A module，"
        f"{engine_refs} Translation engine entry，Third-party libraries {sorted(third_party)}"
    )
    if problems:
        print(f"desktop_python_check=failed（{len(problems)} Location）")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print("desktop_python_check=ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
