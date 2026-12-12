// 「译文质量」卡：把 GET /jobs/:id/quality-summary 整理成几条人话。
//
// 取舍（都看过真实数据再定的）：
// - 质检按严重程度说，不报一个吓人的总数：一本 88 页的书 550 处里 465 处是轻微的（大多是
//   「术语第一次出现没加括注」），和真正要看的混在一起会误导。
// - 「没翻译」只把真失败算问题；公式、编号、DOI 这些按原样保留是对的（39 本书 1048 块保留原文，
//   907 块是公式，真失败 3 块）。
// - 排版里「缩了字」是正常的（框装不下就缩），只有溢出和缩得太小才算要看的。
import type { QualitySummaryView } from "@/platform/api/index.js";
import { t } from "@/platform/i18n/index.js";

export type QualityListKind = "layout" | "escalated" | "untranslated" | "qa" | "revisions";

export type QualityListLink = { kind: QualityListKind; label: string };

export type QualityRow = {
  key: string;
  label: string;
  value: string;
  detail: string;
  tone: "ok" | "warn" | "info";
  /** 有明细可看时，每个入口点开按 kind 去通用取数接口拉明细。 */
  lists?: QualityListLink[];
  breakdown?: Array<{ label: string; value: number }>;
};

export type QualityModel = {
  empty: boolean;
  warnings: string[];
  rows: QualityRow[];
  attentionCount: number;
};

const CHECK_LABELS: Record<string, string> = {
  numbers: t("book_detail.quality_model.numbers"),
  references: t("book_detail.quality_model.figures_and_chapter_numbering"),
  placeholders: t("book_detail.quality_model.placeholder"),
  terms: t("book_detail.quality_model.terminology"),
  annotations: t("book_detail.quality_model.glossary_annotations"),
  english_residue: t("book_detail.quality_model.remaining_english_text"),
  omission: t("book_detail.quality_model.omission_mistranslation"),
  punctuation: t("book_detail.quality_model.punctuation"),
  layout_fit: t("book_detail.quality_model.does_not_fit_the_layout"),
};

function n(value: unknown): number {
  const num = Number(value);
  return Number.isFinite(num) && num > 0 ? num : 0;
}

function percent(ratio: number): string {
  return `${Math.round(ratio * 100)}%`;
}

function pages(list: number[], max = 6): string {
  const sorted = [...new Set(list.filter((page) => n(page)))].sort((a, b) => a - b);
  if (!sorted.length) return "";
  const head = sorted.slice(0, max).join("、");
  return sorted.length > max ? t("book_detail.quality_model.page_of", { v0: head, v1: sorted.length }) : t("book_detail.quality_model.page", { v0: head });
}

export function qualityModel(summary: QualitySummaryView | null | undefined): QualityModel {
  if (!summary || (!summary.qa && !summary.layout && !summary.refine && !summary.preparation)) {
    return { empty: true, warnings: [], rows: [], attentionCount: 0 };
  }
  const warnings: string[] = [];
  const prep = summary.preparation;
  if (prep?.problems?.includes("term_base_incomplete") && prep.term_base) {
    const failed = prep.term_base.failed_batch_ids?.length || 0;
    warnings.push(t("book_detail.quality_model.glossary_incomplete_terms_are_included", { v0: prep.term_base.batch_count, v1: failed }));
  }
  if (prep?.problems?.includes("style_guide_fallback")) {
    warnings.push(t("book_detail.quality_model.the_style_guide_for_this"));
  }
  const failed = n(summary.untranslated?.failed);
  if (failed) warnings.push(t("book_detail.quality_model.translation_failed_for_this_section", { v0: failed }));

  const rows: QualityRow[] = [];
  let attentionCount = failed;

  const qa = summary.qa;
  if (qa) {
    const critical = n(qa.by_severity?.critical);
    const major = n(qa.by_severity?.major);
    const minor = n(qa.by_severity?.minor);
    attentionCount += critical + major;
    rows.push({
      key: "qa",
      label: t("book_detail.quality_model.automatic_check"),
      value: critical + major ? t("book_detail.quality_model.to_review", { v0: critical + major }) : t("book_detail.quality_model.there_are_no_questions_to"),
      detail: [critical ? t("book_detail.quality_model.severe", { v0: critical }) : "", major ? t("book_detail.quality_model.generally", { v0: major }) : "", minor ? t("book_detail.quality_model.minor_often_related_to_formatting", { v0: minor }) : ""]
        .filter(Boolean).join(" · "),
      tone: critical + major ? "warn" : "ok",
      breakdown: Object.entries(qa.by_check || {})
        .filter(([, count]) => n(count))
        .sort((a, b) => n(b[1]) - n(a[1]))
        .map(([check, count]) => ({ label: CHECK_LABELS[check] || check, value: n(count) })),
      ...(critical + major ? { lists: [{ kind: "qa" as const, label: t("book_detail.quality_model.it_depends_on_the_problem") }] } : {}),
    });
  }

  const refine = summary.refine;
  if (refine) {
    const before = n(refine.qa_before?.violation_count);
    const after = n(refine.qa_after?.violation_count);
    const escalated = n(refine.escalated_count);
    attentionCount += escalated;
    rows.push({
      key: "refine",
      label: t("book_detail.quality_model.carefully_edited"),
      value: before ? t("book_detail.quality_model.problems_before_after", { v0: before, v1: after }) + (before > after ? t("book_detail.quality_model.reduced_by", { v0: percent((before - after) / before) }) : "") : t("book_detail.quality_model.changed_places", { v0: n(refine.applied) }),
      detail: [t("book_detail.quality_model.adopt", { v0: n(refine.applied) }), t("book_detail.quality_model.not_adopted", { v0: n(refine.rejected) }), n(refine.skipped) ? t("book_detail.quality_model.skip", { v0: n(refine.skipped) }) : "", escalated ? t("book_detail.quality_model.please_confirm", { v0: escalated }) : ""]
        .filter(Boolean).join(" · "),
      tone: escalated ? "warn" : "ok",
      lists: [
        ...(n(refine.applied) ? [{ kind: "revisions" as const, label: t("book_detail.quality_model.see_what_has_been_changed") }] : []),
        ...(escalated ? [{ kind: "escalated" as const, label: t("book_detail.quality_model.please_refer_to_what_has") }] : []),
      ],
    });
  }

  const layout = summary.layout;
  if (layout) {
    const overflow = n(layout.overflow_blocks);
    const small = n(layout.small_blocks);
    const mathFailed = n(layout.math_failed);
    attentionCount += overflow + small + mathFailed;
    const parts = [
      overflow ? t("book_detail.quality_model.buffer_overflow", { v0: overflow, v1: pages(layout.overflow_pages) }) : "",
      small ? t("book_detail.quality_model.the_block_characters_are_too", { v0: small, v1: percent(n(layout.small_scale_threshold) || 0.75) }) : "",
      mathFailed ? t("book_detail.quality_model.formulas_could_not_be_rendered", { v0: mathFailed }) : "",
    ].filter(Boolean);
    rows.push({
      key: "layout",
      label: t("book_detail.quality_model.layout"),
      value: parts.length ? t("book_detail.quality_model.to_review", { v0: overflow + small + mathFailed }) : t("book_detail.quality_model.everything_fits"),
      detail: parts.length
        ? t("book_detail.quality_model.minimum_size_scaling_down_to", { v0: parts.join(" · "), v1: percent(n(layout.min_scale)), v2: n(layout.min_final_font_size) })
        : t("book_detail.quality_model.the_font_size_was_reduced", { v0: n(layout.shrunk_blocks) }),
      tone: parts.length ? "warn" : "ok",
      ...(overflow + small ? { lists: [{ kind: "layout" as const, label: t("book_detail.quality_model.check_the_blocks_that_cannot") }] } : {}),
    });
  }

  const untranslated = summary.untranslated;
  if (untranslated) {
    const kept = n(untranslated.formula) + n(untranslated.model_kept);
    rows.push({
      key: "untranslated",
      label: t("book_detail.quality_model.untranslated"),
      value: failed ? t("book_detail.quality_model.the_block_was_not_flipped", { v0: failed }) : t("book_detail.quality_model.there_is_none"),
      detail: kept ? t("book_detail.quality_model.in_addition_blocks_will_be", { v0: kept }) : "",
      tone: failed ? "warn" : "ok",
      ...(failed ? { lists: [{ kind: "untranslated" as const, label: t("book_detail.quality_model.see_the_pieces_that_haven") }] } : {}),
    });
  }

  return { empty: false, warnings, rows, attentionCount };
}
