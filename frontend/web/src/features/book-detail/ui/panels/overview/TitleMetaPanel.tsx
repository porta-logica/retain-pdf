// 概览：标题 / 标签编辑表单。
// 只读的书名 / 作者已经在弹窗标题和左栏展示，这里只在点了「编辑信息」后出现。

import { Button, Field, Input } from "@retainpdf/ui";
import { CloseIcon, DoneIcon } from "@retainpdf/icons";
import { t } from "@/platform/i18n/index.js";

type TitleMetaPanelProps = {
  titleText: string;
  busy?: string;
  onCancelEdit: () => void;
  onSave: () => void;
  onTitleChange: (value: string) => void;
};

export function TitleMetaPanel({
  titleText,
  busy,
  onCancelEdit,
  onSave,
  onTitleChange,
}: TitleMetaPanelProps) {
  return (
    <div className="space-y-2.5">
      <Field label={t("book_detail.titlemetapanel.title")}>
        <Input
          id="book-detail-title-input"
          type="text"
          value={titleText}
          autoFocus
          onChange={(e) => onTitleChange(e.target.value)}
        />
      </Field>
      <Field label={t("book_detail.titlemetapanel.tags_separated_by_commas_or")}>
        <Input type="text" placeholder={t("book_detail.titlemetapanel.for_example_chemistry_review")} />
      </Field>
      <div className="flex justify-end gap-2">
        <Button variant="secondary" size="sm" disabled={busy === "meta"} onClick={onCancelEdit}>
          <CloseIcon aria-hidden="true" />{t("book_detail.common.cancel")}
        </Button>
        <Button
          id="book-detail-save-btn"
          variant="primary" size="sm"
          disabled={busy === "meta"}
          onClick={onSave}
        >
          <DoneIcon aria-hidden="true" />
          {busy === "meta" ? t("book_detail.titlemetapanel.saving") : t("book_detail.savetermsglossarydialog.save")}
        </Button>
      </div>
    </div>
  );
}
