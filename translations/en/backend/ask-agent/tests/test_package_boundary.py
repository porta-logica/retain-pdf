"""The core relies solely on standard libraries（Entrance __main__.py Exception：It is the entry point for the cable）；System prompt（The section about reading tools）Fasten，I need to take a look at it."""
from __future__ import annotations

import ast
import hashlib
import sys
from importlib import resources
from pathlib import Path

import retainpdf_ask_agent

CORE = Path(retainpdf_ask_agent.__file__).resolve().parent
# 2026-11-25 Reading："Will include location" should be changed to "Usually includes location" and how to use the preceding and following context when using automatic extraction；Additionally, there's a section on tools used when working with books（First, let's look at the materials，The answer is clearly not in this tool）
# 2026-11-27 Revised translation：Suggested full translation to be placed in: ```Translation Code block（In the "Edit this translation" section, provide the revised translation）
PROMPT_SHA256 = {
    "ask_system.txt": "6739fdde94a2b7663c0299f1bce63cd101a6263c63d4a4e3227f8bd3890c6355",
    "ask_tools.txt": "aad532925970b8cbac372c4ac52885614a3653d68f41d6d70e0fbe2af614515c",
}


def test_core_imports_only_the_standard_library() -> None:
    allowed = set(sys.stdlib_module_names) | {"retainpdf_ask_agent", "__future__"}
    offenders = []
    for path in CORE.rglob("*.py"):
        if path.name == "__main__.py":
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                names = [node.module]
            else:
                names = []
            offenders += [f"{path.name}: {name}" for name in names if name.split(".")[0] not in allowed]
    assert offenders == []


def test_system_prompts_are_pinned() -> None:
    for name, digest in PROMPT_SHA256.items():
        raw = resources.files("retainpdf_ask_agent.prompts").joinpath(name).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == digest, name
