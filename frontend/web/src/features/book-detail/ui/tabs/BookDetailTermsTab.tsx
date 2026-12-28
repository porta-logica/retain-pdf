// Tab「术语」：这本书翻译时用的术语表、术语冲突、风格规则和领域判断。数据全部来自通用取数接口
// （第一次点开这个页签才读）。翻译 agent 的书没有 terms / term_conflicts，术语和歧义单读 agent_terms /
// agent_term_tickets（两边都读、合在一起，一本书只会有一边；后端还没有这两个数据集时当作没有）。这里不改这本书的术语；「存为我的术语表」把它存成一张用户术语表
// （SaveTermsGlossaryDialog），在「设置 → 术语表」里改，翻译时选它。
import { useEffect, useState } from "react";
import { Button, Input, SegmentedControl } from "@retainpdf/ui";
import { DoneIcon, GlossaryIcon } from "@retainpdf/icons";

import { createGlossaryApi, fetchJobData } from "@/platform/api/index.js";
import { APP_EVENTS } from "@/platform/contracts/app-contract.js";
import { SaveTermsGlossaryDialog, type CreateGlossaryFromTerms } from "../panels/SaveTermsGlossaryDialog.js";
import type { JobDataView } from "@/platform/api/index.js";
import { API_PREFIX } from "@/platform/config/api-constants.js";
import {
  AGENT_STATUS_LABELS,
  CATEGORY_LABELS,
  agentTermRows,
  agentTicketRows,
  TREATMENT_LABELS,
  conflictRows,
  filterTerms,
  termCounts,
  termRows,
  type ConflictRow,
  type TermRow,
  type TreatmentFilter,
} from "../../domain/terms-model.js";
import { t } from "@/platform/i18n/index.js";

type Row = Record<string, unknown>;
type LoadDataset = (jobId: string, dataset: string, query?: Parameters<typeof fetchJobData>[3]) => Promise<JobDataView>;

const defaultLoad: LoadDataset = (jobId, dataset, query) => fetchJobData(jobId, API_PREFIX, dataset, query);
const defaultCreateGlossary: CreateGlossaryFromTerms = (payload) => createGlossaryApi(API_PREFIX, payload);

const VISIBLE_LIMIT = 300;
const FILTERS: TreatmentFilter[] = ["all", "lock", "keep_original", "free", "drop"];

type Loaded = {
  terms: TermRow[];
  termsTotal: number;
  conflicts: ConflictRow[];
  /** 术语来自翻译 agent：冲突一栏的说明不一样。 */
  agent: boolean;
  rules: Row[];
  styleGuide: Row | null;
  domain: Row | null;
};

function text(value: unknown): string {
  return `${value ?? ""}`.trim();
}

export function BookDetailTermsTab({
  jobId,
  title = "",
  load = defaultLoad,
  createGlossary = defaultCreateGlossary,
  onOpenGlossarySettings,
}: {
  jobId: string;
  /** 书名：存成术语表时做默认表名。 */
  title?: string;
  load?: LoadDataset;
  createGlossary?: CreateGlossaryFromTerms;
  /** 存好后的「去改」：打开设置的术语表页。页签不直接碰主页服务（架构门禁），由详情弹窗传进来；不给就不画。 */
  onOpenGlossarySettings?: () => void;
}) {
  const [data, setData] = useState<Loaded | null>(null);
  const [error, setError] = useState("");
  const [treatment, setTreatment] = useState<TreatmentFilter>("all");
  const [search, setSearch] = useState("");
  const [saveOpen, setSaveOpen] = useState(false);
  const [saved, setSaved] = useState<{ name: string; count: number } | null>(null);

  useEffect(() => {
    let disposed = false;
    setData(null);
    setError("");
    setSaved(null);
    if (!jobId) return undefined;
    Promise.all([
      load(jobId, "terms", { sort: "-frequency", limit: 1000 }),
      load(jobId, "term_conflicts", { limit: 1000 }),
      load(jobId, "style_rules", { limit: 200 }),
      load(jobId, "style_guide"),
      load(jobId, "domain_context"),
      load(jobId, "agent_terms", { limit: 1000 }).catch(() => null),
      load(jobId, "agent_term_tickets", { limit: 1000 }).catch(() => null),
    ])
      .then(([terms, conflicts, rules, styleGuide, domain, agentTerms, agentTickets]) => {
        if (disposed) return;
        const fromAgent = agentTermRows(agentTerms?.rows as Row[] | undefined);
        const agentConflicts = agentTicketRows(agentTickets?.rows as Row[] | undefined);
        setData({
          terms: [...termRows(terms.rows as Row[] | undefined), ...fromAgent],
          termsTotal: terms.total + (fromAgent.length ? agentTerms?.total || 0 : 0),
          conflicts: [...conflictRows(conflicts.rows as Row[] | undefined), ...agentConflicts],
          agent: fromAgent.length + agentConflicts.length > 0,
          rules: (rules.rows as Row[] | undefined) || [],
          styleGuide: styleGuide.available ? (styleGuide.object as Row) : null,
          domain: domain.available ? (domain.object as Row) : null,
        });
      })
      .catch((err: unknown) => {
        if (!disposed) setError((err as { message?: string } | null)?.message || t("book_detail.bookdetailtermstab.failed_to_read_the_terminology"));
      });
    return () => { disposed = true; };
    // load 默认值不变，测试注入的也不变；只按任务重读。
  }, [jobId]);

  if (error) return <p className="book-detail-terms-note" role="alert">{error}</p>;
  if (!data) return <p className="book-detail-terms-note">{t("book_detail.bookdetailtermstab.reading_terms")}</p>;
  if (!data.terms.length && !data.rules.length && !data.domain) {
    return <p className="book-detail-terms-note" data-book-terms-empty="true">{t("book_detail.bookdetailtermstab.this_book_was_translated_without")}</p>;
  }

  const counts = termCounts(data.terms);
  const visible = filterTerms(data.terms, { treatment, search });
  const domainName = text(data.domain?.domain);
  const styleFailed = data.styleGuide && text(data.styleGuide.llm_status) === "failed";

  return (
    <div className="book-detail-tab-terms" data-book-detail-tab="terms">
      {domainName || text(data.domain?.summary) ? (
        <section className="book-detail-overview-card book-detail-terms-domain" aria-label={t("book_detail.bookdetailtermstab.domain")}>
          <div className="book-detail-overview-card-heading"><h3>{t("book_detail.terms.subject", { v0: domainName || t("book_detail.terms.not_determined") })}</h3></div>
          {text(data.domain?.summary) ? <p>{text(data.domain?.summary)}</p> : null}
          {text(data.domain?.translation_guidance) ? (
            <details>
              <summary>{t("book_detail.bookdetailtermstab.translation_guidelines")}</summary>
              <p className="book-detail-terms-guidance">{text(data.domain?.translation_guidance)}</p>
            </details>
          ) : null}
        </section>
      ) : null}

      <section className="book-detail-overview-card book-detail-terms-list" aria-label={t("book_detail.bookdetailtermstab.glossary")}>
        <div className="book-detail-overview-card-heading">
          <h3>{t("book_detail.bookdetailtermstab.glossary")}</h3>
          <span className="book-detail-terms-sub">{t("book_detail.terms.counts", { v0: counts.all, v1: data.conflicts.length })}</span>
          {counts.lock + counts.keep_original + counts.free > 0 ? (
            <Button variant="secondary" size="sm" id="book-detail-save-terms" className="book-detail-terms-save" onClick={() => setSaveOpen(true)}>
              <GlossaryIcon aria-hidden="true" />
              {t("book_detail.savetermsglossarydialog.save_as_my_glossary")}
            </Button>
          ) : null}
        </div>
        {saved ? (
          <p className="book-detail-terms-saved" data-terms-saved="true" role="status">
            <DoneIcon aria-hidden="true" />
            <span>{t("book_detail.terms.saved_as_glossary", { v0: saved.name, v1: saved.count })}</span>
            {onOpenGlossarySettings ? (
              <Button variant="ghost" size="sm" className="book-detail-terms-saved-edit" onClick={onOpenGlossarySettings}>{t("book_detail.bookdetailtermstab.go_and_revise_it")}</Button>
            ) : null}
          </p>
        ) : null}
        <SegmentedControl<TreatmentFilter>
          size="sm"
          label={t("book_detail.bookdetailtermstab.according_to_processing_method")}
          columns={3}
          className="book-detail-terms-filters"
          value={treatment}
          onChange={setTreatment}
          options={FILTERS.map((key) => ({
            value: key,
            label: `${key === "all" ? t("book_detail.common.all") : TREATMENT_LABELS[key]} ${counts[key]}`,
            props: { "data-terms-filter": key },
          }))}
        />
        <Input
          type="search"
          size="sm"
          className="book-detail-terms-search"
          placeholder={t("book_detail.bookdetailtermstab.search_for_the_original_text")}
          aria-label={t("book_detail.bookdetailtermstab.search_terms")}
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
        {visible.length ? (
          <ol className="book-detail-terms-rows">
            {visible.slice(0, VISIBLE_LIMIT).map((row) => (
              <li key={`${row.source}\u0000${row.target}`} className="book-detail-terms-row" data-term-source={row.source}>
                <span className="book-detail-terms-source">{row.source}</span>
                <span className="book-detail-terms-target">{row.treatment === "keep_original" ? t("book_detail.bookdetailtermstab.preserve_the_original_text") : row.target || "—"}</span>
                <span className="book-detail-terms-meta">
                  {CATEGORY_LABELS[row.category] || row.category}
                  {row.status ? ` · ${AGENT_STATUS_LABELS[row.status] || row.status}` : ""}
                  {row.page ? t("book_detail.bookdetailtermstab.starting_from_page", { v0: row.page }) : ""}
                  {row.note ? ` · ${row.note}` : ""}
                  {row.frequency ? t("book_detail.bookdetailtermstab.appeared_times", { v0: row.frequency }) : ""}
                  {row.conflictCount ? t("book_detail.bookdetailtermstab.there_is_a_conflict") : ""}
                </span>
              </li>
            ))}
          </ol>
        ) : (
          <p className="book-detail-terms-note">{t("book_detail.bookdetailtermstab.there_are_no_terms_that")}</p>
        )}
        {visible.length > VISIBLE_LIMIT ? <p className="book-detail-terms-note">{t("book_detail.terms.list_limit", { v0: VISIBLE_LIMIT, v1: visible.length })}</p> : null}
        {data.termsTotal > data.terms.length ? <p className="book-detail-terms-note">{t("book_detail.terms.glossary_partial", { v0: data.termsTotal, v1: data.terms.length })}</p> : null}
      </section>

      <SaveTermsGlossaryDialog
        open={saveOpen}
        onOpenChange={setSaveOpen}
        terms={data.terms}
        bookTitle={title}
        createGlossary={createGlossary}
        onSaved={(result) => {
          setSaved(result);
          // 提交窗口的术语表下拉只在第一次打开时读一次列表，告诉它重读（create-lifecycle 接）。
          document.dispatchEvent(new CustomEvent(APP_EVENTS.glossariesChanged));
        }}
      />

      {data.conflicts.length ? (
        <section className="book-detail-overview-card book-detail-terms-conflicts" aria-label={t("book_detail.bookdetailtermstab.terminology_conflicts")}>
          <div className="book-detail-overview-card-heading"><h3>{t("book_detail.terms.conflicts_heading")}</h3><span className="book-detail-terms-sub">{data.agent ? t("book_detail.bookdetailtermstab.the_translations_appearing_in_the") : t("book_detail.bookdetailtermstab.during_the_translation_process_the")}</span></div>
          <ol className="book-detail-terms-rows">
            {data.conflicts.map((row, index) => (
              <li key={`${row.source}\u0000${index}`} className="book-detail-terms-row">
                <span className="book-detail-terms-source">{row.source}</span>
                <span className="book-detail-terms-target">{row.target}</span>
                {row.candidates ? <span className="book-detail-terms-meta">{data.agent ? t("book_detail.bookdetailtermstab.reported") : t("book_detail.bookdetailtermstab.other_translations")}：{row.candidates}</span> : null}
                {row.why ? <span className="book-detail-terms-meta">{t("book_detail.terms.reason", { v0: row.why })}</span> : null}
              </li>
            ))}
          </ol>
        </section>
      ) : null}

      {data.rules.length ? (
        <section className="book-detail-overview-card book-detail-terms-rules" aria-label={t("book_detail.bookdetailtermstab.style_rules")}>
          <div className="book-detail-overview-card-heading"><h3>{t("book_detail.bookdetailtermstab.style_rules")}</h3></div>
          {styleFailed ? <p className="book-detail-terms-warning">{t("book_detail.bookdetailtermstab.the_style_guide_for_this")}</p> : null}
          <ol className="book-detail-terms-rule-list">
            {data.rules.map((rule, index) => (
              <li key={text(rule.id) || index}>
                <p>{text(rule.rule)}</p>
                {text(rule.example) ? <p className="book-detail-terms-meta">{t("book_detail.terms.example", { v0: text(rule.example) })}</p> : null}
              </li>
            ))}
          </ol>
        </section>
      ) : null}
    </div>
  );
}
