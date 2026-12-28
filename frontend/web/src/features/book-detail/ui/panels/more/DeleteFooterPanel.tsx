// 概览底部危险操作区：删除按钮 + 删除确认（ConfirmDialog 二次确认）。
// 错误提示由概览信息区统一展示（阅读状态 / 合集 / 删除共用一个 error）。

import { useState } from "react";
import { Button, ConfirmDialog } from "@retainpdf/ui";
import { DeleteIcon } from "@retainpdf/icons";
import { t } from "@/platform/i18n/index.js";

type DeleteFooterPanelProps = {
  busy?: string | boolean;
  onDelete: () => void;
  /** 确认框展示的书名 */
  title?: string;
};

export function DeleteFooterPanel({
  busy,
  onDelete,
  title = "",
}: DeleteFooterPanelProps) {
  const [confirmOpen, setConfirmOpen] = useState(false);
  const bookName = `${title || ""}`.trim();
  return (
    <>
      <div className="book-detail-delete-panel">
        <Button
          id="book-detail-delete-btn"
          variant="danger"
          size="sm"
          disabled={Boolean(busy)}
          onClick={() => setConfirmOpen(true)}
        >
          <DeleteIcon aria-hidden="true" />
          {t("book_detail.deletefooterpanel.delete_this_book")}
        </Button>
        <ConfirmDialog
          id="book-detail-delete-confirm"
          title={t("book_detail.deletefooterpanel.delete_books")}
          description={bookName ? t("book_detail.deletefooterpanel.are_you_sure_you_want_2", { v0: bookName }) : t("book_detail.deletefooterpanel.are_you_sure_you_want")}
          confirmLabel={t("book_detail.deletefooterpanel.delete")}
          tone="danger"
          level="nested"
          open={confirmOpen}
          pending={busy === "delete"}
          onOpenChange={(next) => { if (!next) setConfirmOpen(false); }}
          onConfirm={() => { setConfirmOpen(false); onDelete(); }}
        />
      </div>
    </>
  );
}
