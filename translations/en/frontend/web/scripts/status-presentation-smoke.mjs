#!/usr/bin/env node

import {
  collectStageProgressByKey as collectDomainStageProgressByKey,
  resolveDisplayedStagePresentation as resolveDomainStagePresentation,
} from "@retainpdf/domain/job-status";

// These smoke scenarios were written before the v1 event contract became the
// only trusted stage source. Convert their concise builders at the fixture
// boundary so the domain package receives the same structured fields as the
// API now emits (display_stage/lane/progress), without restoring legacy stage
// inference in production code.
function publicStageForFixture(record = {}) {
  if (record.status === "succeeded") return "done";
  const stage = `${record.stage || record.current_stage || ""}`.trim();
  if (stage === "startup") return record.workflow || record.job_type || "ocr";
  if (["ocr_upload", "ocr_processing", "ocr_result_ready", "normalizing", "queued"].includes(stage)) return "ocr";
  if (["translating", "continuation_review", "page_policies"].includes(stage)) return "translate";
  if (["rendering", "render_prepare", "finished"].includes(stage)) return "render";
  return "";
}

function progressUnitForFixture(record = {}, publicStage = "") {
  if (record.progress_unit) return record.progress_unit;
  if (publicStage === "translate" && record.stage === "translating") return "batch";
  if (record.progress_total === 100 && publicStage === "ocr") return "percent";
  if (["ocr", "translate", "render"].includes(publicStage)) return "page";
  return "";
}

function canonicalFixtureRecord(record = {}, { event = false } = {}) {
  const displayStage = record.display_stage || publicStageForFixture(record);
  const current = record.progress?.current ?? record.progress_current;
  const total = record.progress?.total ?? record.progress_total;
  const unit = record.progress?.unit || progressUnitForFixture(record, displayStage);
  return {
    ...record,
    ...(displayStage ? { display_stage: displayStage } : {}),
    ...(event ? { lane: record.lane || "main" } : {}),
    ...(!record.substage && record.stage ? { substage: record.stage } : {}),
    ...(current !== undefined || total !== undefined || record.progress
      ? { progress: { unit, current, total, ...(record.progress || {}) } }
      : {}),
  };
}

function canonicalFixtureEvents(events = {}) {
  return {
    ...events,
    items: (events?.items || []).map((item) => canonicalFixtureRecord(item, { event: true })),
  };
}

function resolveDisplayedStagePresentation(job = {}, events = {}) {
  return resolveDomainStagePresentation(
    canonicalFixtureRecord(job),
    canonicalFixtureEvents(events),
  );
}

function collectStageProgressByKey(job = {}, events = {}) {
  return collectDomainStageProgressByKey(
    canonicalFixtureRecord(job),
    canonicalFixtureEvents(events),
  );
}

// Host-only animation fallback. The canonical stage/progress calculation lives in
// @retainpdf/domain/job-status; choosing an animation for a manually selected
// future stage remains presentation behavior owned by frontend/web.
function resolveVisualStageKeyForSnapshot(snapshot = null, selectedStageKey = "") {
  const stageKey = `${snapshot?.stageKey || ""}`.trim();
  const visualStageKey = `${snapshot?.visualStageKey || ""}`.trim();
  const selected = `${selectedStageKey || ""}`.trim();
  return !selected || selected === stageKey
    ? visualStageKey || stageKey
    : selected;
}

function assertEqual(actual, expected, label) {
  if (actual !== expected) {
    throw new Error(`${label}: expected ${expected}, got ${actual}`);
  }
}


function checkOcrPresentationUsesPageProgress() {
  const job = {
    status: "running",
    stage: "ocr_processing",
    current_stage: "ocr_processing",
    stage_detail: "Executing OCR，No. 1 5/12 Page",
    progress_current: 5,
    progress_total: 12,
  };
  const events = {
    items: [
      {
        stage: "queued",
        event_type: "stage_progress",
        stage_detail: "PDF Upload complete",
        progress_current: 2,
        progress_total: 12,
      },
      {
        stage: "ocr_processing",
        provider_stage: "paddle_running",
        event_type: "stage_progress",
        stage_detail: "Executing OCR，No. 1 5/12 Page",
        progress_current: 5,
        progress_total: 12,
      },
    ],
  };
  const presentation = resolveDisplayedStagePresentation(job, events);
  assertEqual(presentation.stageKey, "ocr", "OCR stage");
  assertEqual(presentation.progressText, "No. 1 5/12 Page", "OCR progress text");
  assertEqual(presentation.progressCurrent, 5, "OCR progress current");
  assertEqual(presentation.progressTotal, 12, "OCR progress total");
}

function checkOcrPresentationIgnoresFutureStageEvents() {
  const job = {
    status: "running",
    stage: "ocr_processing",
    current_stage: "ocr_processing",
    stage_detail: "Executing OCR",
    progress_current: 5,
    progress_total: 12,
  };
  const events = {
    items: [
      {
        stage: "ocr_processing",
        event_type: "stage_progress",
        stage_detail: "Executing OCR，No. 1 5/12 Page",
        progress_current: 5,
        progress_total: 12,
      },
      {
        stage: "translating",
        event_type: "stage_progress",
        stage_detail: "Translating the body text，No. 1 18/55 Batch",
        progress_current: 18,
        progress_total: 55,
      },
    ],
  };
  const presentation = resolveDisplayedStagePresentation(job, events);
  assertEqual(presentation.stageKey, "ocr", "OCR stage with newer translation event");
  assertEqual(presentation.progressText, "No. 1 5/12 Page", "OCR progress text with newer translation event");
}

function checkOcrPresentationFallsBackToJobProgress() {
  const job = {
    status: "running",
    stage: "ocr_processing",
    current_stage: "ocr_processing",
    stage_detail: "Executing OCR",
    progress_current: 7,
    progress_total: 12,
  };
  const events = {
    items: [
      {
        stage: "ocr_processing",
        event_type: "stage_transition",
        stage_detail: "Executing OCR",
      },
    ],
  };
  const presentation = resolveDisplayedStagePresentation(job, events);
  assertEqual(presentation.stageKey, "ocr", "OCR stage fallback");
  assertEqual(presentation.progressText, "No. 1 7/12 Page", "OCR job progress fallback text");
}

function checkTranslatePresentationUsesBatchProgressWhenDetailMentionsOcr() {
  const job = {
    status: "running",
    stage: "translating",
    current_stage: "translating",
    stage_detail: "OCR Complete，Start translating the body text",
    progress_current: 18,
    progress_total: 55,
  };
  const events = {
    items: [
      {
        stage: "ocr_processing",
        event_type: "stage_progress",
        stage_detail: "Executing OCR，No. 1 12/12 Page",
        progress_current: 12,
        progress_total: 12,
      },
      {
        stage: "translating",
        event_type: "stage_progress",
        stage_detail: "OCR Complete，Translating the body text，No. 1 18/55 Batch",
        progress_current: 18,
        progress_total: 55,
      },
    ],
  };
  const presentation = resolveDisplayedStagePresentation(job, events);
  assertEqual(presentation.stageKey, "translate", "Translate stage with OCR text");
  assertEqual(presentation.progressText, "No. 1 18/55 Batch", "Translate batch progress with OCR text");
}

function checkTranslatePresentationIgnoresOcrEvents() {
  const job = {
    status: "running",
    stage: "translating",
    current_stage: "translating",
    stage_detail: "Translating the body text",
    progress_current: 18,
    progress_total: 55,
  };
  const events = {
    items: [
      {
        stage: "ocr_processing",
        event_type: "stage_progress",
        stage_detail: "Executing OCR，No. 1 12/12 Page",
        progress_current: 12,
        progress_total: 12,
      },
    ],
  };
  const presentation = resolveDisplayedStagePresentation(job, events);
  assertEqual(presentation.stageKey, "translate", "Translate stage ignores OCR event");
  assertEqual(presentation.progressText, "No. 1 18/55 Batch", "Translate falls back to job batch progress");
}

function checkContinuationReviewUsesPageProgress() {
  const job = {
    status: "running",
    stage: "continuation_review",
    current_stage: "continuation_review",
    stage_detail: "Start reviewing the hurdle race/Continuous segment across pages",
    progress_current: 4,
    progress_total: 12,
  };
  const presentation = resolveDisplayedStagePresentation(job, { items: [] });
  assertEqual(presentation.stageKey, "translate", "Continuation review belongs to translate stage");
  assertEqual(presentation.label, "No. 1 2/4 Step · High jump/Page-level judgment", "Continuation review label");
  assertEqual(presentation.progressText, "No. 1 4/12 Page", "Continuation review page progress");
}

function checkPagePoliciesUsePageProgress() {
  const job = {
    status: "running",
    stage: "page_policies",
    current_stage: "page_policies",
    stage_detail: "Begin executing page-level policies and block classification",
    progress_current: 6,
    progress_total: 12,
  };
  const presentation = resolveDisplayedStagePresentation(job, { items: [] });
  assertEqual(presentation.stageKey, "translate", "Page policies belongs to translate stage");
  assertEqual(presentation.label, "No. 1 2/4 Step · Page strategy", "Page policies label");
  assertEqual(presentation.progressText, "No. 1 6/12 Page", "Page policies page progress");
}

function checkTranslateUsesLatestSubstageProgress() {
  const job = {
    status: "running",
    stage: "translating",
    current_stage: "translating",
    stage_detail: "OCR Complete，Start translating",
  };
  const events = {
    items: [
      {
        stage: "translating",
        event_type: "stage_transition",
        stage_detail: "Begin preparing for the pure translation phase",
      },
      {
        stage: "continuation_review",
        event_type: "stage_transition",
        stage_detail: "Start reviewing the hurdle race/Continuous segment across pages",
        progress_current: 2,
        progress_total: 10,
      },
    ],
  };
  const presentation = resolveDisplayedStagePresentation(job, events);
  assertEqual(presentation.stageKey, "translate", "Translate substage stage");
  assertEqual(presentation.label, "No. 1 2/4 Step · High jump/Page-level judgment", "Translate substage label");
  assertEqual(presentation.progressText, "No. 1 2/10 Page", "Translate substage progress");
  assertEqual(presentation.progressCurrent, 2, "Translate substage current");
  assertEqual(presentation.progressTotal, 10, "Translate substage total");
}

function checkTranslateUsesLatestProgressfulEvent() {
  const job = {
    status: "running",
    stage: "translating",
    current_stage: "translating",
    stage_detail: "OCR Complete，Start translating",
  };
  const events = {
    items: [
      {
        stage: "continuation_review",
        event_type: "stage_transition",
        stage_detail: "Start reviewing the hurdle race/Continuous segment across pages",
        progress_current: 0,
        progress_total: 1,
      },
      {
        stage: "continuation_review",
        event_type: "stage_progress",
        stage_detail: "High jump/Cross-page continuous segment verification completed",
        progress_current: 1,
        progress_total: 1,
      },
      {
        stage: "page_policies",
        event_type: "stage_transition",
        stage_detail: "Begin executing page-level policies and block classification",
        progress_current: 0,
        progress_total: 1,
      },
      {
        stage: "translating",
        event_type: "stage_transition",
        stage_detail: "Start bulk translation",
      },
    ],
  };
  const presentation = resolveDisplayedStagePresentation(job, events);
  assertEqual(presentation.label, "No. 1 2/4 Step · Page strategy", "Latest progressful substage label");
  assertEqual(presentation.progressText, "No. 1 0/1 Page", "Latest progressful substage progress");
}

function checkOcrPercentProgressDoesNotLookLikePages() {
  const job = {
    status: "running",
    stage: "ocr_processing",
    current_stage: "ocr_processing",
    stage_detail: "OCR provider Processing",
    progress_current: 0,
    progress_total: 100,
  };
  const presentation = resolveDisplayedStagePresentation(job, { items: [] });
  assertEqual(presentation.stageKey, "ocr", "OCR percent stage");
  assertEqual(presentation.progressText, "Processing", "OCR zero percent text");
}

function checkOcrUploadWithoutProgressDoesNotFabricateSteps() {
  const job = {
    status: "running",
    stage: "ocr_upload",
    current_stage: "ocr_upload",
    stage_detail: "OCR provider transport Starting...",
  };
  const presentation = resolveDisplayedStagePresentation(job, { items: [] });
  assertEqual(presentation.stageKey, "ocr", "OCR upload stage");
  assertEqual(presentation.progressText, "", "OCR upload has no fabricated progress text");
  assertEqual(presentation.progressCurrent, null, "OCR upload has no fabricated current");
  assertEqual(presentation.progressTotal, null, "OCR upload has no fabricated total");
  assertEqual(presentation.progressIndeterminate, false, "OCR upload has no fabricated progress state");
}

function checkOcrRealPageProgressIsDeterminate() {
  const job = {
    status: "running",
    stage: "ocr_processing",
    current_stage: "ocr_processing",
    stage_detail: "OCR Subtask：Paddle Parsing file...",
    progress_current: 9,
    progress_total: 24,
  };
  const presentation = resolveDisplayedStagePresentation(job, { items: [] });
  assertEqual(presentation.progressText, "No. 1 9/24 Page", "OCR real page text");
  assertEqual(presentation.progressIndeterminate, false, "OCR real page is determinate");
}

function checkOcrInternalStagesUseDistinctAnimationKeys() {
  const cases = [
    ["ocr_upload", "ocr_upload"],
    ["ocr_processing", "ocr_processing"],
    ["ocr_result_ready", "ocr_result_ready"],
    ["normalizing", "ocr_normalizing"],
  ];
  for (const [stage, visualStageKey] of cases) {
    const presentation = resolveDisplayedStagePresentation(
      {
        status: "running",
        stage,
        current_stage: stage,
        stage_detail: stage,
      },
      { items: [] },
    );
    assertEqual(presentation.visualStageKey, visualStageKey, `${stage} visual stage`);
  }
}

function checkOcrResultReadyStaysInOcrStage() {
  const job = {
    status: "running",
    stage: "ocr_result_ready",
    current_stage: "ocr_result_ready",
    stage_detail: "OCR provider Results are ready，Downloading original bundle",
  };
  const presentation = resolveDisplayedStagePresentation(job, { items: [] });
  assertEqual(presentation.stageKey, "ocr", "OCR result ready stage");
  assertEqual(presentation.detail, "OCR Results are ready", "OCR result ready detail");
}

function checkOcrUploadWaitingDoesNotLookQueued() {
  const job = {
    status: "running",
    stage: "ocr_upload",
    current_stage: "ocr_upload",
    stage_detail: "OCR Subtask：Paddle Task received，Waiting in line",
  };
  const presentation = resolveDisplayedStagePresentation(job, { items: [] });
  assertEqual(presentation.stageKey, "ocr", "OCR upload waiting stage");
  assertEqual(presentation.visualStageKey, "ocr_upload", "OCR upload animation stage");
  assertEqual(presentation.label, "No. 1 1/4 Step · Upload", "OCR upload waiting label");
  assertEqual(presentation.detail, "Uploading... PDF", "OCR upload waiting detail");
}

function checkTranslationSubstageOrderDoesNotPreferBatchWhenReviewing() {
  const job = {
    status: "running",
    stage: "continuation_review",
    current_stage: "continuation_review",
    stage_detail: "Evaluating the hurdle jump/Continuous segment across pages，No. 1 3/9 Page",
    progress_current: 3,
    progress_total: 9,
  };
  const presentation = resolveDisplayedStagePresentation(job, { items: [] });
  assertEqual(presentation.stageKey, "translate", "Continuation review remains translate stage");
  assertEqual(presentation.label, "No. 1 2/4 Step · High jump/Page-level judgment", "Continuation review label wins");
  assertEqual(presentation.progressText, "No. 1 3/9 Page", "Continuation review keeps page progress");
}

function checkCompletedStageHasDoneKeyAndNoProgressTextRequirement() {
  const job = {
    status: "succeeded",
    stage: "finished",
    current_stage: "finished",
    stage_detail: "Completed，You can download the results",
    progress_current: 12,
    progress_total: 12,
  };
  const presentation = resolveDisplayedStagePresentation(job, { items: [] });
  assertEqual(presentation.stageKey, "done", "Completed stage");
  assertEqual(presentation.label, "Complete", "Completed label");
}

function checkFailedStageUsesCanonicalSummary() {
  const job = {
    status: "failed",
    stage: "rendering",
    current_stage: "rendering",
    stage_detail: "Rendering phase failed",
    failure: {
      summary: "Typst Rendering failed：Page 9 Text overflow",
    },
  };
  const presentation = resolveDisplayedStagePresentation(job, { items: [] });
  assertEqual(presentation.stageKey, "failed", "Failed stage");
  assertEqual(presentation.label, "Failure", "Failed label");
  assertEqual(presentation.detail, "Task failed，Please see details", "Failed detail uses canonical summary");
}

function checkRunningFinishedStageStaysInRenderUntilTerminal() {
  const job = {
    status: "running",
    stage: "finished",
    current_stage: "finished",
    stage_detail: "Task completed",
  };
  const presentation = resolveDisplayedStagePresentation(job, { items: [] });
  assertEqual(presentation.stageKey, "render", "Running finished transition stays render");
  assertEqual(presentation.label, "No. 1 3/4 Step · Rendering", "Running finished transition label");
}

function checkStartupStageUsesWorkflowContext() {
  const cases = [
    ["ocr", "ocr", "No. 1 1/4 Step · OCR Analysis"],
    ["translate", "translate", "No. 1 2/4 Step · Translation"],
    ["render", "render", "No. 1 3/4 Step · Rendering"],
  ];
  for (const [workflow, expectedStageKey, expectedLabel] of cases) {
    const presentation = resolveDisplayedStagePresentation(
      {
        status: "running",
        workflow,
        job_type: workflow,
        stage: "startup",
        current_stage: "startup",
        stage_detail: `${workflow} worker 已启动`,
      },
      { items: [] },
    );
    assertEqual(presentation.stageKey, expectedStageKey, `${workflow} startup stage`);
    assertEqual(presentation.label, expectedLabel, `${workflow} startup label`);
  }
}

function checkRenderPrepareDoesNotLookLikeOcr() {
  const presentation = resolveDisplayedStagePresentation(
    {
      status: "running",
      workflow: "render",
      stage: "render_prepare",
      current_stage: "render_prepare",
      stage_detail: "Begin preparing for the pure rendering phase",
    },
    { items: [] },
  );
  assertEqual(presentation.stageKey, "render", "Render prepare stage");
  assertEqual(presentation.label, "No. 1 3/4 Step · Get ready", "Render prepare label");
}

function checkSelectedFutureStageUsesSelectedAnimation() {
  const visualStageKey = resolveVisualStageKeyForSnapshot(
    {
      stageKey: "ocr",
      visualStageKey: "ocr_processing",
    },
    "translate",
  );
  assertEqual(visualStageKey, "translate", "Manual selected stage animation");
}

function checkHistoricalOcrProgressCanBeRecoveredFromEvents() {
  const progressByKey = collectStageProgressByKey(
    {
      status: "succeeded",
      stage: "finished",
      current_stage: "finished",
      stage_detail: "Task completed",
    },
    {
      items: [
        {
          stage: "ocr_processing",
          event_type: "stage_progress",
          stage_detail: "OCR Subtask：Paddle Parsing file...",
          progress_current: 15,
          progress_total: 22,
        },
        {
          stage: "translating",
          event_type: "stage_progress",
          stage_detail: "Translating the body text，No. 1 2/9 Batch",
          progress_current: 2,
          progress_total: 9,
        },
      ],
    },
  );
  assertEqual(progressByKey.ocr.progressText, "No. 1 15/22 Page", "Historical OCR progress text");
  assertEqual(progressByKey.translate.progressText, "No. 1 2/9 Batch", "Historical translate progress text");
}

function checkFormalEventContractProgressUnits() {
  const progressByKey = collectStageProgressByKey(
    {
      status: "running",
      stage: "rendering",
      current_stage: "rendering",
      stage_detail: "Rendering",
    },
    {
      items: [
        {
          user_stage: "ocr",
          stage: "ocr_processing",
          substage: "provider_processing",
          stage_detail: "Paddle Parsing file...",
          event_type: "stage_progress",
          progress_unit: "page",
          progress_current: 12,
          progress_total: 34,
        },
        {
          user_stage: "translate",
          stage: "translating",
          stage_detail: "Translating",
          event_type: "stage_progress",
          progress_unit: "batch",
          progress_current: 8,
          progress_total: 42,
        },
        {
          user_stage: "render",
          stage: "rendering",
          stage_detail: "Rendering",
          event_type: "stage_progress",
          progress_unit: "page",
          progress_current: 18,
          progress_total: 34,
        },
      ],
    },
  );
  assertEqual(progressByKey.ocr.progressText, "No. 1 12/34 Page", "Formal OCR page progress");
  assertEqual(progressByKey.translate.progressText, "No. 1 8/42 Batch", "Formal translate batch progress");
  assertEqual(progressByKey.render.progressText, "No. 1 18/34 Page", "Formal render page progress");
}

function checkOcrZeroPageProgressIsVisibleIndeterminate() {
  const progressByKey = collectStageProgressByKey(
    {
      status: "running",
      stage: "ocr_processing",
      current_stage: "ocr_processing",
      stage_detail: "Paddle Parsing file...，No. 1 0/33 Page",
    },
    {
      items: [
        {
          user_stage: "ocr",
          stage: "ocr_processing",
          substage: "provider_processing",
          stage_detail: "Paddle Parsing file...，No. 1 0/33 Page",
          event_type: "stage_progress",
          progress_unit: "page",
          progress_current: 0,
          progress_total: 33,
        },
      ],
    },
  );
  assertEqual(progressByKey.ocr.progressText, "OCR Processing，Together 33 Page", "OCR zero page progress text");
  assertEqual(progressByKey.ocr.indeterminate, true, "OCR zero page indeterminate progress");
  assertEqual(progressByKey.ocr.visualStageKey, "ocr_processing", "OCR zero page animation stage");
}

function checkPageProgressBeatsLaterStepProgress() {
  const progressByKey = collectStageProgressByKey(
    {
      status: "running",
      stage: "translating",
      current_stage: "translating",
      stage_detail: "OCR Complete，Start translating",
    },
    {
      items: [
        {
          user_stage: "ocr",
          stage: "ocr_processing",
          stage_detail: "Paddle Parsing file...，No. 1 4/9 Page",
          progress_unit: "page",
          progress_current: 4,
          progress_total: 9,
        },
        {
          user_stage: "ocr",
          stage: "normalizing",
          stage_detail: "OCR Complete，Start standardizing",
          progress_unit: "step",
          progress_current: 9,
          progress_total: 9,
        },
      ],
    },
  );
  assertEqual(progressByKey.ocr.progressText, "No. 1 4/9 Page", "OCR page progress beats later step progress");
}

function checkCompletedOcrPageProgressBeatsPartialPageProgress() {
  const progressByKey = collectStageProgressByKey(
    {
      status: "succeeded",
      stage: "finished",
      current_stage: "finished",
      stage_detail: "Task completed",
    },
    {
      items: [
        {
          user_stage: "ocr",
          stage: "ocr_processing",
          stage_detail: "Paddle Parsing file...，No. 1 28/33 Page",
          progress_unit: "page",
          progress_current: 28,
          progress_total: 33,
        },
        {
          user_stage: "ocr",
          stage: "ocr_result_ready",
          stage_detail: "Paddle Parsing file...，No. 1 33/33 Page",
          progress_unit: "none",
          progress_current: 33,
          progress_total: 33,
        },
      ],
    },
  );
  assertEqual(progressByKey.ocr.progressText, "No. 1 33/33 Page", "Completed OCR progress beats partial page progress");
}

function checkFormalCurrentEventWinsStageAndUnit() {
  const presentation = resolveDisplayedStagePresentation(
    {
      status: "running",
      stage: "translating",
      current_stage: "translating",
      stage_detail: "Translating",
    },
    {
      items: [
        {
          user_stage: "translate",
          stage: "continuation_review",
          substage: "continuation_review",
          stage_detail: "High jump/Page-level judgment",
          event_type: "stage_progress",
          progress_unit: "page",
          progress_current: 4,
          progress_total: 18,
        },
      ],
    },
  );
  assertEqual(presentation.stageKey, "translate", "Formal translate substage");
  assertEqual(presentation.progressText, "No. 1 4/18 Page", "Formal translate page unit");
}

function checkTranslateProgressTextFallbackParsesStageDetail() {
  const presentation = resolveDisplayedStagePresentation(
    {
      status: "running",
      stage: "translating",
      stage_detail: "Completed stage 1 1292/5216 Machine translation（Recent pages: 132）",
      progress_unit: "batch",
      progress_current: 1292,
      progress_total: 5216,
    },
    { items: [] },
  );
  assertEqual(presentation.stageKey, "translate", "Translate stage detail fallback stage");
  assertEqual(presentation.progressText, "No. 1 1292/5216 Batch", "Translate stage detail fallback progress text");
  assertEqual(presentation.progressCurrent, 1292, "Translate stage detail fallback current");
  assertEqual(presentation.progressTotal, 5216, "Translate stage detail fallback total");
}

function checkRenderZeroPageProgressShowsUsefulText() {
  const presentation = resolveDisplayedStagePresentation(
    {
      status: "running",
      stage: "rendering",
      stage_detail: "Start rendering translation PDF",
    },
    {
      items: [
        {
          user_stage: "render",
          stage: "rendering",
          stage_detail: "Start rendering translation PDF",
          progress_unit: "page",
          progress_current: 0,
          progress_total: 533,
        },
      ],
    },
  );
  assertEqual(presentation.stageKey, "render", "Render zero page stage");
  assertEqual(presentation.progressText, "Rendering，Together 533 Page", "Render zero page progress text");
  assertEqual(presentation.progressCurrent, 10, "Render zero page composite current");
  assertEqual(presentation.progressTotal, 100, "Render zero page composite total");
}

checkOcrPresentationUsesPageProgress();
checkOcrPresentationIgnoresFutureStageEvents();
checkOcrPresentationFallsBackToJobProgress();
checkTranslatePresentationUsesBatchProgressWhenDetailMentionsOcr();
checkTranslatePresentationIgnoresOcrEvents();
checkContinuationReviewUsesPageProgress();
checkPagePoliciesUsePageProgress();
checkTranslateUsesLatestSubstageProgress();
checkTranslateUsesLatestProgressfulEvent();
checkOcrPercentProgressDoesNotLookLikePages();
checkOcrUploadWithoutProgressDoesNotFabricateSteps();
checkOcrRealPageProgressIsDeterminate();
checkOcrInternalStagesUseDistinctAnimationKeys();
checkOcrResultReadyStaysInOcrStage();
checkOcrUploadWaitingDoesNotLookQueued();
checkTranslationSubstageOrderDoesNotPreferBatchWhenReviewing();
checkCompletedStageHasDoneKeyAndNoProgressTextRequirement();
checkFailedStageUsesCanonicalSummary();
checkRunningFinishedStageStaysInRenderUntilTerminal();
checkStartupStageUsesWorkflowContext();
checkRenderPrepareDoesNotLookLikeOcr();
checkSelectedFutureStageUsesSelectedAnimation();
checkHistoricalOcrProgressCanBeRecoveredFromEvents();
checkFormalEventContractProgressUnits();
checkOcrZeroPageProgressIsVisibleIndeterminate();
checkPageProgressBeatsLaterStepProgress();
checkCompletedOcrPageProgressBeatsPartialPageProgress();
checkFormalCurrentEventWinsStageAndUnit();
checkTranslateProgressTextFallbackParsesStageDetail();
checkRenderZeroPageProgressShowsUsefulText();

console.log("status presentation smoke passed");
