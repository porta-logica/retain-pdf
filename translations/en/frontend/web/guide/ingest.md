> English translation of [frontend/web/guide/ingest.md](../../../../../frontend/web/guide/ingest.md). The Chinese original is authoritative.

# Adding PDFs

![Adding a PDF](../../../../../frontend/web/guide/images/ingest/add-pdf.webp)

1. Click the [+](../../../../../frontend/web/guide/icons/plus.svg) button.
2. Drag and drop the PDF file(s) into the designated area (you can upload multiple files at once).
3. Click the [Translate](../../../../../frontend/web/guide/icons/translate.svg) button for **direct translation**.

Make sure to enter your API key in the [Settings](credentials.md) section first. You can still upload PDFs without an API key, but they won't be translated.

| What you want | Click here |
|---|---|
| Only OCR (no translation) | Top: [OCR](../../../../../frontend/web/guide/icons/ocr.svg) **Only OCR** |
| Save for later | **Save Only** (will be marked as "Archived" on your bookshelf) |
| Better translation (slower, more expensive) | [Agent](../../../../../frontend/web/guide/icons/agent.svg) **Agent** |
| Try translating just a few pages | **All Pages** → Enter page numbers |
| Glossary, layout engine, translating tables | Bottom left: [Options](../../../../../frontend/web/guide/icons/options.svg) |

<details>
<summary>Meaning of each option</summary>

## Which translation method to use

The buttons below the box only apply to this specific upload; otherwise, the default settings will be used:

- **Model:** Which translation model to use.  The available models are those saved in the [Settings](credentials.md#model) section.
- **Normal:** Direct translation, the fastest and cheapest option.
- **Agent:**  First, the entire text is read to define terminology, then each page is translated and reviewed.  The quality is significantly better, but it's much slower and more expensive.  The initial reading process will take some time, and the progress will initially appear to be at 0.
- **OCR:** Which OCR engine to use.  The maximum number of pages per book for each engine is: PaddleOCR (999 pages), MinerU (600 pages), GLM-OCR (unlimited).
- **Page Numbers:** By default, all pages are translated. You can also specify a range of pages to translate.

## More Options

Click the [Options](../../../../../frontend/web/guide/icons/options.svg) button in the bottom left corner to expand the **Translation Options**:

![Translation Options](../../../../../frontend/web/guide/images/ingest/add-pdf-options.jpg)

- **Page Range:**  The starting and ending pages.  Leaving this blank means translating the entire book.
- **Glossary:** Select a [Glossary](glossaries.md) to use, which will translate proper nouns according to your defined translations.
- **Translation Quality:**  Normal; Consistent Terminology (reads the entire text first to define terminology before translating, which is more expensive - approximately 0.4 times the normal cost); Premium (same as "Agent").
- **Layout Engine:** The default is the new engine, which is usually sufficient. If the layout is not satisfactory, it will automatically revert to the older Typst engine.
- **Translate Tables (Experimental):**  Translates the main text first, then translates each table individually. This is only visible in the reading view; the tables in the translated PDF will remain in the original language.  Usage is tracked under "Table Translation" in the [Usage](usage.md) section.

When uploading multiple files, each file is processed in its entirety, and these options apply to each file individually.

## After Submitting

- For a single file: It will automatically open the [Details](book-detail.md) page, stopping at the "Progress" page.
- For multiple files: You can view the progress on your bookshelf or open the [Task Center](../../../../../frontend/web/guide/icons/task-center.svg) [Task Center](task-center.md).

You can close the window; the process will continue in the background, and you will be [notified](notify.md) when it's complete.

</details>