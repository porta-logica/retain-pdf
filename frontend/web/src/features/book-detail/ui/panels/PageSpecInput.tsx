/** 混合页码输入：`1-5, 8, 12-14`。翻译和 OCR 两处共用。
 *
 * 原来是起、止两个数字框，只能表达连续区间。改成单个文本框，是因为「只翻某几页」
 * 常常不连续 —— 摘要 + 第 3 章 + 附录里的某张表。
 *
 * **实时预览**是这个组件存在的主要理由：混合格式不是人人都熟，敲的时候就看到
 * 「共 9 页」或者「「5-3」起止颠倒了，应写成 3-5」，比提交之后才报错好得多。
 * 解析和提交用的是同一个 `parsePageSelection`，所以预览说的就是会提交的。
 */
import { useMemo } from "react";
import { Input } from "@retainpdf/ui";

import { parsePageSelection } from "../../domain/page-selection.js";
import { t } from "@/platform/i18n/index.js";

export type PageSpecInputProps = {
  value: string;
  pageCount?: number | null;
  onChange: (value: string) => void;
  /** 给不同位置的输入框各自的 aria 标签，屏幕阅读器分得清是翻译还是 OCR。 */
  label?: string;
  id?: string;
};

export function PageSpecInput({ value, pageCount, onChange, label = t("book_detail.pagespecinput.page_number"), id }: PageSpecInputProps) {
  const preview = useMemo(
    () => (pageCount ? parsePageSelection(value, pageCount) : null),
    [value, pageCount],
  );
  return (
    <div className="flex flex-col gap-1">
      <div className="flex items-center gap-2">
        <Input
          id={id}
          size="sm"
          type="text"
          inputMode="numeric"
          value={value}
          aria-label={label}
          aria-invalid={preview ? !preview.ok : undefined}
          placeholder={t("book_detail.pagespecinput.see_pages_1_5_8")}
          onChange={(event) => onChange(event.target.value)}
          className="w-44"
          data-page-spec-input="true"
        />
        <span className="text-(length:--ui-text-xs) text-muted-foreground/70">{t("book_detail.page_spec.of_pages", { v0: pageCount || "?" })}</span>
      </div>
      {preview ? (
        <span
          className={preview.ok ? "text-(length:--ui-text-xs) text-muted-foreground" : "text-(length:--ui-text-xs) text-destructive"}
          data-page-spec-preview={preview.ok ? "ok" : "error"}
          role={preview.ok ? undefined : "alert"}
        >
          {preview.ok ? t("book_detail.pagespecinput.pages", { v0: preview.pages.length }) : preview.error}
        </span>
      ) : null}
    </div>
  );
}
