// 「质量」页签里各个明细列表：都从通用取数接口（GET /jobs/:id/data/:dataset）读，不再走 quality-items。
// 每条带阅读页的块编号（reader_item_id，四位），点一下打开阅读页跳到那一块。
import { fetchJobData } from "@/platform/api/index.js";
import { API_PREFIX } from "@/platform/config/api-constants.js";
import type { QualityListKind } from "../domain/quality-model.js";
import { t } from "@/platform/i18n/index.js";

export type QualityListItem = {
  key: string;
  /** 译文条目编号（三位，p001-b002），改这段译文用；没有就不能改。 */
  itemId: string;
  /** 阅读页跳转用的块编号（四位）。 */
  readerItemId: string;
  page: number;
  title: string;
  /** 第二行：改前改后、尝试过什么等，可以没有。 */
  detail?: string;
};

export type QualityList = { total: number; items: QualityListItem[] };

export type LoadQualityList = (jobId: string, kind: QualityListKind) => Promise<QualityList>;

type Row = Record<string, unknown>;
type FetchJobData = typeof fetchJobData;

export const QUALITY_LIST_LIMIT = 50;
// 排版：缩到不到 75% 才算「缩得太小」（和质量摘要的阈值一致）。
const SMALL_SCALE = 0.75;

const LAYOUT_REASON = { overflow: t("book_detail.quality_list_loader.overflow"), small: t("book_detail.quality_list_loader.the_font_size_is_too") } as const;

function text(value: unknown): string {
  return `${value ?? ""}`.trim();
}

function num(value: unknown): number {
  const n = Number(value);
  return Number.isFinite(n) ? n : 0;
}

function clip(value: unknown, max = 60): string {
  const s = text(value).replace(/\s+/g, " ");
  return s.length > max ? `${s.slice(0, max)}…` : s;
}

// 修订原因的前缀（refine[terminology,omission] …）翻成中文，后面的说明原样保留。
const REASON_CATEGORY_LABELS: Record<string, string> = {
  terminology: t("book_detail.quality_model.terminology"),
  mistranslation: t("book_detail.quality_list_loader.misinterpretation"),
  omission: t("book_detail.quality_model.omission_mistranslation"),
  addition: t("book_detail.quality_list_loader.multiple_translations"),
  number_unit: t("book_detail.quality_list_loader.numbers_and_units"),
  reference: t("book_detail.quality_list_loader.reference_number"),
  punctuation: t("book_detail.quality_model.punctuation"),
  style: t("book_detail.quality_list_loader.writing_style"),
  fluency: t("book_detail.quality_list_loader.smooth_and_fluent"),
  formatting: t("book_detail.quality_list_loader.format"),
};

export function revisionReasonText(reason: unknown): string {
  const raw = text(reason);
  const match = /^\w+\[([\w_,\s]+)\]\s*/.exec(raw);
  if (!match) return raw;
  const labels = match[1].split(",").map((key) => key.trim()).filter(Boolean)
    .map((key) => REASON_CATEGORY_LABELS[key] || key);
  const rest = raw.slice(match[0].length).trim();
  return `${labels.join("、")}${rest ? `：${rest}` : ""}`;
}

function percent(ratio: number): string {
  return `${Math.round(ratio * 100)}%`;
}

function base(row: Row, index: number, prefix: string) {
  return {
    key: `${prefix}-${text(row.id || row.revision_id || row.reader_item_id || row.item_id) || index}-${index}`,
    readerItemId: text(row.reader_item_id || row.item_id),
    itemId: text(row.item_id),
    page: num(row.page),
  };
}

function rowsOf(view: { rows?: Row[] | null } | null | undefined): Row[] {
  return Array.isArray(view?.rows) ? view!.rows! : [];
}

export function createQualityListLoader(fetchData: FetchJobData = fetchJobData): LoadQualityList {
  const get = (jobId: string, dataset: string, query: Parameters<FetchJobData>[3]) =>
    fetchData(jobId, API_PREFIX, dataset, query);

  return async (jobId, kind) => {
    if (kind === "qa") {
      const view = await get(jobId, "qa_violations", { filters: { severity: ["critical", "major"] }, sort: "page", limit: QUALITY_LIST_LIMIT });
      return {
        total: view.total,
        items: rowsOf(view).map((row, i) => ({ ...base(row, i, "qa"), title: text(row.message) || text(row.type) })),
      };
    }
    if (kind === "revisions") {
      const view = await get(jobId, "revisions", { filters: { source: "refine" }, sort: "-ts", limit: QUALITY_LIST_LIMIT });
      return {
        total: view.total,
        items: rowsOf(view).map((row, i) => ({
          ...base(row, i, "rev"),
          title: revisionReasonText(row.reason) || t("book_detail.quality_list_loader.proofreading_and_editing"),
          detail: t("book_detail.quality_list_loader.before_nafter", { v0: clip(row.previous_text), v1: clip(row.new_text) }),
        })),
      };
    }
    if (kind === "escalated") {
      const view = await get(jobId, "escalated", { sort: "page", limit: QUALITY_LIST_LIMIT });
      return {
        total: view.total,
        items: rowsOf(view).map((row, i) => {
          const categories = Array.isArray(row.categories) ? row.categories.map(text).filter(Boolean) : [];
          const attempts = Array.isArray(row.attempts) ? row.attempts.map(text).filter(Boolean) : [];
          return {
            ...base(row, i, "esc"),
            title: `${text(row.reason) || t("book_detail.quality_list_loader.left_to_confirm")}${categories.length ? t("book_detail.quality_list_loader.categories", { v0: categories.join(t("book_detail.common.list_separator")) }) : ""}`,
            ...(attempts.length ? { detail: t("book_detail.quality_list_loader.tried", { v0: attempts.join("；") }) } : {}),
          };
        }),
      };
    }
    if (kind === "untranslated") {
      const view = await get(jobId, "translation_items", { filters: { final_status: "failed" }, sort: "page", limit: QUALITY_LIST_LIMIT });
      return {
        total: view.total,
        items: rowsOf(view).map((row, i) => ({ ...base(row, i, "fail"), title: t("book_detail.quality_list_loader.translation_failed"), detail: t("book_detail.quality_list_loader.original", { v0: clip(row.source_text) }) })),
      };
    }
    // layout：溢出的全拿；缩得太小的没有现成筛选字段，按缩放比例从小到大取一页再挑。
    const [overflowView, smallestView] = await Promise.all([
      get(jobId, "layout_blocks", { filters: { overflow: true }, sort: "page", limit: QUALITY_LIST_LIMIT }),
      get(jobId, "layout_blocks", { sort: "scale", limit: QUALITY_LIST_LIMIT }),
    ]);
    const overflow = rowsOf(overflowView).map((row, i) => ({
      ...base(row, i, "of"),
      title: LAYOUT_REASON.overflow,
      detail: t("book_detail.quality_list_loader.exceeding_pt_font_size_pt", { v0: num(row.overflow_pt).toFixed(1), v1: num(row.final_font_size) }),
    }));
    const small = rowsOf(smallestView)
      .filter((row) => row.overflow !== true && num(row.scale) > 0 && num(row.scale) < SMALL_SCALE)
      .map((row, i) => ({
        ...base(row, i, "sm"),
        title: t("book_detail.quality_list_loader.zoom_to", { v0: LAYOUT_REASON.small, v1: percent(num(row.scale)) }),
        detail: t("book_detail.quality_list_loader.font_size_pt", { v0: num(row.final_font_size) }),
      }));
    const items = [...overflow, ...small].sort((a, b) => a.page - b.page);
    return { total: overflowView.total + small.length, items };
  };
}
