// 产物分组、标签与预览能力判定：把后端 manifest item 映射成人话。
// 仅依赖 types/values，不涉及 URL 解析与 section 组装。

import type { DocumentJobSummary } from "@/platform/contracts/library-payloads.js";
import type { ArtifactCenterGroupId, ArtifactManifestItem } from "./artifact-center-types.js";
import { artifactKey, text, workflowOf } from "./artifact-values.js";
import { t } from "@/platform/i18n/index.js";

export const GROUP_META: Record<ArtifactCenterGroupId, { label: string; description: string }> = {
  source: { label: t("book_detail.artifact_classification.original_file"), description: t("book_detail.artifact_classification.the_pdf_file_saved_during") },
  ocr: { label: t("book_detail.artifact_classification.ocr_and_structured_data"), description: t("book_detail.artifact_classification.identify_the_main_text_markdown") },
  translation: { label: t("book_detail.artifact_classification.translation_and_reading"), description: t("book_detail.artifact_classification.translation_comparison_files_and_job") },
  diagnostics: { label: t("book_detail.artifact_classification.diagnosis_and_report"), description: t("book_detail.artifact_classification.the_actual_processing_report_generated") },
  agent: { label: t("book_detail.artifact_classification.agent_version"), description: t("book_detail.artifact_classification.candidate_files_and_applied_versions") },
};

export function isDiagnosticArtifact(item: ArtifactManifestItem): boolean {
  const key = `${artifactKey(item)} ${text(item.artifact_group)}`;
  return /(diagnostic|report|summary|failure|error|log|trace)/.test(key);
}

// 后端 manifest 的 artifact_group：debug / provider 两组是流水线中间产物和 OCR 供应商的原始返回，
// 只有排查问题时才用得上。
const DEBUG_ARTIFACT_GROUP = /^(debug|provider|typst)$/;
// 老后端不一定给 artifact_group，按键名兜底：事件流、请求日志、断点、渲染配置、OCR 原始数据。
const DEBUG_ARTIFACT_KEY = /(events|journal|checkpoint|render.config|translation.manifest|layout.json|provider|paddle|mineru|typst|pipeline)/;

/** 排查用的文件：文件页不和 PDF / Markdown / 任务包摆在一起，收进「调试文件」。 */
export function isDebugArtifact(item: ArtifactManifestItem): boolean {
  if (DEBUG_ARTIFACT_GROUP.test(text(item.artifact_group).toLowerCase())) return true;
  if (isDiagnosticArtifact(item)) return true;
  // 只看键名不看文件名：译文 PDF 的文件名来自用户的书名，书名里带 events / pipeline 不该被当成调试文件。
  return DEBUG_ARTIFACT_KEY.test(artifactKey(item));
}

export function groupFor(job: DocumentJobSummary, item: ArtifactManifestItem): ArtifactCenterGroupId {
  if (isDiagnosticArtifact(item)) return "diagnostics";
  const workflow = workflowOf(job);
  return workflow === "ocr" ? "ocr" : "translation";
}

export function labelFor(item: ArtifactManifestItem): string {
  const key = `${artifactKey(item)} ${text(item.file_name || item.filename).toLowerCase()}`;
  if (/layout.docx|\.docx$/.test(key)) return t("book_detail.artifact_classification.word_layout_draft");
  if (/side.by.side|comparison|bilingual/.test(key)) return t("book_detail.artifact_classification.compare_with_pdf");
  if (/translated.pdf|output.pdf|result.pdf|^pdf$/.test(key)) return t("book_detail.artifact_classification.translation_pdf");
  // 识别报告的文件名是 document.v1.report.json，必须先于「结构化文档」判断，否则会被 document.v1 吃掉。
  if (/normalization.report|document\.v1\.report/.test(key)) return t("book_detail.artifact_classification.identification_report");
  if (/normalized.document|document\.v1/.test(key)) return t("book_detail.artifact_classification.structured_documents");
  // OCR 服务商的原始返回（/files 里叫 ocr-provider/result.json、raw.zip），要先于「任务包」判断，否则 zip 会被当成完整任务包。
  if (/provider.result|provider.bundle|ocr-provider\//.test(key)) return t("book_detail.artifact_classification.identify_the_raw_data");
  if (/markdown.*bundle|bundle.*markdown/.test(key)) return t("book_detail.artifact_classification.markdown_job_package");
  if (/bundle|archive|zip/.test(key)) return t("book_detail.artifact_classification.complete_job_package");
  if (/translation.manifest/.test(key)) return t("book_detail.artifact_classification.translation_list");
  if (/layout\.json/.test(key)) return t("book_detail.artifact_classification.layout_data");
  if (/events\.json/.test(key)) return t("book_detail.artifact_classification.event_log");
  if (/paddle_result|paddle_raw|mineru_result|mineru_raw/.test(key)) return t("book_detail.artifact_classification.identify_the_raw_data");
  if (/request.journal/.test(key)) return t("book_detail.artifact_classification.translation_request_records");
  if (/translation.checkpoint/.test(key)) return t("book_detail.artifact_classification.translation_breakpoint");
  if (/render.config/.test(key)) return t("book_detail.artifact_classification.rendering_configuration");
  if (/markdown/.test(key)) return "Markdown";
  if (/diagnostic/.test(key)) return t("book_detail.artifact_classification.diagnosis_report");
  if (/report/.test(key)) return t("book_detail.artifact_classification.processing_report");
  if (/summary/.test(key)) return t("book_detail.artifact_classification.processing_summary");
  return text(item.file_name || item.filename) || text(item.artifact_key) || t("book_detail.artifact_classification.job_artifacts");
}

export function kindFor(item: ArtifactManifestItem): string {
  const explicit = text(item.artifact_kind).toUpperCase();
  if (explicit && explicit !== "FILE") return explicit;
  const name = text(item.file_name || item.filename || item.artifact_key);
  const extension = name.match(/\.([a-z0-9]+)$/i)?.[1];
  if (extension) return extension.toUpperCase();
  const contentType = text(item.content_type);
  if (contentType.includes("pdf")) return "PDF";
  if (contentType.includes("json")) return "JSON";
  if (contentType.includes("markdown")) return "MD";
  return explicit || "FILE";
}

export function previewable(item: ArtifactManifestItem): boolean {
  const key = artifactKey(item);
  return /(pdf|markdown|normalized.document)/.test(key);
}
