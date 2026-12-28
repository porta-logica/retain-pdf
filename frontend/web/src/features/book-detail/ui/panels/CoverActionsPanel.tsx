// 左栏：封面 + 文档身份 + 对照/原版主操作 + 阅读状态。
// 元信息摘要（页数/大小/入库/合集）在右栏概览的信息区（BookDetailOverviewTab）；
// 书名 / 作者只在这里展示一次，概览不再重复。

import { Button } from "@retainpdf/ui";
import { BookCardProcessingOverlay } from "@/features/library/index.js";
import { COVER_ICON, CompareIcon, CopyIcon, DoneIcon, LookIcon, NumberIcon, PageIcon, PersonIcon } from "@retainpdf/icons";
import { useState, type ReactNode } from "react";
import { t } from "@/platform/i18n/index.js";

type CoverActionsPanelProps = {
  coverUrl: string | null;
  title?: string | null;
  authors?: string[];
  year?: string | number;
  /** 保留兼容（页数已迁右栏简介） */
  pageCount?: number;
  /** 保留兼容（左栏阅读状态已移除） */
  readingStatus?: string;
  readerAvailable: boolean;
  /** 真实 job 的主阅读动作文案 */
  readerActionLabel?: string;
  documentId: string;
  /** 当前任务 job_id；缺省回退 documentId */
  jobId?: string;
  busy?: string | boolean;
  /** 翻译/重试进行中：封面中央 loading */
  processing?: boolean;
  onCompare: () => void;
  onReadSource: () => void;
  quickDownloadsSlot?: ReactNode;
};

export function CoverActionsPanel({
  coverUrl,
  title = "",
  authors = [],
  year,
  pageCount = 0,
  readingStatus = "unread",
  readerAvailable,
  readerActionLabel = t("book_detail.coveractionspanel.compare_and_read"),
  documentId,
  jobId = "",
  busy,
  processing = false,
  onCompare,
  onReadSource,
  quickDownloadsSlot,
}: CoverActionsPanelProps) {
  const compareReading = readerActionLabel === t("library.card.read_compare") /* the library's label, translated */;
  const authorText = authors.length ? authors.join("、") : t("book_detail.coveractionspanel.unknown_author");
  const displayJobId = `${jobId || documentId || ""}`.trim();
  const [jobIdCopied, setJobIdCopied] = useState(false);
  const handleCopyJobId = async () => {
    if (!displayJobId) return;
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(displayJobId);
      } else {
        const ta = document.createElement("textarea");
        ta.value = displayJobId;
        document.body.appendChild(ta);
        ta.select();
        document.execCommand("copy");
        ta.remove();
      }
      setJobIdCopied(true);
      window.setTimeout(() => setJobIdCopied(false), 1500);
    } catch {
      // 剪贴板不可用时不打断主流程
    }
  };

  return (
    <div className="book-detail-cover-actions sticky top-0 space-y-4">
      <div
        className="book-detail-cover-preview relative mx-auto flex aspect-[3/4] w-full max-w-none items-center justify-center overflow-hidden bg-gradient-to-br from-muted/80 to-muted/30 bg-cover bg-center sm:mx-0"
        style={coverUrl ? { backgroundImage: `url("${coverUrl}")` } : undefined}
        data-cover-processing={processing ? "true" : "false"}
      >
        {coverUrl ? null : (
          <div className="flex flex-col items-center gap-2 text-muted-foreground/60">
            <span className="flex h-12 w-12 items-center justify-center rounded-(--ui-radius-md) bg-paper/80 shadow-(--ui-shadow-sm)">
              <PageIcon {...COVER_ICON} className="size-6" />
            </span>
            <span className="text-xs tracking-wide">{t("book_detail.coveractionspanel.no_cover")}</span>
          </div>
        )}
        {processing ? <BookCardProcessingOverlay /> : null}
      </div>
      <div className="book-detail-cover-identity">
        {/* 书名前不放图标：h3 是 -webkit-box 两行截断，图标会被挤成单独一行，孤零零悬在书名上方。 */}
        <h3 title={title ?? undefined}>{title || t("book_detail.coveractionspanel.untitled_document")}</h3>
        <p title={`${authorText}${year ? ` · ${year}` : ""}`}>
          <PersonIcon aria-hidden="true" />
          <span>{authorText}{year ? ` · ${year}` : ""}</span>
        </p>
        <p title={displayJobId ? t("book_detail.coveractionspanel.job_id", { v0: displayJobId }) : t("book_detail.coveractionspanel.job_id_is_being_read")}>
          <NumberIcon aria-hidden="true" />
          <span>{displayJobId || t("book_detail.coveractionspanel.job_id_is_being_read")}</span>
          {displayJobId ? (
            <button
              id="book-detail-job-id-copy"
              type="button"
              className="ml-auto inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
              onClick={() => void handleCopyJobId()}
              title={jobIdCopied ? t("book_detail.coveractionspanel.copied") : t("book_detail.coveractionspanel.copy_the_job_id")}
              aria-label={jobIdCopied ? t("book_detail.coveractionspanel.copied") : t("book_detail.coveractionspanel.copy_the_job_id")}
            >
              {jobIdCopied
                ? <DoneIcon aria-hidden="true" className="h-3 w-3" />
                : <CopyIcon aria-hidden="true" className="h-3 w-3" />}
            </button>
          ) : null}
        </p>
      </div>
      <div className="book-detail-cover-buttons flex flex-col gap-2.5 pt-1">
        {readerAvailable ? (
          <Button
            id={compareReading ? "book-detail-compare-btn" : "book-detail-ocr-btn"}
            variant="primary" className="w-full"
            disabled={Boolean(busy)}
            onClick={onCompare}
            aria-label={readerActionLabel}
          >
            {compareReading
              ? <CompareIcon />
              : <LookIcon />}
            {readerActionLabel}
          </Button>
        ) : null}
        <Button
          id="book-detail-read-source-btn"
          variant={readerAvailable ? "secondary" : "primary"}
          className="w-full"
          disabled={Boolean(busy) || !documentId}
          onClick={onReadSource}
        >
          <LookIcon />
          {t("book_detail.coveractionspanel.view_the_original_version")}
        </Button>
      </div>
      {quickDownloadsSlot}
    </div>
  );
}
