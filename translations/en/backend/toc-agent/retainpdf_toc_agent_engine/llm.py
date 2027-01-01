"""Table of Contents agent Model invocation：Shared translation ``request_chat_content``（The same set of retries, agreement,Rust Actuator Switch）.

- Each request should establish a stable unit range（``toc_translate`` + Message hash），Rust Even in the Executor pattern, it is possible to send；
- Request tag ``toc-translate``（Request for context ``toc-translate-context``，Screenshot of the table of contents page），All usage records should be recorded ``toc_translation`` Stage；
- For each run, this group of Key Affected by upstream 401/402/403 Refuse，No more sending.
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
from retainpdf_toc_agent.contract import ChatResult

REQUEST_LABEL = "toc-translate"
# Understand the context（R2）The request：Is the prefix for the tag: toc-translate，Continue to record usage in the existing ledger, under the "Translation" category
CONTEXT_REQUEST_LABEL = "toc-translate-context"
# Symbol Table Explanation（2026-11-29）：The prefix for the tag is also toc-translate，Continue to record usage in the existing ledger, under the "Translation" category
SYMBOL_REQUEST_LABEL = "toc-translate-symbols"
_LABELS = {"toc_context": CONTEXT_REQUEST_LABEL, "symbol_translate": SYMBOL_REQUEST_LABEL}
REQUEST_TIMEOUT_SECS = 180
REQUEST_MAX_ATTEMPTS = 2


def toc_chat_fn(
    *,
    model: str,
    base_url: str,
    api_key: str,
    protocol: str = "",
    thinking: str = "",
    diagnostics: TranslationRunDiagnostics | None = None,
):
    """Real model invocation.api_key Only within the closure.``diagnostics`` For the same run（Key The faulty latch is on top）.

    Record the connections based on the depth of thought and the stage of the agreement（``model_wire.register_stage_connections``，Entry point for the translation phase: Read spec Post-registration）：
    I will not share this here ``protocol`` Time ``request_chat_content`` According to the registration；Bypass the stage entrance directly（Testing script）I need to pass it on myself ``protocol``."""
    run_diagnostics = diagnostics or TranslationRunDiagnostics(
        provider_family="toc",
        model=model,
        base_url=base_url,
        configured_workers=1,
        configured_batch_size=0,
        configured_classify_batch_size=0,
    )

    def _call(messages: list[dict[str, str]], *, purpose: str, response_format: dict | None = None) -> ChatResult:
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


__all__ = ["CONTEXT_REQUEST_LABEL", "REQUEST_LABEL", "SYMBOL_REQUEST_LABEL", "toc_chat_fn"]
