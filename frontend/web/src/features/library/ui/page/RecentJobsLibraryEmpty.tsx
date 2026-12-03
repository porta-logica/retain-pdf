import { Button } from "@retainpdf/ui";
import { EmptyState } from "@/ui/icons/EmptyState.jsx";
import { t } from "@/platform/i18n/index.js";

type RecentJobsLibraryEmptyProps = {
  mode: string;
  errorMessage?: string;
  emptyMessage?: string;
  onUpload: () => void;
};

// 图书馆空态/加载态/错误态(从 RecentJobsLibrary 抽出,保持同一 DOM 契约)。
export function RecentJobsLibraryEmpty({ mode, errorMessage, emptyMessage, onUpload }: RecentJobsLibraryEmptyProps) {
  return (
    <div id="recent-jobs-empty" className={mode === "list" ? "hidden" : undefined}>
      {mode === "loading" ? (
        <div className="events-empty">{t("library.loading")}</div>
      ) : mode === "error" ? (
        <div className="events-empty">{errorMessage}</div>
      ) : (
        <EmptyState
          instrument="microscope"
          title={emptyMessage || t("library.empty")}
          hint={t("library.empty_hint")}
        >
          <Button variant="primary" size="lg" className="empty-state-action" onClick={onUpload}>
            {t("library.upload_pdf")}
          </Button>
        </EmptyState>
      )}
    </div>
  );
}
