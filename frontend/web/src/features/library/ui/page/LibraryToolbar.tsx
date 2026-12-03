// 书架工具栏(照搬 PDF_MD_lib 的 LibraryCollectionContextBar):左侧上下文标签 +
// 数量;右侧批量开关、筛选、排序下拉、网格/列表切换。按钮、下拉、切换都是 @retainpdf/ui 的 sm 尺寸，一样高。

import type { ReactNode, SVGProps } from "react";
import { Button, SegmentedControl, Select } from "@retainpdf/ui";
import { t } from "@/platform/i18n/index.js";

type LibraryToolbarProps = {
  count: number;
  viewMode: string;
  setViewMode: (mode: string) => void;
  sortMode: string;
  setSortMode: (mode: string) => void;
  filterSlot?: ReactNode;
  batchMode?: boolean;
  onToggleBatchMode?: ((next: boolean) => void) | null;
};

const SORT_OPTIONS = [
  { value: "updated", get label() { return t("library.sort.updated"); } },
  { value: "created", get label() { return t("library.sort.created"); } },
  { value: "opened", get label() { return t("library.sort.opened"); } },
  { value: "title", get label() { return t("library.sort.title"); } },
];

function IconGrid() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" width="14" height="14">
      <rect x="3" y="3" width="7" height="7" rx="1.5" /><rect x="14" y="3" width="7" height="7" rx="1.5" />
      <rect x="3" y="14" width="7" height="7" rx="1.5" /><rect x="14" y="14" width="7" height="7" rx="1.5" />
    </svg>
  );
}
function IconList() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" width="14" height="14" strokeLinecap="round">
      <path d="M8 6h13M8 12h13M8 18h13M3.5 6h.01M3.5 12h.01M3.5 18h.01" />
    </svg>
  );
}
function IconCheckSquare(props: SVGProps<SVGSVGElement>) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" width="14" height="14" strokeLinecap="round" strokeLinejoin="round" {...props}>
      <rect x="3.5" y="3.5" width="17" height="17" rx="3" />
      <path d="m8 12 2.5 2.5L16 9" />
    </svg>
  );
}

const VIEW_OPTIONS = [
  { value: "grid", label: <IconGrid />, get props() { return { "aria-label": t("library.view.grid_aria"), title: t("library.view.grid") }; } },
  { value: "list", label: <IconList />, get props() { return { "aria-label": t("library.view.list_aria"), title: t("library.view.list") }; } },
] as const;

export function LibraryToolbar({
  count, viewMode, setViewMode, sortMode, setSortMode, filterSlot = null,
  batchMode = false, onToggleBatchMode = null,
}: LibraryToolbarProps) {
  return (
    <div className="mb-4 border-b border-border/10 pb-3">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="library-toolbar-heading flex min-w-0 items-baseline gap-2">
          <span className="library-toolbar-title">{t("library.all_books")}</span>
          {/* 装饰位钩子：标题旁的印章（装饰包 ornaments.library-title） */}
          <span className="theme-ornament" data-ornament="library-title" aria-hidden="true" />
          {Number.isFinite(count) ? (
            <span className="library-toolbar-count">{count}</span>
          ) : null}
        </div>

        <div className="flex flex-wrap items-center gap-2 sm:justify-end">
          {onToggleBatchMode ? (
            <Button
              variant="secondary" size="sm"
              title={t("library.batch.toggle_aria")} aria-label={t("library.batch.toggle_aria")} aria-pressed={batchMode}
              onClick={() => onToggleBatchMode(!batchMode)}
            ><IconCheckSquare className="opacity-70" />{t("library.batch.toggle")}</Button>
          ) : null}

          {filterSlot}

          <Select size="sm" value={sortMode} onChange={(e) => setSortMode(e.target.value)} aria-label={t("library.sort.label")}>
            {SORT_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </Select>

          <div className="hidden h-5 w-px bg-border/15 sm:block" aria-hidden />

          <SegmentedControl
            size="sm"
            label={t("library.view.label")}
            value={viewMode === "list" ? "list" : "grid"}
            onChange={setViewMode}
            options={VIEW_OPTIONS}
          />
        </div>
      </div>
    </div>
  );
}
