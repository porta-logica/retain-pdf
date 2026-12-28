// 文件页：按分组列出用得上的文件；排查用的文件和旧任务留下的同类文件收进底部默认折叠的「调试文件」。
// 怎么拆由 domain/artifact-visibility 决定，这里只管摆。
// 下载 / 查看按钮的 id、aria-label 和 li 上的 data-artifact-id 是对外契约，调试区里的行也原样沿用。

import { Button } from "@retainpdf/ui";
import {
  ArchiveIcon,
  BotIcon,
  CaretRightIcon,
  DebugIcon,
  DownloadIcon,
  ExternalIcon,
  JsonIcon,
  MarkdownIcon,
  OcrIcon,
  PageIcon,
  SourceIcon,
  WarnIcon,
  WordIcon,
  ZipIcon,
} from "@retainpdf/icons";

import {
  formatArtifactBytes,
  formatArtifactTime,
  layoutArtifactCenter,
  type ArtifactCenterGroupId,
  type ArtifactCenterItem,
  type ArtifactCenterSection,
} from "../../../domain/artifact-center-model.js";
import { t } from "@/platform/i18n/index.js";

const SECTION_ICONS = {
  source: SourceIcon,
  ocr: OcrIcon,
  translation: ArchiveIcon,
  diagnostics: WarnIcon,
  agent: BotIcon,
} satisfies Record<ArtifactCenterGroupId, typeof SourceIcon>;

/** 按文件类型给图标：一排全是同一个 `{}` 时，PDF 和日志看起来没区别。 */
function iconForKind(kind: string) {
  const normalized = `${kind || ""}`.toUpperCase();
  if (normalized === "PDF") return SourceIcon;
  if (normalized === "MD" || normalized === "MARKDOWN") return MarkdownIcon;
  if (normalized === "ZIP") return ZipIcon;
  if (normalized === "JSON" || normalized === "JSONL") return JsonIcon;
  if (normalized === "DOCX" || normalized === "DOC") return WordIcon;
  return PageIcon;
}

/** 尝试次数只在大于 1 时才有信息量（「第 1 次尝试」等于没说）。 */
function attemptText(attempt: number | null | undefined): string {
  return attempt != null && attempt > 1 ? t("book_detail.artifactcenterview.attempt", { v0: attempt }) : "";
}

function metaParts(item: ArtifactCenterItem, withAttempt: boolean): string[] {
  return [
    item.generatedAt ? formatArtifactTime(item.generatedAt) : "",
    item.sizeBytes != null ? formatArtifactBytes(item.sizeBytes) : "",
    withAttempt ? attemptText(item.attempt) : "",
  ].filter(Boolean);
}

function jobMeta(section: ArtifactCenterSection): string {
  const job = section.jobs[0];
  if (!job) return "";
  const status = job.status === "succeeded"
    ? t("book_detail.processingpipelinerail.completed")
    : job.status === "failed"
      ? t("book_detail.translation_coverage.failure")
      : job.status === "canceled" || job.status === "cancelled"
        ? t("book_detail.translation_coverage.cancelled")
        : job.status;
  return [
    status,
    job.generatedAt ? formatArtifactTime(job.generatedAt) : "",
    attemptText(job.attempt),
  ].filter(Boolean).join(" · ");
}

function ArtifactRow({
  item,
  downloading,
  onPreview,
  onDownload,
  context = "",
  withAttempt = false,
}: {
  item: ArtifactCenterItem;
  downloading: boolean;
  onPreview: (item: ArtifactCenterItem) => void;
  onDownload: (item: ArtifactCenterItem) => void;
  /** 调试区：前面带上分组名 / 「旧版本」，看得出这份文件从哪来。 */
  context?: string;
  withAttempt?: boolean;
}) {
  const meta = metaParts(item, withAttempt);
  const detail = [context, item.filename !== item.label ? item.filename : "", ...meta].filter(Boolean);
  const Icon = iconForKind(item.kind);
  return (
    <li className="book-detail-artifact-item" data-artifact-id={item.id} data-artifact-kind={`${item.kind || ""}`.toLowerCase()}>
      <span className="book-detail-artifact-item-icon" aria-hidden="true">
        <Icon />
      </span>
      <div className="book-detail-artifact-item-copy">
        <div>
          <strong>{item.label}</strong>
          <span>{item.kind}</span>
        </div>
        <p title={item.filename}>
          {detail.join(" · ") || t("book_detail.artifactcenterview.downloadable")}
        </p>
      </div>
      <div className="book-detail-artifact-actions">
        {item.previewable ? (
          <Button
            id={item.group === "source" ? "book-detail-open-source-file-btn" : undefined}
            variant="ghost" size="sm" className="book-detail-artifact-action"
            onClick={() => onPreview(item)}
          >
            <ExternalIcon aria-hidden="true" />
            <small>{t("book_detail.artifactcenterview.view")}</small>
          </Button>
        ) : null}
        <Button
          variant="secondary" size="sm" className="book-detail-artifact-action"
          disabled={downloading}
          aria-label={t("book_detail.artifactquickdownloads.download", { v0: item.label })}
          onClick={() => onDownload(item)}
        >
          <DownloadIcon aria-hidden="true" />
          <small>{downloading ? t("book_detail.artifactcenterview.downloading") : t("book_detail.artifactcenterview.download")}</small>
        </Button>
      </div>
    </li>
  );
}

export function ArtifactCenterView({
  sections,
  loading,
  error,
  downloadingId,
  onOpenSource,
  onOpenJob,
  onDownload,
}: {
  sections: ArtifactCenterSection[];
  loading: boolean;
  error: string;
  downloadingId: string;
  onOpenSource: () => void;
  onOpenJob: (jobId: string) => void;
  onDownload: (item: ArtifactCenterItem) => void;
}) {
  function preview(item: ArtifactCenterItem) {
    if (item.group === "source") onOpenSource();
    else if (item.jobId) onOpenJob(item.jobId);
  }

  const layout = layoutArtifactCenter(sections);

  return (
    <div className="book-detail-artifact-center" data-artifact-center="true">
      {layout.sections.map((section) => {
        const Icon = SECTION_ICONS[section.id];
        const previewJob = section.jobs.find((job) => job.previewable);
        const sectionJobMeta = jobMeta(section);
        return (
          <section key={section.id} className="book-detail-artifact-group" data-artifact-group={section.id}>
            <header className="book-detail-artifact-group-header">
              <span className="book-detail-artifact-group-icon" aria-hidden="true">
                <Icon />
              </span>
              <div className="book-detail-artifact-group-copy">
                <h3>{section.label}</h3>
                <p>{section.description}</p>
                {sectionJobMeta ? <small>{sectionJobMeta}</small> : null}
              </div>
              {previewJob ? (
                <Button
                  id={section.id === "ocr" ? "book-detail-open-ocr-file-btn" : undefined}
                  variant="ghost" size="sm" className="book-detail-artifact-group-open"
                  onClick={() => onOpenJob(previewJob.jobId)}
                >
                  <ExternalIcon aria-hidden="true" />
                  <small>{t("book_detail.artifactcenterview.view")}</small>
                </Button>
              ) : null}
            </header>
            {section.items.length ? (
              <ul className="book-detail-artifact-items">
                {section.items.map((item) => (
                  <ArtifactRow
                    key={item.id}
                    item={item}
                    downloading={downloadingId === item.id}
                    onPreview={preview}
                    onDownload={onDownload}
                  />
                ))}
              </ul>
            ) : (
              <p className="book-detail-artifact-empty">
                {section.mergedIntoTranslation
                  ? t("book_detail.artifactcenterview.the_markdown_and_structured_documents")
                  : layout.debug.length
                    ? t("book_detail.artifactcenterview.this_job_does_not_have")
                    : t("book_detail.artifactcenterview.the_job_has_been_recorded")}
              </p>
            )}
          </section>
        );
      })}
      {layout.debug.length ? (
        <details className="book-detail-artifact-debug" data-artifact-group="debug">
          <summary>
            <CaretRightIcon className="book-detail-artifact-debug-chevron" aria-hidden="true" />
            <DebugIcon aria-hidden="true" />
            <span>{t("book_detail.artifactcenterview.debugging_files")}</span>
            <small>{t("book_detail.artifact_center.debug_files", { v0: layout.debug.length })}</small>
          </summary>
          <ul className="book-detail-artifact-items">
            {layout.debug.map(({ item, sectionLabel, superseded, duplicate }) => (
              <ArtifactRow
                key={item.id}
                item={item}
                downloading={downloadingId === item.id}
                onPreview={preview}
                onDownload={onDownload}
                context={superseded ? t("book_detail.artifactcenterview.older_version", { v0: sectionLabel }) : duplicate ? t("book_detail.artifactcenterview.duplicates_the_content_of_translation", { v0: sectionLabel }) : sectionLabel}
                withAttempt
              />
            ))}
          </ul>
        </details>
      ) : null}
      {loading ? <p className="text-(length:--ui-text-2xs) text-muted-foreground" role="status">{t("book_detail.artifactcenterview.reading_job_artifact")}</p> : null}
      {error ? <p className="text-(length:--ui-text-2xs) text-destructive" role="alert">{error}</p> : null}
    </div>
  );
}
