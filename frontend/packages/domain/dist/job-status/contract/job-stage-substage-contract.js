import { dt } from "../../i18n.js";
const SUBSTAGE_DEFINITIONS = Object.freeze([
    {
        key: "ocr_submitting",
        stageKey: "ocr",
        aliases: ["ocr_submitting"],
        get label() { return dt("domain.substage.ocr_submitting", "启动"); },
        get cardLabel() { return dt("domain.substage.ocr_submitting", "启动"); },
        get detail() { return dt("domain.substage.ocr_submitting_detail", "正在启动 OCR 子任务"); },
        progressRange: [0, 5],
        defaultProgressUnit: "step",
    },
    {
        key: "ocr_upload",
        stageKey: "ocr",
        aliases: ["ocr_upload", "mineru_upload"],
        get label() { return dt("domain.substage.ocr_upload", "上传"); },
        get cardLabel() { return dt("domain.substage.ocr_upload", "上传"); },
        get detail() { return dt("domain.substage.ocr_upload_detail", "正在上传 PDF"); },
        progressRange: [5, 15],
        defaultProgressUnit: "page",
    },
    {
        key: "ocr_processing",
        stageKey: "ocr",
        aliases: ["provider_processing", "mineru_processing", "ocr_processing"],
        get label() { return dt("domain.stage.ocr", "OCR 解析"); },
        get cardLabel() { return dt("domain.stage.ocr", "OCR 解析"); },
        get detail() { return dt("domain.substage.ocr_processing_detail", "正在执行云端 OCR"); },
        progressRange: [15, 85],
        defaultProgressUnit: "page",
    },
    {
        key: "ocr_result_ready",
        stageKey: "ocr",
        aliases: ["ocr_result_ready"],
        get label() { return dt("domain.substage.ocr_result", "结果整理"); },
        get cardLabel() { return dt("domain.substage.ocr_result", "结果整理"); },
        get detail() { return dt("domain.substage.ocr_result_detail", "OCR 结果已就绪"); },
        progressRange: [85, 90],
        defaultProgressUnit: "step",
    },
    {
        key: "normalizing",
        stageKey: "ocr",
        aliases: ["normalizing"],
        get label() { return dt("domain.substage.normalize", "标准化"); },
        get cardLabel() { return dt("domain.substage.normalize", "标准化"); },
        get detail() { return dt("domain.substage.normalize_detail", "正在整理 OCR 结果"); },
        progressRange: [90, 99],
        defaultProgressUnit: "step",
    },
    {
        key: "translation_prepare",
        stageKey: "translate",
        aliases: ["translation_prepare"],
        get label() { return dt("domain.substage.translate_prepare", "翻译准备"); },
        get cardLabel() { return dt("domain.substage.prepare", "准备"); },
        get detail() { return dt("domain.substage.translate_prepare_detail", "正在准备翻译任务"); },
        progressRange: [0, 5],
        defaultProgressUnit: "step",
    },
    {
        key: "domain_inference",
        stageKey: "translate",
        aliases: ["domain_inference"],
        get label() { return dt("domain.substage.domain_inference", "领域判断"); },
        get cardLabel() { return dt("domain.substage.domain_inference_card", "领域"); },
        get detail() { return dt("domain.substage.domain_inference_detail", "正在识别文档领域和术语"); },
        progressRange: [5, 10],
        defaultProgressUnit: "step",
    },
    {
        key: "page_policies",
        stageKey: "translate",
        aliases: ["page_policies", "page_policy"],
        get label() { return dt("domain.substage.page_policy", "页面策略"); },
        get cardLabel() { return dt("domain.substage.page_policy", "页面策略"); },
        get detail() { return dt("domain.substage.page_policy_detail", "正在判断正文与保留排版内容"); },
        progressRange: [18, 28],
        defaultProgressUnit: "page",
    },
    {
        key: "continuation_review",
        stageKey: "translate",
        aliases: ["continuation_review", "cross_page", "cross_column"],
        get label() { return dt("domain.substage.continuation", "跨栏/跨页判断"); },
        get cardLabel() { return dt("domain.substage.continuation_card", "跨栏/跨页"); },
        get detail() { return dt("domain.substage.continuation_detail", "正在判断跨栏/跨页连续段"); },
        progressRange: [10, 18],
        defaultProgressUnit: "page",
    },
    {
        key: "translation_batches",
        stageKey: "translate",
        aliases: ["translation_batches", "translating"],
        get label() { return dt("domain.stage.translate", "翻译"); },
        get cardLabel() { return dt("domain.substage.translate_batches", "翻译批次"); },
        get detail() { return dt("domain.stage.translate_detail", "正在翻译正文内容"); },
        progressRange: [28, 82],
        defaultProgressUnit: "batch",
    },
    {
        key: "translation_tail_retry",
        stageKey: "translate",
        aliases: ["translation_tail_retry", "tail_retry"],
        get label() { return dt("domain.substage.tail_retry", "尾部重试"); },
        get cardLabel() { return dt("domain.substage.tail_retry", "尾部重试"); },
        get detail() { return dt("domain.substage.tail_retry_detail", "正在重试剩余翻译批次"); },
        progressRange: [82, 88],
        defaultProgressUnit: "batch",
    },
    {
        key: "garbled_repair",
        stageKey: "translate",
        aliases: ["garbled_repair"],
        get label() { return dt("domain.substage.garbled_fix", "乱码修复"); },
        get cardLabel() { return dt("domain.substage.garbled_fix", "乱码修复"); },
        get detail() { return dt("domain.substage.garbled_fix_detail", "正在修复乱码候选段"); },
        progressRange: [88, 93],
        defaultProgressUnit: "step",
    },
    {
        key: "agent_repair",
        stageKey: "translate",
        aliases: ["agent_repair"],
        get label() { return dt("domain.substage.result_fix", "结果修复"); },
        get cardLabel() { return dt("domain.substage.result_fix", "结果修复"); },
        get detail() { return dt("domain.substage.result_fix_detail", "正在修复翻译结果"); },
        progressRange: [93, 97],
        defaultProgressUnit: "step",
    },
    {
        key: "final_untranslated_recovery",
        stageKey: "translate",
        aliases: ["final_untranslated_recovery", "untranslated_recovery"],
        get label() { return dt("domain.substage.finalize", "最终收口"); },
        get cardLabel() { return dt("domain.substage.finalize", "最终收口"); },
        get detail() { return dt("domain.substage.finalize_detail", "正在处理未翻译内容"); },
        progressRange: [97, 99],
        defaultProgressUnit: "step",
    },
    {
        // 精修（挑错 + 定点修改）：后端把它放在渲染阶段里、真正渲染之前跑，
        // 进度 stage=rendering、substage=refining、unit=step，payload.refine_phase
        // 为 start/prepare/review/fix/done。
        key: "refining",
        stageKey: "render",
        aliases: ["refining", "refine"],
        get label() { return dt("domain.substage.refine", "精修"); },
        get cardLabel() { return dt("domain.substage.refine", "精修"); },
        get detail() { return dt("domain.substage.refine_detail", "正在精修译文"); },
        // 只有开了精修的任务才有这一步：子步骤条只在真的出现过时显示它，
        // 不因后面的步骤已到达而把它补成「已完成」。
        optional: true,
    },
    {
        key: "render_prepare",
        stageKey: "render",
        aliases: ["render_prepare", "render_preprocess"],
        get label() { return dt("domain.substage.prepare", "准备"); },
        get cardLabel() { return dt("domain.substage.prepare", "准备"); },
        get detail() { return dt("domain.substage.render_prepare_detail", "正在准备渲染资源"); },
    },
    {
        key: "render_prewarm",
        stageKey: "render",
        aliases: ["render_prewarm"],
        get label() { return dt("domain.substage.render_prewarm", "预热"); },
        get cardLabel() { return dt("domain.substage.render_prewarm", "预热"); },
        get detail() { return dt("domain.substage.render_prewarm_detail", "正在预热渲染资源"); },
    },
    {
        key: "render_pages",
        stageKey: "render",
        aliases: ["render_pages", "rendering"],
        get label() { return dt("domain.substage.render_pages", "页面"); },
        get cardLabel() { return dt("domain.substage.render_pages", "页面"); },
        get detail() { return dt("domain.substage.render_pages_detail", "正在生成页面内容"); },
    },
    {
        key: "render_compile",
        stageKey: "render",
        aliases: ["render_compile", "compile"],
        get label() { return dt("domain.substage.render_compile", "编译"); },
        get cardLabel() { return dt("domain.substage.render_compile", "编译"); },
        get detail() { return dt("domain.substage.render_compile_detail", "正在编译 PDF"); },
    },
]);
const SUBSTAGE_BY_KEY = Object.freeze(Object.fromEntries(SUBSTAGE_DEFINITIONS.map((item) => [item.key, item])));
const SUBSTAGE_ALIAS_TO_KEY = Object.freeze(Object.fromEntries(SUBSTAGE_DEFINITIONS.flatMap((item) => [
    [item.key, item.key],
    ...(item.aliases || []).map((alias) => [alias, item.key]),
])));
export function normalizeSubstageKey(value = "") {
    const normalized = `${value || ""}`.trim().toLowerCase();
    return SUBSTAGE_ALIAS_TO_KEY[normalized] || "";
}
export function substageDefinitionForKey(key = "") {
    return SUBSTAGE_BY_KEY[normalizeSubstageKey(key) || key] || null;
}
export function substageDetail(key = "") {
    return substageDefinitionForKey(key)?.detail || "";
}
export function substageLabel(key = "") {
    return substageDefinitionForKey(key)?.label || "";
}
export function substageCardLabel(key = "") {
    const definition = substageDefinitionForKey(key);
    return definition?.cardLabel || definition?.label || "";
}
export function substagesForStage(stageKey = "") {
    const normalizedStage = `${stageKey || ""}`.trim();
    return SUBSTAGE_DEFINITIONS
        .filter((item) => item.stageKey === normalizedStage)
        .slice()
        .sort((left, right) => {
        const leftStart = Number(left.progressRange?.[0] ?? Number.POSITIVE_INFINITY);
        const rightStart = Number(right.progressRange?.[0] ?? Number.POSITIVE_INFINITY);
        if (leftStart !== rightStart) {
            return leftStart - rightStart;
        }
        return SUBSTAGE_DEFINITIONS.indexOf(left) - SUBSTAGE_DEFINITIONS.indexOf(right);
    })
        .map((item) => ({
        key: item.key,
        label: substageCardLabel(item.key),
        ...("optional" in item && item.optional ? { optional: true } : {}),
    }));
}
export function substageLabelsForStage(stageKey = "") {
    return Object.fromEntries(SUBSTAGE_DEFINITIONS
        .filter((item) => item.stageKey === stageKey)
        .map((item) => [item.key, item.label]));
}
export function substageProgressRange(key = "") {
    const range = substageDefinitionForKey(key)?.progressRange;
    return Array.isArray(range) && range.length === 2 ? range : null;
}
export function substageDefaultProgressUnit(key = "") {
    return substageDefinitionForKey(key)?.defaultProgressUnit || "";
}
export function visualStageKeyForSubstage(stageKey = "", substage = "") {
    const normalizedStage = `${stageKey || ""}`.trim();
    const normalizedSubstage = normalizeSubstageKey(substage);
    if (normalizedStage === "ocr" && normalizedSubstage) {
        if (normalizedSubstage === "normalizing") {
            return "ocr_normalizing";
        }
        return normalizedSubstage;
    }
    return "";
}
