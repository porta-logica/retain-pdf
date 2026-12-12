// 书籍详情 ·「质量」页签：自动检查、精修、排版、漏翻各一行，要看的可以展开列表，点一条直接打开
// 阅读页跳到那一块；每条旁边的「改译」打开 EditTranslationDialog 改这一段（改几段以后点一次「重新排版」）。
// 总数来自 quality-summary，明细来自通用取数接口（quality-list-loader.ts）。
import { useEffect, useState } from "react";
import { Button, IconButton } from "@retainpdf/ui";
import { ChevronDown, PenLine, ShieldCheck, TriangleAlert } from "lucide-react";

import { fetchQualitySummary } from "@/platform/api/index.js";
import type { QualitySummaryView } from "@/platform/api/index.js";
import { API_PREFIX } from "@/platform/config/api-constants.js";
import { buildReaderUrl } from "@/platform/navigation/pages.js";
import { navigateToReader } from "@/features/reader/domain.js";
import { qualityModel, type QualityListLink } from "../../../domain/quality-model.js";
import {
  createQualityListLoader,
  type LoadQualityList,
  type QualityList,
  type QualityListItem,
} from "../../quality-list-loader.js";
import { EditTranslationDialog, type EditTranslationTarget, type TranslationEditPorts } from "./EditTranslationDialog.jsx";
import { t } from "@/platform/i18n/index.js";

const defaultLoadSummary = (jobId: string) => fetchQualitySummary(jobId, API_PREFIX);
const defaultLoadItems: LoadQualityList = createQualityListLoader();

function openInReader(jobId: string, documentId: string, item: QualityListItem) {
  navigateToReader(buildReaderUrl(jobId, {
    ...(item.page > 0 ? { page: item.page - 1 } : {}),
    ...(item.readerItemId ? { blockId: item.readerItemId } : {}),
  }, { documentId }));
}

function ItemList({ jobId, documentId, link, loadItems, onEdit }: {
  jobId: string;
  documentId: string;
  link: QualityListLink;
  loadItems: LoadQualityList;
  /** 不给就不画「改译」（还没找到持有译文的任务、或者这一条没有译文条目编号）。 */
  onEdit?: (item: QualityListItem) => void;
}) {
  const [state, setState] = useState<QualityList & { error: string; loading: boolean }>(
    { items: [], total: 0, error: "", loading: true },
  );
  useEffect(() => {
    let disposed = false;
    loadItems(jobId, link.kind)
      .then((view) => { if (!disposed) setState({ items: view.items || [], total: view.total || 0, error: "", loading: false }); })
      .catch((err: unknown) => {
        if (!disposed) setState({ items: [], total: 0, loading: false, error: (err as { message?: string } | null)?.message || t("book_detail.qualitypanel.failed_to_read_the_details") });
      });
    return () => { disposed = true; };
  }, [jobId, link.kind, loadItems]);
  if (state.loading) return <p className="book-detail-quality-list-note">{t("book_detail.qualitypanel.reading")}</p>;
  if (state.error) return <p className="book-detail-quality-list-note" role="alert">{state.error}</p>;
  if (!state.items.length) return <p className="book-detail-quality-list-note">{t("book_detail.qualitypanel.no_details_available")}</p>;
  return (
    <>
      <ol className="book-detail-quality-list" data-quality-list={link.kind}>
        {state.items.map((item) => (
          <li key={item.key}>
            <button type="button" className="book-detail-quality-list-item" onClick={() => openInReader(jobId, documentId, item)}>
              <span className="book-detail-quality-list-page">{t("book_detail.quality.page", { v0: item.page })}</span>
              <span className="book-detail-quality-list-body">
                <span className="book-detail-quality-list-reason">{item.title}</span>
                {item.detail ? <span className="book-detail-quality-list-detail">{item.detail}</span> : null}
              </span>
            </button>
            {onEdit && item.itemId ? (
              <IconButton size="sm" label={t("book_detail.edittranslationdialog.please_revise_improve_this_translation")} className="book-detail-quality-list-edit" data-quality-edit={item.itemId} onClick={() => onEdit(item)}>
                <PenLine aria-hidden="true" />
              </IconButton>
            ) : null}
          </li>
        ))}
      </ol>
      {state.total > state.items.length ? (
        <p className="book-detail-quality-list-note">{t("book_detail.quality.list_limit", { v0: state.items.length, v1: state.total })}</p>
      ) : null}
    </>
  );
}

export function QualityPanel({
  jobId,
  documentId,
  translationJobId = "",
  onRerender,
  loadSummary = defaultLoadSummary,
  loadItems = defaultLoadItems,
  editPorts,
}: {
  jobId: string;
  documentId: string;
  /** 持有译文的任务，改译文发给它；空串时不画「改译」。 */
  translationJobId?: string;
  /** 「重新排版」：和「进度」页同一条路；返回 null 表示现在不能重排。不给就不画按钮。 */
  onRerender?: () => Promise<unknown>;
  loadSummary?: (jobId: string) => Promise<QualitySummaryView>;
  loadItems?: LoadQualityList;
  editPorts?: TranslationEditPorts;
}) {
  const [summary, setSummary] = useState<QualitySummaryView | null>(null);
  const [error, setError] = useState("");
  const [openKey, setOpenKey] = useState("");
  const [editing, setEditing] = useState<EditTranslationTarget | null>(null);
  const [edited, setEdited] = useState<ReadonlySet<string>>(() => new Set());
  const [generation, setGeneration] = useState<number | null>(null);
  const [rerender, setRerender] = useState<{ busy: boolean; message: string; tone: "ok" | "error" | "" }>({ busy: false, message: "", tone: "" });
  useEffect(() => {
    let disposed = false;
    setSummary(null);
    setError("");
    setOpenKey("");
    setEditing(null);
    setEdited(new Set());
    setGeneration(null);
    setRerender({ busy: false, message: "", tone: "" });
    if (!jobId) return undefined;
    loadSummary(jobId)
      .then((view) => { if (!disposed) setSummary(view); })
      .catch((err: unknown) => {
        if (!disposed) setError((err as { message?: string } | null)?.message || t("book_detail.qualitypanel.failed_to_read_the_quality"));
      });
    return () => { disposed = true; };
    // loadSummary 默认值每次渲染都是同一个函数；测试注入的也不变。只按任务重读。
  }, [jobId]);

  const model = qualityModel(summary);
  const canEdit = Boolean(translationJobId);
  const startEdit = (item: QualityListItem) => setEditing({ itemId: item.itemId, page: item.page, problem: item.title });
  const runRerender = async () => {
    if (!onRerender || rerender.busy) return;
    setRerender({ busy: true, message: "", tone: "" });
    try {
      const result = await onRerender();
      if (result) {
        setEdited(new Set());
        setRerender({ busy: false, message: t("book_detail.qualitypanel.the_document_has_been_resubmitted"), tone: "ok" });
      } else {
        setRerender({ busy: false, message: t("book_detail.qualitypanel.currently_it_is_not_possible"), tone: "error" });
      }
    } catch (cause) {
      setRerender({ busy: false, message: (cause as Error)?.message || t("book_detail.qualitypanel.the_layout_was_rearranged_unsuccessfully"), tone: "error" });
    }
  };
  if (!jobId) return null;
  if (!error && !summary) return <p className="book-detail-quality-list-note">{t("book_detail.qualitypanel.reading_quality_check_results")}</p>;
  if (!error && model.empty) {
    return <p className="book-detail-quality-list-note" data-book-quality-empty="true">{t("book_detail.qualitypanel.after_the_translation_is_complete")}</p>;
  }

  return (
    <section className="book-detail-overview-card book-detail-quality-card" aria-label={t("book_detail.qualitypanel.translation_quality")} data-book-quality="true">
      <div className="book-detail-overview-card-heading">
        <h3><ShieldCheck aria-hidden="true" />{t("book_detail.qualitypanel.translation_quality")}</h3>
        {model.attentionCount ? <span className="book-detail-quality-attention">{t("book_detail.quality.to_review", { v0: model.attentionCount })}</span> : null}
      </div>
      {error ? <p className="book-detail-quality-list-note" role="alert">{error}</p> : null}
      {edited.size || rerender.message ? (
        <div className="book-detail-quality-edited" data-quality-edited={edited.size} role="status">
          <span className={rerender.tone === "error" ? "is-error" : undefined}>
            {rerender.message || t("book_detail.qualitypanel.the_document_has_been_edited", { v0: edited.size })}
          </span>
          {edited.size && onRerender ? (
            <Button variant="secondary" size="sm" id="book-detail-quality-rerender" pending={rerender.busy} onClick={() => void runRerender()}>
              {t("book_detail.translation_coverage.re_layout")}
            </Button>
          ) : null}
        </div>
      ) : null}
      {model.warnings.length ? (
        <ul className="book-detail-quality-warnings">
          {model.warnings.map((warning) => (
            <li key={warning}><TriangleAlert aria-hidden="true" />{warning}</li>
          ))}
        </ul>
      ) : null}
      <dl className="book-detail-quality-rows">
        {model.rows.map((row) => (
          <div key={row.key} className={`book-detail-quality-row is-${row.tone}`} data-quality-row={row.key}>
            <dt>{row.label}</dt>
            <dd>
              <strong>{row.value}</strong>
              {row.detail ? <span className="book-detail-quality-row-detail">{row.detail}</span> : null}
              {row.breakdown?.length ? (
                <span className="book-detail-quality-row-breakdown">
                  {row.breakdown.map((part) => `${part.label} ${part.value}`).join(" · ")}
                </span>
              ) : null}
              {row.lists?.length ? (
                <span className="book-detail-quality-row-toggles">
                  {row.lists.map((link) => {
                    const key = `${row.key}:${link.kind}`;
                    return (
                      <button
                        key={key}
                        type="button"
                        className="book-detail-quality-row-toggle"
                        data-quality-toggle={link.kind}
                        aria-expanded={openKey === key}
                        onClick={() => setOpenKey((current) => (current === key ? "" : key))}
                      >
                        {link.label}
                        <ChevronDown aria-hidden="true" />
                      </button>
                    );
                  })}
                </span>
              ) : null}
              {row.lists?.map((link) => (openKey === `${row.key}:${link.kind}` ? (
                <ItemList key={link.kind} jobId={jobId} documentId={documentId} link={link} loadItems={loadItems} onEdit={canEdit ? startEdit : undefined} />
              ) : null))}
            </dd>
          </div>
        ))}
      </dl>
      {canEdit ? (
        <EditTranslationDialog
          jobId={translationJobId}
          target={editing}
          expectedGeneration={generation}
          onClose={() => setEditing(null)}
          onSaved={(result) => {
            if (result.generation != null) setGeneration(result.generation);
            if (result.changed) {
              setEdited((current) => new Set([...current, result.itemId]));
              setRerender({ busy: false, message: "", tone: "" });
            }
          }}
          {...(editPorts ? { ports: editPorts } : {})}
        />
      ) : null}
    </section>
  );
}
