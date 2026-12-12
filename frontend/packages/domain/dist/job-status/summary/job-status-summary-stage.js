import { canonicalStageOf, hasCanonicalEventContract, } from "../presentation/job-stage-presentation-utils.js";
import { substageDetail, substageLabel, } from "../contract/job-stage-substage-contract.js";
import { stageSubtypeOfPayload, } from "../contract/job-stage-substage-adapter.js";
import { firstNonEmpty } from "./job-status-summary-helpers.js";
import { USER_STAGE_FLOW, USER_STAGE_TOTAL, } from "./job-status-summary-stage-constants.js";
import { isJobTerminal } from "../../job/core.js";
import { JOB_STATUS_LABELS, normalizeJobStatus } from "../../job/status-presentation.js";
import { dt } from "../../i18n.js";
function publicStageKeyOf(payload) {
    const canonicalStage = canonicalStageOf(payload);
    if (canonicalStage) {
        return canonicalStage;
    }
    return "";
}
function stageKeyOf(payload) {
    const publicStageKey = publicStageKeyOf(payload);
    if (publicStageKey) {
        return publicStageKey;
    }
    if (hasCanonicalEventContract(payload)) {
        return "";
    }
    return "";
}
function stageSubtypeOf(payload) {
    return stageSubtypeOfPayload(payload);
}
function stageFlowForKey(stageKey) {
    return USER_STAGE_FLOW.find((stage) => stage.key === stageKey) || null;
}
function normalizedStageText(payload) {
    const stageKey = stageKeyOf(payload);
    const substage = firstNonEmpty(payload.substage, payload.payload?.substage);
    return `${stageKey} ${substage}`.toLowerCase();
}
function detailForPayload(payload, fallback) {
    const subtype = stageSubtypeOf(payload);
    const detail = subtype ? substageDetail(subtype) : "";
    if (detail) {
        return detail;
    }
    return fallback;
}
function successDetailForWorkflow(payload) {
    const workflow = `${payload?.workflow || ""}`.trim().toLowerCase();
    return workflow === "ocr"
        ? dt("domain.summary.ocr_done", "OCR/文档解析已完成")
        : dt("domain.stage.done_detail", "翻译 PDF 已生成");
}
function userStageFor(payload) {
    const stageKey = stageKeyOf(payload);
    // 归一后再比：以前只认美式 canceled，后端偶发的英式 cancelled 会落到「等待中」。
    const status = normalizeJobStatus(payload.status);
    if (status === "succeeded" && isJobTerminal({ ...payload, status })) {
        return {
            key: "done",
            label: dt("domain.stage.done", "完成"),
            detail: successDetailForWorkflow(payload),
            step: USER_STAGE_TOTAL,
            total: USER_STAGE_TOTAL,
        };
    }
    if (status === "failed") {
        return {
            key: "failed",
            label: JOB_STATUS_LABELS.failed,
            detail: dt("domain.summary.failed_see_details", "任务失败，请查看详情"),
            step: null,
            total: USER_STAGE_TOTAL,
        };
    }
    if (status === "canceled") {
        return {
            key: "canceled",
            label: JOB_STATUS_LABELS.canceled,
            detail: dt("domain.summary.canceled_short", "任务已取消"),
            step: null,
            total: USER_STAGE_TOTAL,
        };
    }
    if ((status === "queued"
        || stageKey === "queued")
        && !["ocr", "translate", "render"].includes(stageKey)) {
        return {
            key: "queued",
            label: JOB_STATUS_LABELS.queued,
            detail: detailForPayload(payload, dt("domain.summary.waiting_slot", "等待可用执行槽位")),
            step: null,
            total: USER_STAGE_TOTAL,
        };
    }
    const directStage = stageFlowForKey(stageKey);
    if (directStage) {
        const matchIndex = USER_STAGE_FLOW.findIndex((stage) => stage.key === directStage.key);
        return {
            ...directStage,
            detail: detailForPayload(payload, directStage.detail),
            step: matchIndex + 1,
            total: USER_STAGE_TOTAL,
        };
    }
    if (status === "running") {
        return {
            key: "running",
            label: JOB_STATUS_LABELS.running,
            detail: detailForPayload(payload, dt("domain.summary.processing", "正在处理任务")),
            step: null,
            total: USER_STAGE_TOTAL,
        };
    }
    return {
        key: "idle",
        label: dt("domain.status.waiting", "等待中"),
        detail: dt("domain.summary.waiting_start", "等待任务开始"),
        step: null,
        total: USER_STAGE_TOTAL,
    };
}
function userStageLabel(payload) {
    const stage = userStageFor(payload);
    if (stage.step && stage.total && !isJobTerminal(payload)) {
        const subtype = stageSubtypeOf(payload);
        const subtypeLabel = substageLabel(subtype) || stage.label;
        return dt("domain.progress.step", `第 ${stage.step}/${stage.total} 步 · ${subtypeLabel}`, { step: stage.step, total: stage.total, label: subtypeLabel });
    }
    return stage.label;
}
export { USER_STAGE_FLOW, USER_STAGE_TOTAL, detailForPayload, normalizedStageText, publicStageKeyOf, stageFlowForKey, stageKeyOf, stageSubtypeOf, successDetailForWorkflow, userStageFor, userStageLabel, };
