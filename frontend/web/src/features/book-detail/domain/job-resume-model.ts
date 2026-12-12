import { t } from "@/platform/i18n/index.js";
// 失败 / 取消后的「从断点继续」：把后端续跑计划（GET /jobs/:id/resume-plan）翻成按钮上的话。
//
// 以前失败卡片上的「重试」接的是「翻译整本」：新建任务、从 OCR 起全部重跑。渲染失败点一下，
// 白花一整本的翻译费用。后端早有续跑计划，说得清从哪一步接着跑、沿用哪些已有结果：
//   - 已有译文 → 从渲染继续，只重新排版，不调用模型；
//   - 只有 OCR → 从翻译继续；有翻译断点时只翻没翻完的部分；
//   - OCR 都没成 / 模型连接不支持 / 有重复计费风险 → 不能续跑，说清原因。
// 这里只做翻译，不发请求（请求在 ui/use-book-detail-resume.ts）。

export type JobResumePlan = {
  can_resume?: boolean;
  job_id?: string;
  from_stage?: string | null;
  reuses_artifacts?: string[] | null;
  reruns_stages?: string[] | null;
  reason?: string | null;
};

export type ResumeDescription = {
  /** 能不能一键续跑。 */
  available: boolean;
  /** 主按钮文字，例如「从渲染继续」。 */
  label: string;
  /** 按钮下面一句：沿用什么、重跑什么、花不花钱。 */
  hint: string;
  /** 不能续跑时的原因（给用户看的中文）。 */
  unavailableReason: string;
};

const STAGE_LABEL: Record<string, string> = {
  ocr: "OCR",
  translate: t("book_detail.job_failure_model.translate"),
  translation: t("book_detail.job_failure_model.translate"),
  render: t("book_detail.job_failure_model.rendering"),
  rendering: t("book_detail.job_failure_model.rendering"),
};

function text(value: unknown): string {
  return `${value ?? ""}`.trim();
}

export function resumeStageLabel(stage: unknown): string {
  return STAGE_LABEL[text(stage).toLowerCase()] || "";
}

function unavailableReasonOf(plan: JobResumePlan): string {
  const reason = text(plan.reason);
  if (!text(plan.from_stage)) {
    return t("book_detail.job_resume_model.the_ocr_process_was_not");
  }
  if (/rust model|execution_connection/i.test(reason)) {
    return t("book_detail.job_resume_model.this_translation_model_does_not");
  }
  if (/recovery is blocked|retry polic/i.test(reason)) {
    return t("book_detail.job_resume_model.if_you_submitted_a_translation");
  }
  if (/queued or running/i.test(reason)) {
    return t("book_detail.job_resume_model.the_job_is_still_running");
  }
  return reason ? t("book_detail.job_resume_model.currently_it_is_not_possible_2", { v0: reason }) : t("book_detail.job_resume_model.currently_it_is_not_possible");
}

export function describeResume(plan: JobResumePlan | null | undefined): ResumeDescription {
  if (!plan) {
    return { available: false, label: "", hint: "", unavailableReason: "" };
  }
  if (!plan.can_resume) {
    return { available: false, label: "", hint: "", unavailableReason: unavailableReasonOf(plan) };
  }
  const stage = text(plan.from_stage).toLowerCase();
  const reuses = new Set((plan.reuses_artifacts || []).map(text));
  if (stage === "render") {
    return {
      available: true,
      label: t("book_detail.job_resume_model.from_rendering_continue"),
      hint: t("book_detail.job_resume_model.use_the_existing_translation_only"),
      unavailableReason: "",
    };
  }
  if (stage === "translate" || stage === "translation") {
    return {
      available: true,
      label: t("book_detail.job_resume_model.please_continue_with_the_translation"),
      hint: reuses.has("translation_checkpoint_json")
        ? t("book_detail.job_resume_model.we_will_reuse_the_ocr")
        : t("book_detail.job_resume_model.using_ocr_the_text_will"),
      unavailableReason: "",
    };
  }
  const label = resumeStageLabel(stage);
  return {
    available: true,
    label: label ? t("book_detail.job_resume_model.continue_from", { v0: label }) : t("book_detail.job_resume_model.resume_from_breakpoint"),
    hint: t("book_detail.job_resume_model.continue_from_where_you_left"),
    unavailableReason: "",
  };
}
