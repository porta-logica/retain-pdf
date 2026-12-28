// 概览信息区「阅读状态」一行：未读 / 在读 / 读完。标签文字由概览的行标题提供。

import { SegmentedControl } from "@retainpdf/ui";
import { BookIcon, ReadDoneIcon, SpreadIcon } from "@retainpdf/icons";
import type { DocumentReadingStatus } from "@/platform/api/index.js";
import { t } from "@/platform/i18n/index.js";

export const READING_STATUSES: ReadonlyArray<{ value: DocumentReadingStatus; label: string }> = [
  { value: "unread", label: t("book_detail.readingstatuspanel.unread") },
  { value: "reading", label: t("book_detail.readingstatuspanel.reading") },
  { value: "done", label: t("book_detail.readingstatuspanel.after_reading") },
];

// 每个选项前面一个小图标：未读合着的书签、在读翻开的书、读完打勾的书。
const READING_ICONS = { unread: BookIcon, reading: SpreadIcon, done: ReadDoneIcon } as const;

const READING_OPTIONS = READING_STATUSES.map((s) => {
  const Icon = READING_ICONS[s.value as keyof typeof READING_ICONS];
  return {
    value: s.value,
    label: <span className="book-detail-reading-option">{Icon ? <Icon aria-hidden="true" /> : null}{s.label}</span>,
    props: { "data-reading-status": s.value },
  };
});

type ReadingStatusPanelProps = {
  value: string;
  busy?: string;
  onChange: (value: DocumentReadingStatus) => void;
};

export function ReadingStatusPanel({ value, busy, onChange }: ReadingStatusPanelProps) {
  return (
    <div className="book-detail-reading-status-panel">
      <SegmentedControl
        size="sm"
        label={t("book_detail.readingstatuspanel.reading_status")}
        value={value as DocumentReadingStatus}
        options={READING_OPTIONS}
        disabled={busy === "reading"}
        onChange={onChange}
      />
    </div>
  );
}
