// 「进度」页 HUD 条和流水线各站小标签要显示的数（纯计算）。
//   HUD 一条：进度环（页数 / 进度 / 停在哪站）、总耗时、模型、这一次任务的 token 和花费；
//   各站小标签（stationChips）：OCR 站页数，翻译站模型标志 + 这一站的 token。各站耗时由流水线自己按分段计时写。
// 用量是这一次任务的（GET /jobs/:id/reports/usage），不是整本书的合计（2026-11-20 改）。
// 精修组（group = "refine"）以前挂在版面站；流水线上没有精修这一站，不挂（顶上的合计里照样算着）。
// 只读传入的真实数据（覆盖接口、分段计时、用量），算不出来的就不出，不编数。
import { modelLogoFor, type BrandLogo } from "@/platform/config/brand-logos.js";
import type { TranslationCoverageView } from "@/platform/api/index.js";
import type { UsageViewModel } from "@/features/usage/index.js";
import { formatTokenCount, formatTokenCountExact } from "@/platform/utils/token-count.js";
import {
  clockText,
  totalElapsedMs,
  formatElapsed,
  type JobTimeline,
  type StationKey,
} from "../../domain/assembly-line-model.js";
import type { ProcessingHeaderTone } from "../panels/processing/ProcessingHeader.jsx";
import { t } from "@/platform/i18n/index.js";

/** 流水线某站下面的一个小标签：图标 + 数（或标志 + 数），整句在悬停里。 */
export type StationChip = { key: string; kind: "pages" | "model" | "tokens"; text: string; title: string; logo?: BrandLogo | null };

export type ProcessingHudModel = {
  gauge: { value: number; tone: ProcessingHeaderTone; text: string; title: string };
  time: { text: string; title: string } | null;
  model: { name: string; logo: BrandLogo | null; agent: boolean; title: string } | null;
  tokens: { text: string; title: string } | null;
  /** 这一次任务估算花了多少钱（「约 ¥3.10」）；在跑时还在涨、或者后端没给，不摆。 */
  cost: { text: string; title: string } | null;
  stationChips: Partial<Record<StationKey, StationChip[]>>;
};

export { clockText };

/** 按模型名认出是哪家，挑它的标志；认不出就不画标志（登记在 platform/config/brand-logos.ts）。 */
export function modelLogo(model: string): BrandLogo | null {
  return modelLogoFor(model);
}

export function processingHudModel({
  tone,
  jobActive,
  runningPercent,
  liveCount,
  stoppedAt,
  stationsDone,
  coverage,
  translationJobId,
  pageCount,
  timeline,
  now,
  usage,
}: {
  tone: ProcessingHeaderTone;
  jobActive: boolean;
  runningPercent: number | null;
  liveCount: string | null;
  stoppedAt: string;
  /** 流水线上做完了几站（文档准备、OCR、翻译、版面，最多 4）。 */
  stationsDone: number;
  coverage: TranslationCoverageView | null | undefined;
  translationJobId: string;
  pageCount?: number;
  timeline: JobTimeline | null | undefined;
  now: number;
  usage: UsageViewModel | null;
}): ProcessingHudModel {
  // 进度环：在跑时跟进度；完成时是翻了几页；停下时是走到了第几站；还没开始是空的。
  const pages = Number(coverage?.page_count || pageCount || 0);
  const translated = Number(coverage?.translated_pages || 0);
  let gauge: ProcessingHudModel["gauge"];
  if (jobActive) {
    const value = runningPercent === null ? 0.04 : runningPercent / 100;
    const text = liveCount || (runningPercent === null ? "…" : `${Math.round(runningPercent)}%`);
    gauge = { value, tone, text, title: t("book_detail.processing_hud_model.progress", { v0: text }) };
  } else if (tone === "failed" || tone === "stopped") {
    gauge = { value: Math.min(1, stationsDone / 4), tone, text: stoppedAt || "—", title: stoppedAt ? t("book_detail.processing_hud_model.parked_at", { v0: stoppedAt }) : t("book_detail.hud.job_stopped") };
  } else if (tone === "done" || tone === "warn") {
    const value = pages ? Math.min(1, translated / pages) || 1 : 1;
    const text = pages ? `${translated || pages}/${pages}` : "✓";
    gauge = { value, tone, text, title: pages ? t("book_detail.translation_coverage.translated_pages", { v0: translated || pages, v1: pages }) : t("book_detail.processingpipelinerail.completed") };
  } else {
    gauge = { value: 0, tone, text: pages ? t("book_detail.bookdetailoverviewtab.page", { v0: pages }) : "—", title: pages ? t("book_detail.pagespecinput.pages", { v0: pages }) : t("book_detail.hud.not_started") };
  }

  // 耗时：总时间；各站分开的用时由流水线自己写在各站下面。
  const total = totalElapsedMs(timeline, { now, jobActive });
  const time = total === null ? null : { text: clockText(total), title: t(jobActive ? "book_detail.hud.running_for" : "book_detail.hud.total_time", { v0: formatElapsed(total) }) };

  // 模型：这次任务用的；覆盖接口里还没有这次的就用最近一次翻完的。
  const job = coverage?.jobs.find((item) => item.job_id === translationJobId && item.model)
    || coverage?.jobs.find((item) => item.status === "succeeded" && item.model);
  const model = job?.model
    ? { name: job.model, logo: modelLogo(job.model), agent: job.engine === "agent", title: t("book_detail.processing_hud_model.model", { v0: job.engine === "agent" ? t("book_detail.hud.translation_agent_prefix") : "", v1: job.model }) }
    : null;

  // token：这一次任务用了多少；在跑时数还在涨，不摆。
  const totalMetric = usage && !usage.empty ? usage.metrics.find((metric) => metric.key === "total") : null;
  const tokens = totalMetric && !jobActive
    ? { text: totalMetric.value, title: t("book_detail.processing_hud_model.this_job_used_tokens_and", { v0: totalMetric.exact, v1: totalMetric.note }) }
    : null;
  const cost = usage?.cost && !jobActive ? { text: usage.cost.text, title: t("book_detail.processing_hud_model.this_job", { v0: usage.cost.title }) } : null;

  // 各站小标签。用量按环节分组：翻译和译前准备归翻译站；精修没有自己的站，不挂；助手不归哪一站。
  const stationChips: Partial<Record<StationKey, StationChip[]>> = {};
  const push = (key: StationKey, chip: StationChip) => { (stationChips[key] ||= []).push(chip); };
  // OCR 站的页数：这次只做了几页（指定了页码）时写「2/10」，不然写全书页数。
  const currentJob = coverage?.jobs.find((item) => item.job_id === translationJobId);
  const ocrPages = currentJob?.pages?.length || 0;
  if (pages && !jobActive) {
    push("ocr", ocrPages && ocrPages < pages
      ? { key: "pages", kind: "pages", text: `${ocrPages}/${pages}`, title: t("book_detail.hud.ocr_pages", { v0: ocrPages, v1: pages }) }
      : { key: "pages", kind: "pages", text: `${pages}`, title: t("book_detail.pagespecinput.pages", { v0: pages }) });
  }
  if (model) push("translate", { key: "model", kind: "model", text: model.name, title: model.title, logo: model.logo });
  const groupTokens = (keys: string[]) => (usage?.stageGroups || []).filter((group) => keys.includes(group.key));
  if (!jobActive) {
    const translateGroups = groupTokens(["translation", "preparation"]);
    if (translateGroups.length) {
      const sum = translateGroups.reduce((acc, group) => acc + group.total, 0);
      push("translate", {
        key: "tokens",
        kind: "tokens",
        text: formatTokenCount(sum),
        title: t("book_detail.hud.translate_tokens", { v0: formatTokenCountExact(sum), v1: translateGroups.map((group) => `${group.label} ${group.value}`).join(t("book_detail.common.list_separator")) }),
      });
    }
  }

  return { gauge, time, model, tokens, cost, stationChips };
}
