import { useCallback, useState } from "react";
import {
  BundleIcon,
  CompareIcon,
  LoadingIcon,
  MarkdownIcon,
  SettingsIcon,
  SourceIcon,
  TranslatedIcon,
  WordIcon,
} from "@retainpdf/icons";

import { Button, IconButton } from "@retainpdf/ui";
import {
  Dialog,
  DialogBody,
  DialogCloseButton,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogShell,
  DialogTitle,
} from "@retainpdf/ui";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@retainpdf/ui";
import {
  selectArtifactQuickDownloads,
  type ArtifactCenterItem,
  type ArtifactCenterSection,
  type ArtifactQuickDownloadId,
} from "../../domain/artifact-center-model.js";
import {
  readWordExportDpi,
  withWordExportDpi,
  writeWordExportDpi,
  WORD_EXPORT_DPI_OPTIONS,
} from "../../domain/word-export-settings.js";
import { t } from "@/platform/i18n/index.js";

const DOWNLOADS = [
  { id: "source", label: t("book_detail.artifact_center_sections.original_pdf"), short: t("book_detail.artifactquickdownloads.original"), Icon: SourceIcon },
  { id: "markdown", label: "Markdown", short: "MD", Icon: MarkdownIcon },
  { id: "translated", label: t("book_detail.artifactquickdownloads.translate_pdf"), short: t("book_detail.artifactquickdownloads.translation"), Icon: TranslatedIcon },
  { id: "comparison", label: t("book_detail.artifact_classification.compare_with_pdf"), short: t("book_detail.artifactquickdownloads.comparison"), Icon: CompareIcon },
  { id: "word", label: t("book_detail.artifact_classification.word_layout_draft"), short: "Word", Icon: WordIcon },
] satisfies Array<{
  id: ArtifactQuickDownloadId;
  label: string;
  /** 图标下面的两三个字：光有图标看不出哪个是哪个。 */
  short: string;
  Icon: typeof SourceIcon;
}>;

export function ArtifactQuickDownloads({
  sections,
  loading,
  downloadingId,
  onDownload,
  onDownloadMarkdown,
}: {
  sections: ArtifactCenterSection[];
  loading: boolean;
  downloadingId: string;
  onDownload: (item: ArtifactCenterItem) => void;
  /** Markdown 那一颗：打 zip（原文、译文、双语 + 图片）；第二个参数是拿哪个任务的块来拼。不给就照旧下产物。 */
  onDownloadMarkdown?: (item: ArtifactCenterItem, readingJobId: string) => void;
}) {
  const items = selectArtifactQuickDownloads(sections);
  const [settingsOpen, setSettingsOpen] = useState(false);
  // 记住上次选的清晰度。读不到（隐私模式、禁用站点数据）时 readWordExportDpi 自己
  // 退回默认值，这里不需要再兜一层。
  const [dpi, setDpi] = useState(readWordExportDpi);

  const chooseDpi = useCallback((value: number) => {
    setDpi(value);
    writeWordExportDpi(value);
  }, []);

  const download = useCallback((id: ArtifactQuickDownloadId, item: ArtifactCenterItem) => {
    // Word 排版稿是**按请求现生成**的，清晰度得跟着这一次的地址走；Markdown 在浏览器里打包；
    // 其余三个是已经躺在磁盘上的产物，原样下载。
    if (id === "markdown" && onDownloadMarkdown) {
      // Markdown 产物（ocr.zip）挂在 OCR 子任务（<任务>-ocr）上，那里的块没有译文：拿译文 PDF 那个任务
      // （阅读页打开的同一个）的块来拼；没翻译过才用 Markdown 自己的任务。
      onDownloadMarkdown(item, items.translated?.jobId || item.jobId);
      return;
    }
    onDownload(id === "word" ? { ...item, url: withWordExportDpi(item.url, dpi) } : item);
  }, [dpi, onDownload, onDownloadMarkdown, items.translated?.jobId]);

  return (
    <section className="book-detail-quick-downloads" aria-label={t("book_detail.artifactquickdownloads.commonly_used_file_downloads")}>
      <header>
        <BundleIcon aria-hidden="true" />
        <span>{t("book_detail.artifactquickdownloads.file_download")}</span>
        {loading ? <LoadingIcon className="book-detail-quick-downloads-loader" aria-label={t("book_detail.artifactquickdownloads.reading_artifact")} /> : null}
        <IconButton
          id="book-detail-download-settings-btn"
          size="sm"
          label={t("book_detail.artifactquickdownloads.export_settings")}
          className="book-detail-quick-downloads-settings"
          onClick={() => setSettingsOpen(true)}
        >
          <SettingsIcon aria-hidden="true" />
        </IconButton>
      </header>
      <TooltipProvider delayDuration={220}>
        <div className="book-detail-quick-download-grid">
          {DOWNLOADS.map(({ id, label, short, Icon }) => {
            const item = items[id];
            const downloading = Boolean(item && downloadingId === item.id);
            const unavailableLabel = loading ? t("book_detail.artifactquickdownloads.reading", { v0: label }) : t("book_detail.artifactquickdownloads.not_yet_generated", { v0: label });
            return (
              <Tooltip key={id}>
                <TooltipTrigger asChild>
                  <span className="book-detail-quick-download-trigger">
                    <button
                      id={`book-detail-download-${id}-btn`}
                      type="button"
                      className="book-detail-quick-download-btn"
                      disabled={!item || Boolean(downloadingId)}
                      data-available={item ? "true" : "false"}
                      aria-label={item ? t("book_detail.artifactquickdownloads.download", { v0: label }) : unavailableLabel}
                      aria-busy={downloading || undefined}
                      onClick={() => item && download(id, item)}
                    >
                      {downloading
                        ? <LoadingIcon className="is-spinning" aria-hidden="true" />
                        : <Icon aria-hidden="true" />}
                      <span className="book-detail-quick-download-label" aria-hidden="true">{short}</span>
                    </button>
                  </span>
                </TooltipTrigger>
                <TooltipContent side="top" sideOffset={7}>
                  {item ? t("book_detail.artifactquickdownloads.download", { v0: label }) : unavailableLabel}
                </TooltipContent>
              </Tooltip>
            );
          })}
        </div>
      </TooltipProvider>

      {/*
        书籍详情本身就是一个对话框，这个必须是 nested——少了它没有独立的浮层层级，
        内容会直接铺在详情页上（标题被挤成竖排，选项飘在正文里）。
        DialogShell / DialogBody 也不能省，面板的底色、留白和圆角都挂在它们身上。
      */}
      <Dialog open={settingsOpen} onOpenChange={setSettingsOpen}>
        <DialogContent
          id="book-detail-export-settings-dialog"
          level="nested"
          showCloseButton={false}
          size="compact"
        >
          <DialogShell>
            <DialogHeader>
              <DialogTitle>{t("book_detail.artifactquickdownloads.export_settings")}</DialogTitle>
              <DialogCloseButton />
            </DialogHeader>
            <DialogBody>
              <DialogDescription>
                {t("book_detail.artifactquickdownloads.the_layout_process_uses_the")}
                {t("book_detail.artifactquickdownloads.the_clarity_only_affects_the")}
              </DialogDescription>
              <div className="book-detail-export-settings" role="radiogroup" aria-label={t("book_detail.artifactquickdownloads.background_image_clarity")}>
                {WORD_EXPORT_DPI_OPTIONS.map((option) => (
                  <button
                    key={option.value}
                    id={`book-detail-export-dpi-${option.value}`}
                    type="button"
                    role="radio"
                    aria-checked={dpi === option.value}
                    className="book-detail-export-settings-option"
                    onClick={() => chooseDpi(option.value)}
                  >
                    <strong>{option.label}</strong>
                    <span>{option.hint}</span>
                  </button>
                ))}
              </div>
            </DialogBody>
            <DialogFooter>
              <DialogClose asChild>
                <Button variant="primary">{t("book_detail.assembly_line_model.completed")}</Button>
              </DialogClose>
            </DialogFooter>
          </DialogShell>
        </DialogContent>
      </Dialog>
    </section>
  );
}
