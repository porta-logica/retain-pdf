// RecentJobsLibrary 的纯派生 helper(从组件抽出,行为不变)。

import type { LibraryCardItem } from "../../domain/types.js";
import { t } from "@/platform/i18n/index.js";

export const VIEW_TEXT = Object.freeze({
  get loadMore() { return t("library.load_more"); },
  get loadMoreLoading() { return t("library.load_more_loading"); },
});

// 客户端排序(只排已加载的这几页;/documents 无 sort 参数,和参考项目一样在前端排)。
export function sortItems(items: LibraryCardItem[], sortMode: string): LibraryCardItem[] {
  const arr = [...items];
  const desc = (key: string) => (a: LibraryCardItem, b: LibraryCardItem) => `${b?.[key] || ""}`.localeCompare(`${a?.[key] || ""}`);
  switch (sortMode) {
    case "created": return arr.sort(desc("added_at"));
    case "opened": return arr.sort(desc("last_opened_at"));
    case "title":
      return arr.sort((a, b) => `${a?.title || a?.display_name || ""}`.localeCompare(`${b?.title || b?.display_name || ""}`, "zh-CN"));
    case "updated":
    default:
      return arr.sort(desc("updated_at"));
  }
}

// 批量选择/选中态统一用的 document_id key(和网格主键一致)。
export function libraryItemDocumentId(item: LibraryCardItem) {
  return `${item.document_id || ""}`.trim();
}
