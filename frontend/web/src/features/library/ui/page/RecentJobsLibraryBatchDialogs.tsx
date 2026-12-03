import { ConfirmDialog } from "@retainpdf/ui";
import { t } from "@/platform/i18n/index.js";

type RecentJobsLibraryBatchDialogsProps = {
  pendingDeleteIds: string[] | null;
  batchBusy: boolean;
  onCancelDelete: () => void;
  onConfirmDelete: () => void;
};

// 批量删除的确认弹窗(从 RecentJobsLibrary 抽出,保持同一 id/文案/回调)。
export function RecentJobsLibraryBatchDialogs({
  pendingDeleteIds,
  batchBusy,
  onCancelDelete,
  onConfirmDelete,
}: RecentJobsLibraryBatchDialogsProps) {
  return (
    <>
      <ConfirmDialog
        id="batch-delete-confirm-dialog"
        open={Boolean(pendingDeleteIds)}
        onOpenChange={(nextOpen) => {
          if (!nextOpen) onCancelDelete();
        }}
        title={t("library.batch.delete_title")}
        description={t("library.batch.delete_description", { count: pendingDeleteIds?.length || 0 })}
        confirmLabel={t("library.batch.delete_confirm")}
        pending={batchBusy}
        tone="danger"
        onConfirm={onConfirmDelete}
      />
    </>
  );
}
