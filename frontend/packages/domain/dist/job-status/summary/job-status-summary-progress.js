import { looksLikeProviderPercentProgress, } from "./job-status-summary-helpers.js";
import { stageKeyOf, stageSubtypeOf, userStageFor } from "./job-status-summary-stage.js";
import { publicProgressOf, } from "../progress/job-stage-progress-adapter.js";
import { dt } from "../../i18n.js";
export function summarizeStageProgressText(payload) {
    const progress = publicProgressOf(payload);
    const stage = userStageFor(payload);
    return progressTextForStageProgress({
        stageKey: stageKeyOf(payload),
        substageKey: stageSubtypeOf(payload),
        stage,
        progress,
    });
}
export function progressTextForStageProgress({ stageKey = "", substageKey = "", stage = null, progress = {}, } = {}) {
    const current = progress.current;
    const total = progress.total;
    if (current === null || total === null || total <= 0) {
        return "";
    }
    const subtype = substageKey;
    const stageInfo = stage || { key: stageKey };
    const progressUnit = progress.unit || "";
    if (progressUnit === "percent") {
        return current > 0 ? dt("domain.progress.percent", `进度 ${current}%`, { current: current }) : dt("domain.status.running", "处理中");
    }
    if (stageInfo.key === "render" && subtype === "render_compile") {
        return current >= total ? dt("domain.progress.render_done", "渲染完成") : dt("domain.substage.render_compile_detail", "正在编译 PDF");
    }
    if (stageInfo.key === "render" && subtype === "render_prewarm") {
        return dt("domain.progress.prewarm", `预热 ${current}/${total}`, { current: current, total: total });
    }
    if (stageInfo.key === "render" && subtype === "refining") {
        // 这里拿不到 refine_phase（挑错/修改），细分文案由状态卡的 compositeRenderRefineProgress 给。
        return total > 1 ? dt("domain.progress.refine_count", `精修 ${current}/${total}`, { current: current, total: total }) : dt("domain.progress.refine", "精修译文");
    }
    if (stageInfo.key === "render" && subtype === "render_prepare") {
        return dt("domain.progress.prepare", `准备 ${current}/${total}`, { current: current, total: total });
    }
    if (progressUnit === "page") {
        if (stageInfo.key === "ocr" && current <= 0) {
            return dt("domain.progress.ocr_pages", `OCR 处理中，共 ${total} 页`, { total: total });
        }
        if (stageInfo.key === "render" && current <= 0) {
            return dt("domain.progress.rendering_pages", `正在渲染，共 ${total} 页`, { total: total });
        }
        if (stageInfo.key === "render" && current >= total) {
            return dt("domain.progress.render_done_pages", `渲染完成，共 ${total} 页`, { total: total });
        }
        return dt("domain.progress.page", `第 ${current}/${total} 页`, { current: current, total: total });
    }
    if (progressUnit === "batch") {
        return dt("domain.progress.batch", `第 ${current}/${total} 批`, { current: current, total: total });
    }
    if (progressUnit === "block") {
        return dt("domain.progress.blocks", `已翻译 ${current}/${total} 块`, { current: current, total: total });
    }
    if (progressUnit === "step") {
        if (stageInfo.key === "render") {
            return dt("domain.progress.prepare", `准备 ${current}/${total}`, { current: current, total: total });
        }
        return dt("domain.progress.count", `进度 ${current}/${total}`, { current: current, total: total });
    }
    if (subtype === "continuation_review" || subtype === "page_policies") {
        return dt("domain.progress.page", `第 ${current}/${total} 页`, { current: current, total: total });
    }
    if (subtype === "domain_inference" || subtype === "translation_prepare") {
        return dt("domain.progress.count", `进度 ${current}/${total}`, { current: current, total: total });
    }
    if (stageInfo.key === "translate") {
        return dt("domain.progress.batch", `第 ${current}/${total} 批`, { current: current, total: total });
    }
    if (stageInfo.key === "ocr") {
        if (looksLikeProviderPercentProgress(current, total)) {
            return current > 0 ? `OCR ${current}%` : dt("domain.progress.ocr_running", "OCR 处理中");
        }
        return dt("domain.progress.page", `第 ${current}/${total} 页`, { current: current, total: total });
    }
    if (stageInfo.key === "render") {
        return dt("domain.progress.page", `第 ${current}/${total} 页`, { current: current, total: total });
    }
    return dt("domain.progress.count", `进度 ${current}/${total}`, { current: current, total: total });
}
