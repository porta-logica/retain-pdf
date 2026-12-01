> English translation of [frontend/web/guide/book-detail.md](../../../../../frontend/web/guide/book-detail.md). The Chinese original is authoritative.

# Book Details

![Translate a book, check progress](../../../../../frontend/web/guide/images/book-detail/translate-progress.webp)

Click on a book on the bookshelf to open its details. Newly submitted books will automatically open to the "Progress" page.

| What you want to do | Click here |
|---|---|
| Read the original text alongside the translation | Click the icon on the left ![Compare reading](../../../../../frontend/web/guide/icons/read-compare.svg) **Compare Reading** |
| Download the translation as a PDF, Word document, or Markdown file | Click the icon in the bottom left ![Download](../../../../../frontend/web/guide/icons/download.svg) **Download Files** |
| See how far the translation has progressed | The "Progress" page |
| Encounter an error | The error card on the "Progress" page. Click "Resume" as instructed. |
| Try a different model to translate the book | "Progress" -> Click the "Retranslate" icon ( ![Retranslate](../../../../../frontend/web/guide/icons/redo.svg) ) next to the "Text Translation" step -> **Retranslate** |
| Translate only a specific chapter | "Progress" -> **Translate the Whole Book** |
| See how much you've spent | **Cost** in the "Overview" section |
| Delete the book | At the bottom of the "Overview" section |

<details>
<summary>What's on each page?</summary>

![Book details](../../../../../frontend/web/guide/images/book-detail/book-detail.jpg)

## Left Side

- ![Compare reading](../../../../../frontend/web/guide/icons/read-compare.svg) **Compare Reading**: View the original text and translation side-by-side (see [Reading](reader.md)). Books that have only had OCR performed are labeled "View OCR." Books that have not been processed are labeled "Read Original."
- ![View original](../../../../../frontend/web/guide/icons/read-original.svg) **View Original**: View only the original PDF.
- ![Download](../../../../../frontend/web/guide/icons/download.svg) **Download Files**:

  | Button | Downloads |
  |---|---|
  | Original | Original PDF |
  | MD | A zip file containing the original text, translation, bilingual Markdown files, and images. |
  | Translation | Translation PDF |
  | Compare | PDF with the original text and translation side-by-side. |
  | Word | Word document |

  Files that have not yet been generated will be grayed out. The gear icon next to "Download Files" is for export settings, which control the clarity of the background image in the Word document (Standard / Clear / Highest). This does not affect the text.

## Overview

- Page count, file size, and date added.
- **Translate**: Current status. Click to go to the "Progress" page.
- **Cost**: An estimate of the total translation cost for this book, such as "Approximately ¥0.85." This is based on the publicly listed prices of the service providers. The actual charge will be based on the service provider's invoice. See [Usage](usage.md) for the algorithm.
- **Collection**: Add the book to a [Collection](collections.md).
- **Reading Status**: Unread / In progress / Completed.
- **Translation Version**: Only appears if the book has been translated more than once.
  - "Automatic (Latest)": Reads the latest translation for each page. New translations will automatically be displayed.
  - Select a specific version: This will make that version the default. You will still be prompted with "New version available" if a new version is generated. Click "Switch to Latest" to switch.
  - "Rename, Hide": You cannot delete versions; you can only hide them.
- **Delete this book**: Deletes the book, along with its tasks and files. This action cannot be undone.

## Progress

The translation process consists of five steps: **Document Preparation -> OCR Recognition -> Text Translation -> Layout Reconstruction -> Completion**. Each step shows the status: "Processing," "Completed," or "Failed." If you reuse previous OCR results, the second step will display "OCR Reused."

During the translation process, you can:

- Click **Real-time Translation** to start viewing the translated text page by page in the reading view, even before the entire translation is complete (see [Reading](reader.md#View real-time translation while translating)).
- Click the "Cancel" button to stop the process. Completed steps will be saved, and you can resume from where you left off.

The "Progress Details" section provides information about errors, activities, and **Usage for this task** (how many tokens were used, and the estimated cost). When using an Agent for translation, you will also see the "Editor" section, which shows the agent's working process.

## Files

This section lists all files for the book, grouped by original files, OCR and structured data, translation and reading, and diagnostics and reports. You can view and download each file. The "Debug Files" are only useful for troubleshooting.

## Quality

This section shows the results of automatic checks after translation. If there are issues, the title will be marked with "N issues to review."

- **Automatic Check**: Issues found in the translation, categorized as major, minor, or trivial.
- **Proofreading**: Indicates how many issues were accepted or rejected during proofreading.
- **Layout**: Indicates any layout problems, such as text that cannot be displayed, text that is too small, or formulas that have not been rendered correctly.
- **Omissions**: Indicates which parts of the text were not translated.

You can expand each row to view the details. Each issue has a "Rewrite this section" option, which opens a window where you can manually edit the text or click "Retranslate this section." After making changes, click **Re-layout** to update the translation PDF.

You can see the same issues more clearly in the reading view (see [Reading](reader.md) -> "Pending Issues").

## Terminology

This section lists the identified fields, terms, and translations, translation conflicts, and style rules for the book. Each term is marked with its handling method: locked translation, original text preserved, free translation, or generic term.

Click **Save as my glossary** to save the terms from this book as your own [Glossary](glossaries.md), which you can then use when translating other books.

If there are no terms listed, retranslating the book using "Unified Terminology" or "Proofread" will generate a list of terms.

## History

This section provides a record of each processing step, including what was done, which pages were processed, how long it took, and which model was used. For failed attempts, it also includes the reason for the failure (which can be expanded to view the original error message).

</details>

<details>
<summary>What to do if there's an error?</summary>

## What to do if there's an error?

If a task fails, the "Progress" page will display an error message card that explains the problem and indicates whether "Retrying may be helpful" or "Retrying will not resolve the issue."

**Retrying is generally helpful for:** Temporary errors on the service provider's side, timeouts, rate limiting, network connectivity issues, or failure to generate a PDF. Click the "Resume" button in the status bar:

| Button | Meaning |
|---|---|
| Resume layout | The translation is complete; only regenerate the PDF (no charge). |
| Resume translation | Translate only the parts that have not been translated yet. |
| Resume from checkpoint | Continue from where the process was stopped. |
| Restart OCR | If OCR failed, restart the recognition process from the beginning. |

If the button is grayed out, it means that the process cannot be resumed, and the reason will be indicated, such as "This model's interface does not support resuming" or "May incur duplicate charges."

**Retrying will not resolve the issue for:**

| Error | What to do |
|---|---|
| Credentials rejected | The API key is incorrect or expired. Click "Go to Settings to change Key" in the card, change the key, and then continue. |
| Insufficient balance or quota | Add funds or change your plan on the service provider's website and then continue. |
| Problem with the file itself | The PDF may be corrupted. Try a different file. |

There is also a "Copy diagnostic information" option on the card. If you cannot resolve the issue yourself, send this information to the developer.

If the OCR service provides unclear results, you will be asked to choose how to proceed: either bind the completed task from the other side, or resubmit the OCR (which may incur duplicate charges).

</details>

<details>
<summary>Retranslating and archiving books</summary>

## Retranslating

If you are not satisfied with the translation, you can try a different model or method to translate the book again:

1. Go to the "Progress" page and click the "Retranslate" icon ( ![Retranslate](../../../../../frontend/web/guide/icons/redo.svg) ) next to the "Text Translation" step.
2. Choose a translation method (use the original method / standard / unified terminology / proofread) and a model. If you have multiple models saved in the [Credentials](credentials.md#Model) section, the estimated cost will be displayed next to each model (e.g., "Approximately ¥2–3"), and it will also indicate the "original model" and the "most cost-effective" option.
3. Click "Start."

The new translation will not replace the old one. You can compare the two versions in the "Compare Versions" section of the reading view or switch back to the old version in the "Overview -> Translation Version" section.

You can also find the following options in the same location:

- **Re-layout**: Only regenerates the PDF (no charge) and can change the rendering engine.
- **Re-OCR**: Re-recognizes the text. After re-recognition, the new results will be used in the translation.
- **Translate from the beginning**: Only available when the translation process has been stopped. This will re-translate the entire book, and the cost will be recalculated.

## Archiving Books

Books that have been added to the bookshelf but have not yet been processed are labeled "Archived." Open the details of the book and go to the "Progress" page, click **Translate the Whole Book**; if you only want to translate specific pages, open the "Specify Page Numbers" option first. You can also click "Only do OCR."

</details>