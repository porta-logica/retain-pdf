/** 把后端那份失败简报翻成「用户该做什么」。
 *
 * # 为什么需要这一层
 *
 * 后端给的是分类代号（provider / timeout / translation / render / internal）和一句
 * 通用 summary。真实数据里那句 summary 常常是「任务失败，但暂未识别出明确根因」——
 * 对用户没有任何信息量，而旁边的 `failure_category=provider` + `provider=mineru`
 * 其实已经说清了「上游的问题，重试大概率能过」。
 *
 * 所以这里不直接把后端文案摆上去，而是按分类给出**该怎么办**。
 *
 * # 真实分布（15 本书 61 个任务里的 17 次失败）
 *
 *     provider / ocr          6   MinerU 解析失败，错误里自己写着 try again later
 *     translation             4   导出闸拦住（后来已修）
 *     timeout / ocr           3   上传超时
 *     render                  2
 *     internal                2   SQLite 锁冲突
 *
 * 17/17 都是 retryable。
 */

import type { JobFailureBrief } from "@/platform/contracts/library-payloads.js";
import type { JobFailureFacts } from "./job-failure-detail.js";
import { t } from "@/platform/i18n/index.js";

export type FailureAdvice = {
  /** 一行标题：说清是谁的问题。 */
  title: string;
  /** 该怎么办。后端 suggestion 质量参差，这里按分类给确定的说法。 */
  action: string;
  /** 重试大概率有用吗 —— 决定重试按钮是主按钮还是次按钮。 */
  retryLikelyHelps: boolean;
  /** 要先去设置里改（换 Key）才能修好：卡片上给一个直达「设置 → 接口」的按钮，值是按钮上的字。 */
  settingsAction?: string;
};

/** 键必须覆盖 Python 侧 `_failure_category_for` 发得出的全部取值。
 *
 * 取值不是我们这边定的 —— 产生方是
 * `backend/pipeline/retainpdf_pipeline/foundation/shared/structured_errors.py`。
 * 第一版这里只写了 5 个，而产生方发 9 个，于是「API Key 错了」会被说成
 * 「可以先重试一次」，用户照着点必然再失败一次。
 *
 * `job-failure-categories.test.mjs` 从产生方抽取值对账，不是循环这里的键 ——
 * 循环自己实现了的那几个，等于只证明了「我写了的我写了」。
 */
const BY_CATEGORY: Record<string, FailureAdvice> = {
  provider: {
    title: t("book_detail.job_failure_model.the_upstream_services_were_unable"),
    action: t("book_detail.job_failure_model.most_of_the_time_the"),
    retryLikelyHelps: true,
  },
  timeout: {
    title: t("book_detail.job_failure_model.waiting_for_upstream_timeout"),
    action: t("book_detail.job_failure_model.this_usually_happens_when_the"),
    retryLikelyHelps: true,
  },
  translation: {
    title: t("book_detail.job_failure_model.translation_interrupted"),
    action: t("book_detail.job_failure_model.the_previously_translated_portions_have"),
    retryLikelyHelps: true,
  },
  render: {
    title: t("book_detail.job_failure_model.failed_to_generate_the_final"),
    action: t("book_detail.job_failure_model.the_translation_is_still_there"),
    retryLikelyHelps: true,
  },
  internal: {
    title: t("book_detail.job_failure_model.internal_error_on_this_device"),
    action: t("book_detail.job_failure_model.usually_a_brief_conflict_from"),
    retryLikelyHelps: true,
  },

  // 下面五类是补的。它们的共同点是：**重试不解决问题**，所以不能把用户往重试上引。
  auth: {
    title: t("book_detail.job_failure_model.a_credential_was_rejected"),
    action: t("book_detail.job_failure_model.the_upstream_service_does_not"),
    retryLikelyHelps: false,
    settingsAction: t("book_detail.job_failure_model.go_to_settings_to_change"),
  },
  // 上游 HTTP 402（余额不足、欠费）。OCR 和翻译都可能。能不能从翻译接着跑看后端的 resume_from，
  // 状态行的主按钮照它显示，这里不写死「从翻译继续」。
  billing: {
    title: t("book_detail.job_failure_model.insufficient_balance_in_the_upstream"),
    action: t("book_detail.job_failure_model.if_the_balance_is_insufficient"),
    retryLikelyHelps: false,
    settingsAction: t("book_detail.job_failure_model.go_to_settings"),
  },
  input: {
    title: t("book_detail.job_failure_model.this_document_itself_has_a"),
    action: t("book_detail.job_failure_model.if_the_source_file_cannot"),
    retryLikelyHelps: false,
  },
  rate_limit: {
    title: t("book_detail.job_failure_model.the_upstream_flow_has_been"),
    action: t("book_detail.job_failure_model.the_request_is_too_frequent"),
    retryLikelyHelps: true,
  },
  network: {
    title: t("book_detail.job_failure_model.cannot_reach_the_upstream_service"),
    action: t("book_detail.job_failure_model.check_that_this_computer_is"),
    retryLikelyHelps: true,
  },
  // 2026-11-23 后端加的：内存不够、路径太长、没有权限、软件运行环境坏了（out_of_memory、path_too_long、
  // local_permission_denied、runtime_environment_broken）。都是这台电脑上的事，原样重试没用。
  environment: {
    title: t("book_detail.job_failure_model.there_s_a_problem_with"),
    action: t("book_detail.job_failure_model.not_enough_memory_a_file"),
    retryLikelyHelps: false,
  },
  normalization: {
    title: t("book_detail.job_failure_model.failed_while_normalizing_the_ocr"),
    action: t("book_detail.job_failure_model.the_structure_of_the_ocr"),
    retryLikelyHelps: false,
  },
};

/** 分类说得太粗的几个失败码，单独给说法；查不到再按分类。
 * 2026-11-24 后端在列表的失败简报里加了 failure_code（feat/failure-brief-code）：
 * 这两个的分类都是 auth，按分类会说成「换 Key」，可换 Key 修不好。 */
const BY_CODE: Record<string, FailureAdvice> = {
  upstream_model_unavailable: {
    title: t("book_detail.job_failure_model.translation_model_unavailable"),
    action: t("book_detail.job_failure_model.if_the_model_name_is"),
    retryLikelyHelps: false,
    settingsAction: t("book_detail.job_failure_model.go_to_the_settings_to"),
  },
  upstream_region_unsupported: {
    title: t("book_detail.job_failure_model.provider_does_not_support_the"),
    action: t("book_detail.job_failure_model.the_provider_does_not_provide"),
    retryLikelyHelps: false,
    settingsAction: t("book_detail.job_failure_model.go_to_settings_to_change_2"),
  },
};

const FALLBACK: FailureAdvice = {
  title: t("book_detail.job_failure_model.job_failure"),
  action: t("book_detail.job_failure_model.you_can_try_again_using"),
  retryLikelyHelps: true,
};

export function failureAdvice(failure?: JobFailureBrief | null): FailureAdvice {
  if (!failure) return FALLBACK;
  const byCode = BY_CODE[`${failure.failure_code || ""}`.trim()];
  if (byCode) return byCode;
  const base = BY_CATEGORY[`${failure.category || ""}`.trim().toLowerCase()] ?? FALLBACK;
  // 后端说不可重试时，不管分类怎么写都不能怂恿用户去点重试。
  // 但分类本来就是「重试没用、该先做别的」（换 Key、换文件、换解析方式）时，它那句说法就是答案，
  // 不能盖成「请复制诊断信息」：Key 被拒（auth_failed）后端一律标不可重试，盖掉以后用户就不知道该去换 Key 了。
  if (!failure.retryable) {
    if (!base.retryLikelyHelps && base !== FALLBACK) return base;
    return { ...base, retryLikelyHelps: false, action: t("book_detail.job_failure_model.this_failure_cannot_be_resolved") };
  }
  return base;
}

/** 卡片上那行副标题：谁、哪一段。 */
export function failureSubtitle(failure?: JobFailureBrief | null): string {
  if (!failure) return "";
  const stage = { ocr: "OCR", translation: t("book_detail.job_failure_model.translate"), render: t("book_detail.job_failure_model.rendering") }[`${failure.stage || ""}`.trim()]
    ?? failure.stage;
  const raw = `${failure.upstream?.provider || failure.provider || ""}`.trim();
  // 「OCR · ocr」「翻译 · translation」不提供信息，去掉；厂商编号换成用户在设置里看到的名字。
  const provider = raw === "ocr" || raw === "translation" ? "" : PROVIDER_LABELS[raw] ?? raw;
  return provider ? `${stage} · ${provider}` : `${stage}`;
}

/** 厂商编号（错误码目录的 vendor id）→ 设置里显示的名字；认不出的原样返回。 */
export function providerLabel(id: string): string {
  return PROVIDER_LABELS[id] ?? id;
}

/** 失败里的厂商编号（错误码目录的 vendor id）→ 设置里显示的名字。 */
const PROVIDER_LABELS: Readonly<Record<string, string>> = Object.freeze({
  paddle: "PaddleOCR",
  mineru: "MinerU",
  glm_ocr: "GLM-OCR",
  local: t("book_detail.job_failure_model.this_device_features_ocr_optical"),
  openai: "OpenAI",
  anthropic: "Anthropic",
  deepseek: "DeepSeek",
  zhipu: t("book_detail.job_failure_model.zhipu"),
  qwen: "Qwen",
  opencode: "OpenCode Go",
  custom: t("book_detail.job_failure_model.custom_endpoint"),
});

/** 复制给排查用的那段文本。
 *
 * 刻意是纯文本而不是 JSON：用户是粘进聊天框发给我的，JSON 在那里会被折行糊成一团。
 * 也刻意**不含**任何路径和 key —— 诊断信息会被贴到外面去。
 */
export function failureDiagnosticText(input: {
  failure?: JobFailureBrief | null;
  jobId?: string;
  detail?: string;
  /** 任务详情里的失败码、上游的码和地址、这次用的 OCR 和模型（见 job-failure-detail.ts）。取不到时只用简报。 */
  facts?: JobFailureFacts | null;
  /** 软件版本和运行环境，比如「2026.11.22 · 桌面版 darwin」。 */
  environment?: string;
}): string {
  const { failure, jobId, facts, environment } = input;
  const detail = input.detail || facts?.detail || "";
  const upstream = [
    facts?.provider || failure?.provider,
    facts?.providerCode ? t("book_detail.job_failure_model.code", { v0: facts.providerCode }) : "",
    facts?.upstreamHost,
  ].filter(Boolean).join(" · ");
  const lines = [
    t("book_detail.job_failure_model.job", { v0: jobId || t("book_detail.common.unknown") }),
    environment ? t("book_detail.job_failure_model.version", { v0: environment }) : "",
    facts?.failureCode ? t("book_detail.job_failure_model.failure_code", { v0: facts.failureCode }) : "",
    failure ? t("book_detail.job_failure_model.category", { v0: failure.category, v1: facts?.failedStage || failure.stage }) : "",
    upstream ? t("book_detail.job_failure_model.upstream", { v0: upstream }) : "",
    facts?.ocrProvider ? `OCR: ${facts.ocrProvider}` : "",
    facts?.translationModel || facts?.translationHost
      ? t("book_detail.job_failure_model.translation_model", { v0: [facts?.translationModel, facts?.translationHost].filter(Boolean).join(" @ ") })
      : "",
    failure ? t("book_detail.job_failure_model.retry", { v0: failure.retryable ? t("book_detail.common.yes") : t("book_detail.common.no") }) : "",
    failure?.root_cause ? t("book_detail.job_failure_model.root_cause", { v0: failure.root_cause }) : "",
    facts?.recoveryHint ? t("book_detail.job_failure_model.suggestion", { v0: facts.recoveryHint }) : "",
    detail ? t("book_detail.job_failure_model.nfull_error_n", { v0: detail }) : "",
  ];
  return lines.filter(Boolean).join("\n");
}
