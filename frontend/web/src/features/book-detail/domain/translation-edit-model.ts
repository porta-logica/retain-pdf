import { t } from "@/platform/i18n/index.js";
// 「改这段译文」的纯逻辑：从条目里取可编辑的文字、解读「重翻」的结果、把校验问题说成人话。
// 接口：GET / PATCH /jobs/:id/translations/:item_id、POST …/replay（契约 translation-revisions.v1）。

type Row = Record<string, unknown>;

function text(value: unknown): string {
  return typeof value === "string" ? value : "";
}

/**
 * 编辑框里放什么：PATCH 要的是和条目 protected_translated_text 同一种写法（公式在 direct_typst 模式下写成 $…$），
 * 所以优先拿它；老条目没有就用 translated_text。
 */
export function editableTranslation(item: Row | null | undefined): { source: string; translated: string } {
  return {
    source: text(item?.source_text) || text(item?.unit_source_text),
    translated: text(item?.protected_translated_text) || text(item?.translated_text),
  };
}

export type ReplayOutcome =
  | { kind: "candidate"; text: string }
  | { kind: "keep_origin" }
  | { kind: "failed"; message: string };

/** 「重翻这一段」的结果：有新译文就填进编辑框；模型判断保留原文、或者没翻出来，都不动编辑框。 */
export function replayOutcome(view: { candidate?: { translated_text?: string; decision?: string } | null; payload?: Row } | null | undefined): ReplayOutcome {
  const candidate = view?.candidate;
  if (candidate?.decision === "keep_origin") return { kind: "keep_origin" };
  if (candidate && text(candidate.translated_text).trim()) return { kind: "candidate", text: text(candidate.translated_text) };
  const replayError = (view?.payload?.replay_error || null) as Row | null;
  const detail = text(replayError?.message);
  return { kind: "failed", message: detail ? t("book_detail.translation_edit_model.the_model_did_not_provide", { v0: detail }) : t("book_detail.translation_edit_model.no_new_translation") };
}

const ISSUE_LABELS: Record<string, string> = {
  empty_translation: t("book_detail.translation_edit_model.the_translation_is_empty"),
  math_delimiter_unbalanced: t("book_detail.translation_edit_model.the_symbols_or_parentheses_in"),
  unexpected_placeholder: t("book_detail.translation_edit_model.there_are_placeholders_that_are"),
  placeholder_inventory_mismatch: t("book_detail.translation_edit_model.the_placeholders_formulas_citations_do"),
  english_residue: t("book_detail.translation_edit_model.there_are_still_some_english"),
  mixed_english_residue: t("book_detail.translation_edit_model.a_mix_of_chinese_and"),
  protocol_shell_output: t("book_detail.translation_edit_model.the_format_markers_were_mixed"),
  truncated_translation: t("book_detail.translation_edit_model.translation_is_like_being_truncated"),
  context_bleed: t("book_detail.translation_edit_model.the_content_has_been_mixed"),
  formula_commands_dropped: t("book_detail.translation_edit_model.the_commands_in_the_formula"),
  glossary_term_missing: t("book_detail.translation_edit_model.it_does_not_use_the"),
};

/** 校验问题说成一句人话：认识的类型给中文，后面跟后端的原话（可能是英文，但往往更具体）。 */
export function issueText(issue: { kind?: string; message?: string; severity?: string } | null | undefined): string {
  const label = ISSUE_LABELS[`${issue?.kind || ""}`] || `${issue?.kind || t("book_detail.translation_edit_model.issue")}`;
  const message = `${issue?.message || ""}`.trim();
  return message && message !== label ? `${label}（${message}）` : label;
}
