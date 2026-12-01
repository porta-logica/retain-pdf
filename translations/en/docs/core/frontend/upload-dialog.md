> English translation of [docs/core/frontend/upload-dialog.md](../../../../../docs/core/frontend/upload-dialog.md). The Chinese original is authoritative.

# Upload Dialog (Adding PDF)

2026-11-20 User design: Only a tab bar at the top, a draggable file selection area in the middle that only displays the PDF name, and a row of buttons at the bottom for selecting the model, mode (normal/agent), and page range.
When a selection is made, the corresponding effects are applied to the file, like enchantments in a game, creating a layered effect.
2026-11-21 Added: Use icons for different models (logos of each company), and allow users to choose which OCR service to use for this upload, also displaying the logos of each service.

## From Top to Bottom

1. **Top:** A tab bar with "Translate / OCR Only," a close button in the top right corner. The title "Add PDF" is only read by screen readers (`IngestDialog.tsx`, `WorkflowPanel.tsx`).
2. **Middle Area** (`components/upload/UploadDropzone.tsx`):
   - Empty state: Only shows an upload icon. When a file is dragged in, the entire area highlights, and the icon subtly moves up and down. The original tooltip (click to select or drag here, max 512MB, page limit) is only displayed as a hover tip and for screen readers.
   - File Selected: Changes to a card displaying only the filename (`EnchantedFile.tsx`). When uploading, the card subtly "breathes," and a progress bar appears at the bottom of the area.
   - Upload Status (uploading, validation failed, etc.): Only for screen readers; errors are displayed in an error message below the area. Estimated cost is displayed below the area.
3. **Bottom** (`ProcessingChoicePanel.tsx` + `UploadEnchantControls.tsx`):
   - First row: Four "enchantment" buttons (the "OCR Only" option only has OCR and page number options):
     - **Model:** Opens a list of saved connections (one for each service provider's default model and one for "other models"), with the default model from the settings listed first. Buttons and each item are preceded by the logo of the corresponding provider (`brand-logos.ts`: first identifies the family by model name, then by API address if the family is not recognized, and uses a generic icon if the provider cannot be identified). Only applies to this upload: The `uploadModel` state is stored in the workflow view, not locally. When submitting, this connection (address, model, key, protocol, and depth) is added to the translation field. If a key is included, `credential_ref` is not included (`withUploadModel` in `payload-assembly`). For the "translate entire book" option, the `buildTranslateJobConfig` function is not called.
     - **Normal / Agent:** The same setting as the "Quality" option (`Agent = refined`, `normal = standard`; if "unified terminology" is selected, the "normal" option is automatically selected). When "Agent" is selected, a tooltip appears: "Quality will be significantly improved, but the speed will be much slower, and more tokens will be consumed." The main button text changes to "Agent Translation."
     - **OCR:** PaddleOCR / MinerU / GLM-OCR, each with its logo. The default option is marked, and the other options are grayed out if they are not configured (no token set). The `ocrReadyFor` check determines if the token is available (either a user-provided token or a token from the configured service or a credential library reference), or if it's a GLM-OCR key used for translation.  The `uploadOcr` state is used; selecting the default option is equivalent to not selecting any option. When submitting, `collectRunPayload` passes this to `readSubmitValues`, which then uses the selected provider and its token (credential library references are only valid for the configured provider; switching providers does not carry over the token). The maximum file size and number of pages are also determined by the selected provider. The "translate entire book" and "OCR only" options do not use this setting.
     - **Page Range:** Opens a field to enter the start and end pages, or "all pages." After the upload is complete, it automatically fills in "1 to last page," which is also considered "all pages" (the total number of pages is stored in the `uploadedPageCount` state in the upload view).
   - Second row: More options (glossary, translation quality levels, typesetting engine, tables), a "favorite" button, and the main button.
     - **Tables** (2026-11-22, experimental): Preserves the original text (default, no field is sent) / Translates the table (sends `translation.tables = "translate"`). After the main text is translated, the agent translates each table individually, only translating tables with text layers. The translated text is only available in the reading view (Markdown view, copy on hover). The table in the translated PDF remains the original text. The tokens used for table translation are recorded in the usage page under "Table Translation." Other preferences are stored locally (in `workflow-preferences.ts` as `tableTranslation`) and mapped in `workflow/payload.ts` as `tableTranslationFields`.
   - Pressing Esc in the small panel only closes the panel, not the dialog.
   - The selected model and OCR settings only apply to this upload: Opening a new upload dialog (opening the dialog) returns to the settings (`upload-choices.ts`'s `resetUploadChoices`).

## Enchantment Effects (`EnchantedFile.css`)

Each effect corresponds to a layer, and the more effects applied, the brighter the gold glow around the card becomes (`data-level` 0-4):

| Selected | Card Display |
|---|---|
| Different Model | A mark in the top right corner: the logo of the model + short name |
| Different OCR | A badge with the logo of the OCR service embedded in the top right corner of the file icon, with a slowly sweeping golden scan line across the icon |
| Agent | A slowly rotating gold halo around the card, with a few star points, and a small robot icon in the bottom right corner |
| Limited Page Range | Two overlapping pages in the back of the card, with a bookmark with the page number hanging from the bottom left corner |

Each effect adds a line of light sweeping from left to right (only once), and the marks and badges are applied like stamps. If the "disable animations" option is enabled, none of these effects are displayed.
The colors used are only the theme's `--gold` and `--accent`, and the outer circle of the selected button at the bottom is also the same shade of gold.

Styles: `UploadGuide.css` (skeleton), `UploadEnchantControls.css` (bottom buttons, small panel), `EnchantedFile.css` (card and effects).