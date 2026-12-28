// 概览里的「译文版本」卡：读哪一份译文（下拉，第一项「自动（最新）」），选了固定版本后又翻出新的时提示，
// 「改名、隐藏」收在下面的折叠区（版本不能删，隐藏了随时能恢复）。只有一份译文的书不显示（hasVersionChoice）。
// TranslationVersionsCard 接上 useTranslationVersions（详情弹窗只放一行）；TranslationVersionsPanel 只管画，测试直接喂数据。
import { useState } from "react";
import { Button, Input, Select } from "@retainpdf/ui";
import {
  ArrowUpIcon,
  AutoIcon,
  DeepIcon,
  EditIcon,
  HideIcon,
  LookIcon,
  PinIcon,
  SettingsIcon,
  VersionsIcon,
} from "@retainpdf/icons";
import type { TranslationVersionsView } from "@retainpdf/contracts/library-documents";

import {
  AUTO_VERSION,
  VERSION_LABEL_MAX,
  hasVersionChoice,
  newestVersion,
  normalizeVersionLabel,
  versionLabel,
  versionOptions,
} from "../../../domain/translation-versions-model.js";
import { rememberBeforeStudy } from "@retainpdf/reader/contracts";

import { StudyVersionPanel } from "./StudyVersionPanel.jsx";
import { useTranslationVersions, type TranslationVersionsApi } from "../../use-translation-versions.js";
import { t } from "@/platform/i18n/index.js";

export type TranslationVersionsPanelProps = {
  view: TranslationVersionsView | null;
  busy?: boolean;
  error?: string;
  onSelect: (versionId: string | null) => unknown;
  onRename: (versionId: string, label: string) => Promise<boolean> | unknown;
  onSetHidden: (versionId: string, hidden: boolean) => unknown;
};

export function TranslationVersionsPanel({ view, busy = false, error = "", onSelect, onRename, onSetHidden }: TranslationVersionsPanelProps) {
  const [editing, setEditing] = useState<{ id: string; draft: string } | null>(null);
  if (!view || !hasVersionChoice(view)) return null;

  const current = view.current_version_id || AUTO_VERSION;
  const newer = newestVersion(view);
  const saveRename = async () => {
    if (!editing) return;
    const ok = await onRename(editing.id, normalizeVersionLabel(editing.draft));
    if (ok !== false) setEditing(null);
  };

  return (
    <section className="book-detail-overview-card book-detail-versions" aria-label={t("book_detail.translationversionspanel.translation_version")} data-book-detail-section="versions">
      <div className="book-detail-overview-card-heading">
        <h3><VersionsIcon aria-hidden="true" />{t("book_detail.translationversionspanel.translation_version")}</h3>
        <span className="book-detail-versions-sub">{t("book_detail.versions.count", { v0: view.versions.filter((v) => !v.hidden).length })}</span>
      </div>
      <Select
        id="book-detail-translation-version"
        size="sm"
        aria-label={t("book_detail.translationversionspanel.which_translation_should_you_read")}
        className="book-detail-versions-select"
        value={current}
        disabled={busy}
        onChange={(event) => { void onSelect(event.target.value || null); }}
      >
        {versionOptions(view).map((option) => (
          <option key={option.value || "auto"} value={option.value}>{option.label}</option>
        ))}
      </Select>
      <p className="book-detail-versions-hint" data-versions-mode={current === AUTO_VERSION ? "auto" : "pinned"}>
        {current === AUTO_VERSION ? <AutoIcon aria-hidden="true" /> : <PinIcon aria-hidden="true" />}
        <span>
          {current === AUTO_VERSION
            ? t("book_detail.translationversionspanel.each_page_displays_the_most")
            : t("book_detail.translationversionspanel.use_this_version_for_the")}
        </span>
      </p>
      {newer ? (
        <p className="book-detail-versions-newer" role="status" data-versions-newer="true">
          <span className="book-detail-versions-newer-text"><DeepIcon aria-hidden="true" />{t("book_detail.versions.newer", { v0: newer.name })}</span>
          <Button variant="secondary" size="sm" disabled={busy} onClick={() => { void onSelect(null); }}>
            {t("book_detail.versions.switch_to_newest")}<ArrowUpIcon aria-hidden="true" />
          </Button>
        </p>
      ) : null}
      {error ? <p className="book-detail-versions-error" role="alert">{error}</p> : null}

      <details className="book-detail-versions-manage">
        <summary><SettingsIcon aria-hidden="true" />{t("book_detail.translationversionspanel.renaming_hiding")}</summary>
        <ol className="book-detail-versions-list">
          {[...view.versions].reverse().map((version) => {
            const isEditing = editing?.id === version.version_id;
            return (
              <li key={version.version_id} className="book-detail-versions-item" data-version-id={version.version_id} data-hidden={version.hidden ? "true" : undefined}>
                {isEditing ? (
                  <form
                    className="book-detail-versions-rename"
                    onSubmit={(event) => { event.preventDefault(); void saveRename(); }}
                  >
                    <Input
                      size="sm"
                      aria-label={t("book_detail.translationversionspanel.version_name")}
                      placeholder={t("book_detail.translationversionspanel.leave_this_field_blank_it")}
                      maxLength={VERSION_LABEL_MAX}
                      value={editing.draft}
                      autoFocus
                      onChange={(event) => setEditing({ id: version.version_id, draft: event.target.value })}
                    />
                    <Button type="submit" size="sm" disabled={busy}>{t("book_detail.savetermsglossarydialog.save")}</Button>
                    <Button type="button" variant="ghost" size="sm" onClick={() => setEditing(null)}>{t("book_detail.savetermsglossarydialog.cancel")}</Button>
                  </form>
                ) : (
                  <>
                    <span className="book-detail-versions-name">
                      {versionLabel(version)}
                      {version.hidden ? <em>{t("book_detail.translationversionspanel.hidden")}</em> : null}
                    </span>
                    <span className="book-detail-versions-actions">
                      <Button
                        variant="ghost"
                        size="sm"
                        disabled={busy}
                        data-version-action="rename"
                        onClick={() => setEditing({ id: version.version_id, draft: version.label })}
                      ><EditIcon aria-hidden="true" />{t("book_detail.translationversionspanel.rename")}</Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        disabled={busy}
                        data-version-action={version.hidden ? "unhide" : "hide"}
                        onClick={() => { void onSetHidden(version.version_id, !version.hidden); }}
                      >{version.hidden ? <LookIcon aria-hidden="true" /> : <HideIcon aria-hidden="true" />}{version.hidden ? t("book_detail.translationversionspanel.resume") : t("book_detail.translationversionspanel.hide")}</Button>
                    </span>
                  </>
                )}
              </li>
            );
          })}
        </ol>
        <p className="book-detail-versions-hint">{t("book_detail.translationversionspanel.the_version_cannot_be_deleted")}</p>
      </details>
    </section>
  );
}

/** 概览里放的两张卡（译文版本、学习版）：概览页签显示时才读版本，之后任务状态一变重读。 */
export function TranslationVersionsCard({
  open,
  documentId,
  jobs,
  ready = true,
  api,
  onRead,
}: {
  open: boolean;
  documentId: string;
  jobs: Array<{ job_id?: string; id?: string; status?: string }>;
  ready?: boolean;
  api?: TranslationVersionsApi;
  /** 打开这本书来读（已经换到学习版）。 */
  onRead?: (jobId: string) => void;
}) {
  const versions = useTranslationVersions({ open, documentId, jobs, ready, api });
  const readStudy = async (versionId: string, jobId: string) => {
    const before = versions.view?.current_version_id ?? null;
    if (!(await versions.readStudy(versionId))) return;
    if (before !== versionId) rememberBeforeStudy(documentId, before);
    onRead?.(jobId);
  };
  return (
    <>
      <TranslationVersionsPanel
        view={versions.view}
        busy={versions.busy}
        error={versions.error}
        onSelect={versions.select}
        onRename={versions.rename}
        onSetHidden={versions.setHidden}
      />
      <StudyVersionPanel view={versions.view} busy={versions.busy} error={versions.studyError} onCreate={versions.createStudy} onRead={readStudy} />
    </>
  );
}
