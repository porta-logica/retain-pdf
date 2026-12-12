import { dt } from "../../i18n.js";
export const USER_STAGE_FLOW = [
    {
        key: "ocr",
        get label() { return dt("domain.stage.ocr", "OCR 解析"); },
        get detail() { return dt("domain.stage.ocr_detail", "正在识别 PDF 内容"); },
        matches: ["ocr", "parse", "mineru", "paddle", "normaliz", "document", "submit", "startup"],
    },
    {
        key: "translate",
        get label() { return dt("domain.stage.translate", "翻译"); },
        get detail() { return dt("domain.stage.translate_detail", "正在翻译正文内容"); },
        matches: ["translat"],
    },
    {
        key: "render",
        get label() { return dt("domain.stage.render", "渲染"); },
        get detail() { return dt("domain.stage.render_detail", "正在生成翻译后的 PDF"); },
        matches: ["render", "sav"],
    },
];
export const USER_STAGE_TOTAL = USER_STAGE_FLOW.length + 1;
