"""The core relies solely on standard libraries；The prompt, when moved from the translation package, remains unchanged（Version number and cache key remain unchanged，Existing table cache still hits）；
Define structure（G4）The prompts are also attached，Also, please include the changes STRUCTURE_PROMPT_VERSION Let's revise it together（It's present in the cache key）."""
from __future__ import annotations

import ast
import hashlib
import sys
from importlib import resources
from pathlib import Path

import retainpdf_table_agent
from retainpdf_table_agent import PROMPT_VERSION
from retainpdf_table_agent import STRUCTURE_PROMPT_VERSION
from retainpdf_table_agent.prompts import load_prompt

CORE = Path(retainpdf_table_agent.__file__).resolve().parent
# 2026-11-25 Items to include in your moving box table_translate_system.txt of sha256. The new prompt should be included with PROMPT_VERSION Let's revise it together（It's present in the cache key）。
PROMPT_SHA256 = "ec2cfb2499ff1989f997d8f1863f7df5f4aa17f3833917ddcf55d692d7ac92b4"
# 2026-11-25 Suggested prompt structure（table_structure.v1）
STRUCTURE_PROMPT_SHA256 = "3ff086e591b8b572f9856138b49534b8c314bfc6ab5d7aa2be3ef404dc41454b"


def test_core_imports_only_the_standard_library() -> None:
    allowed = set(sys.stdlib_module_names) | {"retainpdf_table_agent", "__future__"}
    offenders = []
    for path in CORE.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                names = [node.module]
            else:
                names = []
            offenders += [f"{path.name}: {name}" for name in names if name.split(".")[0] not in allowed]
    assert offenders == []


def test_prompt_moved_without_changes() -> None:
    raw = resources.files("retainpdf_table_agent.prompts").joinpath("table_translate_system.txt").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == PROMPT_SHA256
    assert PROMPT_VERSION == "table_translate.v1"
    assert load_prompt("table_translate_system.txt") == raw.decode("utf-8").strip()


def test_structure_prompt_is_pinned_with_its_version() -> None:
    raw = resources.files("retainpdf_table_agent.prompts").joinpath("table_structure_system.txt").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == STRUCTURE_PROMPT_SHA256
    assert STRUCTURE_PROMPT_VERSION == "table_structure.v1"
