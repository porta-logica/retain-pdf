"""Table agent Model invocation：Shared translation ``request_chat_content``（The same set of retries, agreement,Rust Actuator Switch）.

- Each request should establish a stable unit range（``table_translate`` + Message hash），Rust Even in the Executor pattern, it is possible to send；
- Request tag ``table-translate``（Structured request ``table-translate-structure``，Screenshot of the original table），All usage records should be recorded ``table_translation`` Stage；
- For each run, this group of Key Affected by upstream 401/402/403 Refuse，The next table will stop directly（Instead of hitting each one individually）.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

from retainpdf_translation.artifacts.aggregator import TranslationRunDiagnostics
from retainpdf_translation.artifacts.aggregator import thread_translation_run_diagnostics_scope
from retainpdf_translation.llm.shared.executor_context import unit_scope
from retainpdf_translation.llm.shared.provider_runtime import request_chat_content
from retainpdf_translation.llm.shared.upstream_resilience import raise_if_credential_rejected
from retainpdf_table_agent.contract import ChatResult

REQUEST_LABEL = "table-translate"
# Define structure（G4）The request：Is the prefix for the tag: table-translate，Continue using the existing inventory records in the table
STRUCTURE_REQUEST_LABEL = "table-translate-structure"
_LABELS = {"table_structure": STRUCTURE_REQUEST_LABEL}
REQUEST_TIMEOUT_SECS = 180
REQUEST_MAX_ATTEMPTS = 2


def table_chat_fn(
    *,
    model: str,
    base_url: str,
    api_key: str,
    protocol: str = "",
    thinking: str = "",
    diagnostics: TranslationRunDiagnostics | None = None,
):
    """Real model invocation.api_key Only within the closure.``diagnostics`` For the same run（Key The faulty latch is on top）."""
    run_diagnostics = diagnostics or TranslationRunDiagnostics(
        provider_family="table",
        model=model,
        base_url=base_url,
        configured_workers=1,
        configured_batch_size=0,
        configured_classify_batch_size=0,
    )

    def _call(messages: list[dict[str, Any]], *, purpose: str, response_format: dict | None = None) -> ChatResult:
        raise_if_credential_rejected(run_diagnostics, base_url=base_url, api_key=api_key, model=model)
        digest = hashlib.sha256(json.dumps([purpose, messages], ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
        before = _usage(run_diagnostics)
        with thread_translation_run_diagnostics_scope(run_diagnostics), unit_scope(purpose, [digest]):
            content = request_chat_content(
                messages,
                api_key=api_key,
                model=model,
                base_url=base_url,
                temperature=0.0,
                response_format=response_format,
                timeout=REQUEST_TIMEOUT_SECS,
                request_label=_LABELS.get(purpose, REQUEST_LABEL),
                max_attempts=REQUEST_MAX_ATTEMPTS,
                protocol=protocol or None,
                thinking=thinking or None,
            )
        after = _usage(run_diagnostics)
        usage = {key: after.get(key, 0) - before.get(key, 0) for key in after if isinstance(after.get(key), int)}
        return ChatResult(content=content, usage=usage if usage.get("total_tokens") else None)

    return _call


def _usage(diagnostics: TranslationRunDiagnostics) -> dict[str, Any]:
    return dict(diagnostics.build_summary().get("token_usage") or {})


__all__ = ["REQUEST_LABEL", "STRUCTURE_REQUEST_LABEL", "table_chat_fn"]
