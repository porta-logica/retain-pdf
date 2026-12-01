> English translation of [frontend/web/guide/glossaries.md](../../../../../frontend/web/guide/glossaries.md). The Chinese original is authoritative.

# Glossary

![Glossary](../../../../../frontend/web/guide/images/glossaries/glossaries.jpg)

Translate proper nouns according to your preferred translations.

1. ![Settings](../../../../../frontend/web/guide/icons/settings.svg) → ![Glossary](../../../../../frontend/web/guide/icons/glossary.svg) **Glossary** → **Open Glossary**
2. **New**, enter a name, **Add** rows to fill in the original term and its translation (or **Import File**)
3. Click **Save**
4. When [adding a PDF](ingest.md), select this glossary from the options in the lower left corner ![Options](../../../../../frontend/web/guide/icons/options.svg).

| What you want | How to do it |
|---|---|
| Import from Excel / CSV | **Import File**, first click "Download CSV Template" to see the format |
| Don't translate this term | Select "Keep Original Term" as the type |
| Term identified from a book | Book details "Glossary" page → **Save as my glossary** |

<details>
<summary>Detailed Explanation</summary>

Translate proper nouns according to your preferred translations. You can create multiple glossaries, such as "Quantum Chemistry Terms" or "Company Product Names," and select one to use during translation.

## Opening

**Settings → Glossary**, click "Open Glossary." The left side shows all glossaries, and the right side allows you to edit the selected one.

## Creating a Glossary

1. Click "New" on the left and enter a "Name."
2. Click "Add" to add a row and fill in each term.
3. Click "Save." You will be prompted to save if you leave without saving.

Each term:

| Field | What to enter |
|---|---|
| Original Term | The term in the original text, up to 200 characters |
| Translation | The translated term, up to 200 characters.  Can be left blank if the type is "Keep Original Term" |
| Note | A note for your reference, can be left blank |
| Context | The context in which this term is translated, can be left blank. The same original term can have different translations in different contexts. |
| Type | Keep Original: Do not translate; Fixed Translation: Must be translated this way; Preferred Translation: Try to translate this way |
| Match | Ignore Case / Exact / Regular Expression |

A glossary can contain up to 1000 terms. Checking the "Multiple Selection" box allows you to "Delete Selected" items; deleting the entire glossary requires confirmation, and the deletion is irreversible.

## Importing from a File

If you have an existing term list, click "Import File":

- Supports CSV, TSV, TXT, and XLSX formats, up to 2MB. Older `.xls` files must be saved as XLSX or CSV first.
- Click "Download CSV Template" to see the format. The columns are `source,target,note,level,match_mode,context`, or you can use Chinese headers: Original Term, Translation, Note, Type, Match, Context.
- If there are no headers, the first column is considered the original term, and the second column is considered the translation, and the third column is considered the note.
- In the "Type" column, "Do Not Translate" or "Keep" means "Keep Original Term," "Fixed Translation" or "Standard Translation" means "Fixed Translation," and anything else is considered a "Preferred Translation."
- You can preview the first 5 items before importing, and you can also manually specify which column represents which.
- Choose "Append and Merge" or "Replace Current Terms" for the "Import Method." Terms with the same original term and context are considered duplicates, and the later one will be used.
- Click "Parse and Import," then click "Save" to actually save the terms to the glossary.

If the file displays incorrectly, try changing the "File Encoding" from "Auto Detect" to GBK/GB18030 or UTF-8.

## Exporting

Click "Export" to download the glossary as a CSV file. The filename will be the glossary name.

## Using During Translation

When [adding a PDF](ingest.md#more-options), expand "More Options" and select a glossary from the "Glossary" section. It is not selected by default.

## Saving from a Book

For translated books, go to the book's details [Book Details](book-detail.md#术语) page, click "Glossary," and then "Save as my glossary" to save the terms identified in that book as a new glossary. You can then add, delete, or modify terms in that glossary.

</details>