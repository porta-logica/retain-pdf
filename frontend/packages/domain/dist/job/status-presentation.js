import { dt } from "../i18n.js";
const STATUS_ALIASES = {
    queued: "queued",
    pending: "queued",
    running: "running",
    validating: "running",
    succeeded: "succeeded",
    failed: "failed",
    timeout: "failed",
    dead: "failed",
    canceled: "canceled",
    cancelled: "canceled",
};
export const JOB_STATUS_LABELS = Object.freeze({
    get queued() { return dt("domain.status.queued", "排队中"); },
    get running() { return dt("domain.status.running", "处理中"); },
    get succeeded() { return dt("domain.status.succeeded", "已完成"); },
    get failed() { return dt("domain.status.failed", "失败"); },
    get canceled() { return dt("domain.status.canceled", "已取消"); },
});
const JOB_STATUS_TONES = Object.freeze({
    queued: "active",
    running: "active",
    succeeded: "done",
    failed: "failed",
    canceled: "muted",
});
function rawStatus(value) {
    return `${value ?? ""}`.trim().toLowerCase();
}
/** 折回后端的五种状态；没有状态返回 ""，认不出的返回 null。 */
export function normalizeJobStatus(value) {
    const raw = rawStatus(value);
    if (!raw)
        return "";
    return STATUS_ALIASES[raw] ?? null;
}
/** 已结束：成功、失败或取消。只看状态本身，不等完成信号。 */
export function isFinishedJobStatus(value) {
    const status = normalizeJobStatus(value);
    return status === "succeeded" || status === "failed" || status === "canceled";
}
/** 排队或运行中。 */
export function isActiveJobStatus(value) {
    const status = normalizeJobStatus(value);
    return status === "queued" || status === "running";
}
export function jobStatusPresentation(value, { idleLabel = dt("domain.status.idle", "尚未开始"), unknownLabel, succeededIsFinal = true } = {}) {
    const status = normalizeJobStatus(value);
    if (status === "")
        return { key: "", label: idleLabel, tone: "muted" };
    if (status === null) {
        const raw = rawStatus(value);
        return { key: raw, label: unknownLabel ?? `${value ?? ""}`.trim(), tone: "muted" };
    }
    if (status === "succeeded" && !succeededIsFinal) {
        return { key: "running", label: JOB_STATUS_LABELS.running, tone: JOB_STATUS_TONES.running };
    }
    return { key: status, label: JOB_STATUS_LABELS[status], tone: JOB_STATUS_TONES[status] };
}
/** 只要文字时的简写。 */
export function jobStatusLabel(value, options) {
    return jobStatusPresentation(value, options).label;
}
