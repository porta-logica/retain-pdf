import { t } from "@/platform/i18n/index.js";
// 后端 stage-actions 的 disabled_reason 是英文（给日志和接口调用方看的），书籍详情里要说中文。
// 认得的逐条对照；认不得的说「暂时不可用」，原文留在 title 里，排查时仍能看到。

const KNOWN_REASONS: Array<[RegExp, string]> = [
  [/queued or running/i, t("book_detail.job_resume_model.the_job_is_still_running")],
  [/renders translations owned by another job/i, t("book_detail.stage_disabled_reason.this_translation_belongs_to_an")],
  [/to retry translation/i, t("book_detail.stage_disabled_reason.missing_the_original_pdf_or")],
  [/to retry render/i, t("book_detail.stage_disabled_reason.missing_the_original_text_pdf")],
  [/upload_id or source_url/i, t("book_detail.stage_disabled_reason.the_original_text_that_was")],
  [/source PDF is not available/i, t("book_detail.stage_disabled_reason.the_original_pdf_is_missing")],
  [/receipt-preserving recovery|legacy retry is disabled/i, t("book_detail.stage_disabled_reason.this_translation_model_does_not")],
];

function hasCjk(text: string): boolean {
  return /[一-鿿]/.test(text);
}

/** 给用户看的中文原因；原文本身已是中文就原样返回。 */
export function stageDisabledReasonText(reason: unknown): string {
  const raw = `${reason ?? ""}`.trim();
  if (!raw) return "";
  if (hasCjk(raw)) return raw;
  const known = KNOWN_REASONS.find(([pattern]) => pattern.test(raw));
  return known ? known[1] : t("book_detail.stage_disabled_reason.temporarily_unavailable");
}
