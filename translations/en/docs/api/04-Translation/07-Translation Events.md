> English translation of [docs/api/04-翻译/07-翻译事件.md](../../../../../docs/api/04-翻译/07-翻译事件.md). The Chinese original is authoritative.

# Translation Events

Translation events are exposed through a unified job events API:

```http
GET /api/v1/jobs/{job_id}/progress/events
```

## Common Substages

- `translation_prepare`
- `domain_inference`
- `page_policies`
- `continuation_review`
- `translation_batches`
- `garbled_repair`
- `translation_review`

## Event Example

```json
{
  "seq": 120,
  "display_stage": "translation",
  "stage": "translating",
  "substage": "translation_batches",
  "lane": "main",
  "event_type": "progress",
  "progress": {
    "unit": "batch",
    "current": 789,
    "total": 5216,
    "percent": 15.1
  },
  "stage_detail": "Translating batch 789 out of 5216"
}
```

## Frontend Rules

- The main translation progress is displayed when `display_stage=translation` and `lane=main`.
- `progress.unit` can be `batch`, `page`, `item`, or `step`; display the value returned.
- `stage_detail` is for human-readable text only.
- Backend pre-rendering events will have `display_stage=render` and `lane=background`; do not override the main translation state.

## Service Provider Rate Limiting and Retries

When a translation request is rate-limited by the service provider (429 / 529 / 503), the event stream will include a pair of "start waiting / finished waiting" progress events. The task details `stage_snapshot.upstream_wait` will appear during the waiting period. All four request paths report this: regular translation (using the shared request layer `request_chat_content`), the Anthropic protocol request for the translation agent, the OpenAI protocol agent (also using the shared request layer), and the Rust model executor (`RETAIN_MODEL_EXECUTOR_*`).  See the description in [Event Overview](../02-Progress%20Events/01-Event%20Overview.md#服务商限流等待事件2026-11-23).

## Checkpoints Not Reusable, Translated Pages Discarded (2026-11-26)

When retrying a task, the worker attempts to resume translation using the checkpoint from the previous task. If the checkpoint is incompatible with the current task (e.g., the source text has changed, or the parameters, rules, glossary, model, engine, or page range have changed), the translated pages are discarded, and the translation restarts from the beginning. An additional `event_type=progress` event is added to the event stream (without modification):

- `stage=translating`, `substage=checkpoint_resume`, with no progress numbers.
- `payload.observation.resume_checkpoint_discarded = {"source_attempt_id": "<previous task>", "reason": "<reason>"}`. The `reason` can be one of the following: `document_changed` (the normalized document has changed), `source_pdf_changed` (the source PDF used for OCR has changed), `parameters_changed` (the translation parameters have changed), or `fingerprint_changed` (other).
- `message` such as "The translation checkpoint from the previous task cannot be reused (translation parameters have changed: mode, rules, glossary, model, engine, or page range). Translated pages have been discarded, and the translation will restart from the beginning."

In the worker's event file, this event has a level of `warning`. When determining this, read `payload.observation.resume_checkpoint_discarded` and do not look at the `level` or `message`.
Changes to domain identification results or fixed translations from the directory agent will **not** cause the checkpoint to be discarded (this used to happen). See `backend/translation/retainpdf_translation/workflow/checkpoint/identity.py`.