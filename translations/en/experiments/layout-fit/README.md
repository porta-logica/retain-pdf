> English translation of [experiments/layout-fit/README.md](../../../../../experiments/layout-fit/README.md). The Chinese original is authoritative.

# Layout Fit Lab

Current absolute path:

`/home/wxyhgk/tmp/Code/experiments/layout-fit`

Existing task data directory:

`/home/wxyhgk/tmp/Code/data`

Existing task directory:

`/home/wxyhgk/tmp/Code/data/jobs`

This directory is a layout experiment area, aiming to explore two capabilities:

1. Using `HTML/CSS` for text block layout fitting.
2. Using experimental results to assist `Typst` in selecting more appropriate font sizes, line heights, letter spacing, and paragraph parameters.

This is not a production code area. The short-term goal is to produce the methodology and experimental results, rather than directly integrating them into the main process.

## Current Minimal Workflow

Currently, do not re-run the entire process from upload, OCR, and translation.
In the current phase, only re-render and perform layout fitting experiments based on the existing data in `data/jobs/{job_id}`.

That is, experimenters should prioritize data from:

`/home/wxyhgk/tmp/Code/data/jobs/{job_id}`

A typical task directory usually contains:

- `source/`
  The original PDF.
- `ocr/`
  OCR and MinerU related outputs.
- `translated/`
  Translated intermediate outputs.
- `rendered/`
  Rendered results and Typst related outputs.
- `artifacts/`
  Downloadable outputs registered for external use.
- `logs/`
  Running logs.

The principles for the current experiment:

- Prioritize reusing existing results from `data/jobs`.
- Do not re-invoke MinerU.
- Do not re-invoke the large language model translation service.
- Do not modify files in the original job directory.
- If you need to generate experimental results, write them to `experiments/layout-fit/output/`.
- If you need to copy small samples, copy them to `experiments/layout-fit/fixtures/`.

The purpose of this approach is clear: first, verify whether different layout algorithms can render the same OCR/translation results better.

## Where to Find Key JSON Files

If you are performing layout, font, line height, and block fitting experiments, prioritize looking at the following files:

- Main OCR unified structure:
  `/home/wxyhgk/tmp/Code/data/jobs/{job_id}/ocr/normalized/document.v1.json`
- OCR unified structure documentation:
  `/home/wxyhgk/tmp/Code/backend/scripts/ocr/document_schema/README.md`
- OCR unified structure schema:
  `/home/wxyhgk/tmp/Code/backend/scripts/ocr/document_schema/document.v1.schema.json`
- OCR original provider result summary:
  `/home/wxyhgk/tmp/Code/data/jobs/{job_id}/ocr/mineru_result.json`
- OCR original unpacked content:
  `/home/wxyhgk/tmp/Code/data/jobs/{job_id}/ocr/unpacked/layout.json`
- OCR original content list:
  `/home/wxyhgk/tmp/Code/data/jobs/{job_id}/ocr/unpacked/content_list_v2.json`
- Translated page-level results:
  `/home/wxyhgk/tmp/Code/data/jobs/{job_id}/translated/page-XXX-deepseek.json`
- Domain context:
  `/home/wxyhgk/tmp/Code/data/jobs/{job_id}/translated/domain-context.json`
- Typst layout input and output:
  `/home/wxyhgk/tmp/Code/data/jobs/{job_id}/rendered/typst/book-overlays/book-overlay.typ`
  `/home/wxyhgk/tmp/Code/data/jobs/{job_id}/rendered/typst/book-overlays/book-overlay.pdf`
- Event stream:
  `/home/wxyhgk/tmp/Code/data/jobs/{job_id}/logs/events.jsonl`
- Task summary:
  `/home/wxyhgk/tmp/Code/data/jobs/{job_id}/artifacts/pipeline_summary.json`

## Which JSON File Should Be Prioritized During Experiments

When performing layout experiments, prioritize the following:

1. `document.v1.json`
   This is the standardized OCR source from the main pipeline and is most suitable for block-level layout fitting.
2. `translated/page-XXX-deepseek.json`
   Used to view the translated content of each page, including placeholders and translation results.
3. `book-overlay.typ`
   Used to see how Typst is actually applying parameters and layout.
4. `layout.json` / `content_list_v2.json`
   Only look at these when you need to trace back to the original OCR provider output; do not treat them as the main input for experiments.

In short:

- To study "how to layout blocks," look at `document.v1.json` first.
- To study "what the translated text is," then look at `translated/*.json`.
- To study "how Typst is actually laying out the content," then look at `book-overlay.typ`.

## What Should Newcomers Look At First

If you are new to this project, follow these steps:

1. Read this document:
   `/home/wxyhgk/tmp/Code/experiments/layout-fit/README.md`
2. Read the OCR unified structure documentation:
   `/home/wxyhgk/tmp/Code/backend/scripts/ocr/document_schema/README.md`
3. Choose a real task directory:
   `/home/wxyhgk/tmp/Code/data/jobs/{job_id}`
4. Open the following files first:
   - `ocr/normalized/document.v1.json`
   - `translated/page-001-deepseek.json`
   - `rendered/typst/book-overlays/book-overlay.typ`

This will give you a basic understanding of:

- What the OCR looks like after standardization.
- What the translated results look like.
- What input Typst uses and what layout it produces.

## Why This Directory Was Created Separately

The main project already has stable frontends, Rust APIs, Python pipelines, and Typst rendering.
However, questions like "how to choose the font size," "how to set the line height," and "how to make a text block fit as closely as possible within a target box" are fundamentally experimental questions and are not suitable for direct integration into production code.

Therefore, a separate experimental area has been created:

- It avoids polluting `backend/` and `frontend/`.
- It allows for rapid experimentation.
- It allows multiple ideas to coexist in parallel.
- Once the experiments are mature, stable parts can be moved back to the main pipeline.

## Directory Conventions

- `fixtures/`
  Contains experimental input data. It's recommended to use small, well-crafted samples rather than entire books.
- `html/`
  Contains HTML/CSS/JS layout experiment pages.
- `typst/`
  Contains Typst example files for comparison, used to compare HTML fitting results with Typst's current strategy.
- `scripts/`
  Contains automation scripts, such as parameter scanning, error scoring, and result summarization.
- `notes/`
  Contains conclusions from different stages, parameter records, failure cases, and future ideas.
- `output/`
  Contains local outputs, such as screenshots, scoring results, and debugging JSON. This directory is excluded from Git by default.

## Recommended Research Boundaries

Do not start by trying to "fully restore an entire PDF." Start with the smallest, most controllable problems.

Here's a recommended three-layer approach:

1. `text metrics`
   Focus only on the font size, line height, letter spacing, and paragraph width of a single text block.
2. `block layout`
   Make a text block fit as closely as possible within a given target box.
3. `page composition`
   Re-position multiple fitted blocks back onto a page and see if collisions, overflows, or order errors occur.

In the short term, the first two layers are the most important.

## Specific Problems to Explore

### 1. Font Size Fitting

Input:

- Text content
- Target width and height
- Font family
- Initial font size range

Output:

- Optimal font size
- The number of lines, total height, and overflow status at that font size.

### 2. Line Height Fitting

Input:

- Fixed font size
- Different candidate line heights

Output:

- Which line height is closest to the target box height?
- Does it cause single-line spacing, overflow, or excessive compression?

### 3. Letter Spacing and Paragraph Compression

Input:

- Fixed font size and line height
- Different letter spacing, word spacing, and paragraph spacing settings

Output:

- Whether the text can be made to fit closer to the target box without significantly impacting readability.

### 4. Typst Parameter Inference

The goal is not to replace Typst with HTML, but to use the results from HTML experiments to answer questions like:

- What font size is more suitable for this block?
- Should the line height be looser or tighter?
- In certain density conditions, are Typst's default parameters too conservative?

## Things to Avoid

The following should be avoided for now to prevent the problem from becoming too broad:

- Do not start by doing a full HTML re-layout of an entire PDF.
- Do not start by tackling complex text and image mixing.
- Do not start by creating a complete solution for tables, formulas, or floating figures.
- Do not directly modify the production rendering pipeline.
- Do not perform translation strategy experiments unrelated to layout.

## Recommended Input Samples

It is recommended to extract 5 to 10 block-level samples from existing tasks, covering the following types:

- A single paragraph.
- Two to three consecutive paragraphs.
- A heading.
- A paragraph with inline formulas.
- A paragraph with mixed English and Chinese.
- A dense, small-font paragraph.
- A sparse, large-font paragraph.

Each sample should ideally contain:

- The original text.
- The translated text.
- The coordinates and dimensions of the target box.
- Page width and height.
- The parameters currently used by Typst.
- A screenshot or reference image of the rendered result.

## Recommended Technical Approach

### Approach A: HTML as a Measurement Tool

Concept:

- Use the browser rendering engine to calculate the actual layout of text within a given width.
- Scan font sizes, line heights, and letter spacing.
- Select the set of parameters with the smallest error.

Advantages:

- Fast iteration.
- Easy visualization.
- Suitable for initial block-level experiments.

Disadvantages:

- Does not perfectly match Typst's rendering model.
- Can only serve as a "fitting reference" and not the final ground truth.

### Approach B: HTML to Assist Typst

Concept:

- First, use HTML to search for a reasonable range of parameters.
- Then, feed those parameters into a Typst example for secondary verification.

Advantages:

- More closely aligned with the actual production pipeline.
- Allows experimental results to be migrated back to the main system.

Disadvantages:

- More complex implementation.
- Slower debugging speed compared to pure HTML.

It is currently recommended to start with "Approach A" and then supplement it with "Approach B."

## The Minimal Closed-Loop System to Start With

1. Place 5 to 10 text block samples in `fixtures/`.
2. Write a minimal experiment page in `html/` that supports:
   - Input text.
   - Input target width and height.
   - Font switching.
   - Scanning font size, line height, and letter spacing.
3. Write a scoring script in `scripts/` that outputs:
   - Height error.
   - Width overflow status.
   - Number of lines.
   - Overflow status.
4. Record the best parameter distribution for each type of sample in `notes/`.
5. Create corresponding example files in `typst/` to compare the HTML fitting results with Typst's current strategy.

## Recommended Scoring Method

Do not strive for overly complex loss functions at first; start with a simple, explainable version:

- Smaller height error is better.
- Width overflow should be heavily penalized.
- Line count deviation can be moderately penalized.
- Penalize too-small font sizes.
- Penalize too-large line heights.

You can start with an approach similar to the following:

`score = height_error * a + overflow_penalty * b + line_count_penalty * c + readability_penalty * d`

The key is not how beautiful the formula is, but whether the scoring results are stable, explainable, and can be iterated upon.

## Deliverables

Those who take over this directory should deliver at least the following:

1. A minimal HTML experiment page that can be opened locally.
2. A small but representative set of samples.
3. A basic parameter scanning or scoring script.
4. A summary of the stage, explaining:
   - Which blocks are easy to fit.
   - Which blocks are difficult to fit.
   - Which parameters are most sensitive.
   - How much do the HTML results differ from Typst's results?
5. Recommendations for the main project:
   - Whether it is worth integrating.
   - Where it is suitable to be integrated.
   - What are the risks?

## Handover Requirements

If you are taking over this experiment, please do the following first:

1. Read this document.
2. Write your experiment plan in `notes/`.
3. Do not directly modify the main project.
4. Verify only one hypothesis at a time; do not mix multiple variables at once.
5. Conclusions must be accompanied by samples, screenshots, or scoring results; subjective judgments are not sufficient.

## Current Recommendation

The most reasonable starting point is not "full-page HTML layout," but "block fitting."

Because once a block fitting tool is stable, it can be used in three ways:

- Directly serve HTML rendering.
- Provide better initial parameters for Typst.
- Provide font size and paragraph style references for subsequent Word/DOCX exports.

If this first step is not done well, trying to achieve full-page restoration will only amplify the problem.