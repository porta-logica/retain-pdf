> English translation of [docs/ops/planning/reader-ask/20261130-回答出处-前端.md](../../../../../../docs/ops/planning/reader-ask/20261130-回答出处-前端.md). The Chinese original is authoritative.

# Source: Frontend Integration (2026-11-30)

This integrates with the [precise sentence-level source attribution](20261130-Accurately%20citing%20the%20source%20of%20each%20sentence.md) (backend #264 merged). When the AI controls the reading process, the `original` text has "⟨n⟩" marked before each sentence. In the answer, it's written as "[[p012-b0003#2]]" (sentence 2), "[[p012-b0003#2-4]]" (several sentences), or "[[p012-b0003]]" (entire paragraph).

## What was done

- **Question Window** (`packages/ask`):
- The `remarkAnswerCitations` remark plugin replaces "[[…]]" with superscripts: numbered 1, 2, 3 within a single answer, based on the order of appearance; it doesn't change inline code or existing links;
- Source lookup is delegated to the host (`AskWindow`'s `citations.resolve`): requests are batched, with a maximum of 50 at a time; each source is checked only once, and if it fails, it's retried later;
- Hover card: displays the page number, sentence number (for "entire paragraph"), the host's thumbnail, highlights the corresponding sentences in the `original` text (with some context on either side), and highlights the entire translated paragraph (if a translation is available);
- Clicking the superscript passes the information to the host (`citations.open`); if the source is not found (`found` is false), it displays the text normally; if the host doesn't provide the source, it only shows the superscript number.
- **Reader Page** (`packages/reader`):
- `ReaderAskPort.citations(jobId, refs)` is used to perform the lookup, which is then replaced with `ReaderCitation`;
- Clicking the superscript jumps to that section (`jumpToBlock`), highlighting the corresponding sentences for a few seconds on the page containing the `original` text;
- The thumbnail in the hover card is drawn using `RegionCanvas` on the page containing the `original` text, and the corresponding sentences are highlighted;
- The page size is initially determined based on paragraph data and metadata; if not available, it queries pdf.js;
- Notes: Notes saved from the answer preserve the "[[…]]" notation, display them as superscripts, and clicking them jumps to the corresponding location.
- **Web Interface:** `features/reader/domain/reader-citations-port.ts` handles the `GET /jobs/:job_id/reader/citations` request (using the generated `getReaderCitations` function, with `client_name` and `query` added by backend #265).
- **Demo Mode:** `platform/mock/reader-citations.ts` implements sentence splitting and line-based highlighting according to the backend rules. The demo answer includes three correct sources and one incorrect source.

## What was not done

- Incorrect sources in notes are not checked; they are displayed as superscripts, but clicking them does nothing.
- The `translation` section is not highlighted (the backend only provides highlighting for the `original` text); clicking a superscript while only viewing the `translation` section jumps to the corresponding section in the `original` text.
- When exporting to Markdown or copying the answer, "[[…]]" is included as is.
