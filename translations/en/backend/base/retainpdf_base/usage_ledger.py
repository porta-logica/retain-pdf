"""Model tracking log：Each time the model returns, add a line to the task directory，Translation, refinement, editorial department, failure diagnosis,GLM-OCR All identifications are recorded here.

2026-11-19 From the translation package（``retainpdf_translation/llm/shared/usage_ledger.py``，It was forwarded）Sit down：OCR Do not rely on translation packages for driver installation，
Also, keep track of your expenses. Use only the standard library.

Why start a new account?，Not reusable ``translation_diagnostics.json`` / In the report on improvements ``token_usage``：

- The two are snapshots of "this run."，Continue running, retry, and repeated refinement will each have their own, non-overlapping results；The ledger only adds entries，
  How many lines did it take to complete a book, from start to finish, without losing a single one?
- The two files were both corrupted（Refinement）And thinking（All）；Please keep all the information provided by the service providers here.
- Each row includes the stage and model，The grouping can only be done by stage or model when summarizing.

The file path is determined by the executing process based on the environment variables（``RETAIN_USAGE_LEDGER``，Rust Use a unified approach for child processes ``storage_paths::usage_ledger_env``）；
Not given（Run and unit tests directly from the command line）I won't remember it. Writing is a single action ``O_APPEND`` The entire line write，Multi-threading,
Multiple processes appending simultaneously will not cause interleaving.

The cache fields distinguish between "no report" and "report." 0"：``cache_hit`` For ``None`` This indicates that the service provider did not provide cached data this time，
When summarizing, do not treat it as 0 Let's calculate the accuracy rate.
"""
from __future__ import annotations

import json
import os
import time
from typing import Any, Mapping
from urllib.parse import urlparse

LEDGER_ENV = "RETAIN_USAGE_LEDGER"
JOB_ID_ENV = "RETAIN_USAGE_JOB_ID"
SCHEMA_VERSION = 1

# Request tag prefix → In the usage stage. The labels are those chosen by each individual caller（See request_label=...），Here, only the prefix is recognized.
_STAGE_PREFIXES: tuple[tuple[str, str], ...] = (
    ("book: ", "translation"),
    ("repair ", "translation"),
    ("final-untranslated-recovery", "translation"),
    ("mixed-split", "translation"),
    ("garbled-reconstruct", "translation"),
    ("classification page", "classification"),
    ("continuation-review", "continuation_review"),
    ("domain-infer", "domain_context"),
    ("term-prescan", "term_prescan"),
    ("term-review", "term_review"),
    ("style-guide", "style_guide"),
    ("typst-llm-repair", "typst_repair"),
    ("typst-repair", "typst_repair"),
    ("failure-ai-diagnosis", "failure_diagnosis"),
    # Translation Engine agent（retainpdf_translation_agent_engine/agent_flow.py）：Translator, editor；Read through and proofread separately
    ("agent-translate", "translation"),
    ("agent-revise", "translation"),
    ("agent-read", "agent_reader"),
    ("agent-review", "agent_review"),
    # Table agent（backend/table-agent，2026-11-25 Previously, in the standard translation package services/tables）
    ("table-translate", "table_translation"),
    # Table of Contents agent（backend/toc-agent，2026-11-25）：Translation of menu item titles，Run in parallel with the standard translation
    ("toc-translate", "toc_translation"),
    # OCR Recognition（GLM-OCR Press token Billing，2026-11-19 Start tracking）
    ("ocr ", "ocr"),
)


def usage_stage(request_label: str) -> str:
    """Request tag → During the implementation phase. Refinement / The editor's tags are: ``refine-<Role>``，Keep the characters exactly as they are."""
    label = (request_label or "").strip().lower()
    if label.startswith("refine-"):
        role = label[len("refine-"):].split()[0] if label[len("refine-"):].strip() else ""
        return f"refine_{role}" if role else "refine"
    for prefix, stage in _STAGE_PREFIXES:
        if label.startswith(prefix):
            return stage
    return "other" if label else "unspecified"


def _count(source: Any, key: str) -> int | None:
    if not isinstance(source, Mapping):
        return None
    value = source.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return int(value)


def usage_fields(usage: Mapping[str, Any] | None) -> dict[str, Any]:
    """OpenAI Chat Shape usage（Each protocol has been model_wire Replace it with this shape）→ Ledger fields.

    There are two ways to express "cache hit":：DeepSeek Top layer ``prompt_cache_hit_tokens``，OpenAI / DashScope of
    ``prompt_tokens_details.cached_tokens``。 Cache writes only Anthropic Report（``prompt_cache_write_tokens``）。
    """
    if not isinstance(usage, Mapping):
        return {"input": 0, "output": 0, "cache_hit": None, "cache_write": None, "reasoning": None,
                "usage_reported": False}
    cache_hit = _count(usage, "prompt_cache_hit_tokens")
    if cache_hit is None:
        cache_hit = _count(usage.get("prompt_tokens_details"), "cached_tokens")
    return {
        "input": _count(usage, "prompt_tokens") or 0,
        "output": _count(usage, "completion_tokens") or 0,
        "cache_hit": cache_hit,
        "cache_write": _count(usage, "prompt_cache_write_tokens"),
        "reasoning": _count(usage.get("completion_tokens_details"), "reasoning_tokens"),
        "usage_reported": _count(usage, "prompt_tokens") is not None
        or _count(usage, "completion_tokens") is not None,
    }


def _host(base_url: str) -> str:
    try:
        return str(urlparse(str(base_url or "").strip()).hostname or "").lower()
    except ValueError:
        return ""


def build_record(
    *,
    usage: Mapping[str, Any] | None,
    model: str,
    base_url: str,
    protocol: str,
    request_label: str,
    job_id: str = "",
) -> dict[str, Any]:
    return {
        "v": SCHEMA_VERSION,
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "source": "pipeline",
        "job_id": job_id,
        "stage": usage_stage(request_label),
        "model": str(model or "").strip(),
        "host": _host(base_url),
        "protocol": protocol,
        **usage_fields(usage),
    }


def append_record(path: str, record: Mapping[str, Any]) -> None:
    """Write the entire line at once（O_APPEND）。If the transaction fails, it does not mean that the translation will also fail：Swallow OSError，Write a single log line."""
    line = (json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            os.write(fd, line)
        finally:
            os.close(fd)
    except OSError as exc:
        print(f"usage-ledger: append failed: {type(exc).__name__}: {exc}", flush=True)


def record_model_usage(
    usage: Mapping[str, Any] | None,
    *,
    model: str,
    base_url: str,
    protocol: str,
    request_label: str,
) -> None:
    """Call the model once after it returns（Regardless usage Is there）. If no ledger path is specified, do nothing."""
    path = os.environ.get(LEDGER_ENV, "").strip()
    if not path:
        return
    append_record(
        path,
        build_record(
            usage=usage,
            model=model,
            base_url=base_url,
            protocol=protocol,
            request_label=request_label,
            job_id=os.environ.get(JOB_ID_ENV, "").strip(),
        ),
    )


__all__ = [
    "JOB_ID_ENV",
    "LEDGER_ENV",
    "append_record",
    "build_record",
    "record_model_usage",
    "usage_fields",
    "usage_stage",
]
