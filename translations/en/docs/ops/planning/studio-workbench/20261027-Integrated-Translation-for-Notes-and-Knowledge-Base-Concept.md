> English translation of [docs/ops/planning/studio-workbench/20261027-笔记知识库翻译一体化设想.md](../../../../../../docs/ops/planning/studio-workbench/20261027-笔记知识库翻译一体化设想.md). The Chinese original is authoritative.

# Integrated Note-Taking, Knowledge Base, and Translation System (2026-10-27)

Status: **Just a discussion, not yet started.** The user said, "We're just discussing things for now; the details will come later." I'm documenting the ideas and decisions made during the discussions so that I can confirm each point before starting the implementation.

## Ideas

The user wants to create a research workbench that combines the following:

- **Dynamic Notes:** Similar to Notion, using pure Markdown.
- **Knowledge Base:** A place to store notes and books, allowing for searching and cross-referencing.
- **PDF Translation:** Using the RetainPDF's original layout-preserving translation.
- **AI Agent:** An AI that can read notes and books and perform actions.
- **Automatic Conversion of Books to Notes:** Converting books into a tree-like structure of notes, chapter by chapter.
- **AI-Powered Model Calculation and Visualization:** Performing calculations in areas like computational chemistry (using xtb, Gaussian, ORCA, etc.), with results, structures, and spectra displayed directly within the notes and allowing for interaction.

Plan: Move the entire RetainPDF project into the "Computational Chemistry Notes" repository (`notion2gitub_blog`). Create a dedicated RetainPDF page within the Studio environment. This page will contain RetainPDF's own components and packages. This allows direct use of existing Studio features (editor, AI panel, terminal, repository, etc.), reducing the amount of new frontend development needed. It also enables referencing PDFs within the notes.

The user believes that this would be very useful. Currently, reading, translating, taking notes, asking questions, and performing calculations require several different software packages (literature management, translation, note-taking, terminal, visualization). A single tool that can handle all of these tasks, especially one that understands formulas and chemistry, is essentially non-existent. Moreover, the user is a frequent user of all these tools.

## Current Status of the Two Projects (2026-10-27)

| | Studio (Computational Chemistry Notes) | RetainPDF (This Repository) |
|---|---|---|
| **Purpose** | Local Notion-like writing tool with a publishable blog. | PDF layout-preserving translation, library, reader. |
| **Data** | Pure Markdown files, one article per folder, within the `blog/` directory. | SQLite database with a data directory. |
| **Technology** | Node, Astro, React, Milkdown (fork); Mac application uses Tauri. | Rust (axum), Python pipeline; desktop is Electron, packaged for three platforms. |
| **Size (excluding third-party code)** | Approximately 73,000 lines of code. | Approximately 620,000 lines of code: `frontend/web` (160,000), `backend/pipeline` (140,000), `backend/packages` (99,000), `backend/translation` (45,000), `backend/api` (43,000), `frontend/packages` (36,000), `backend/ai` (26,000), etc. |

| **Requirements** | **Existing** | **Missing** |
|---|---|---|
| **Dynamic Notes** | Studio: Editor, page tree, formula numbering and referencing, version history, plugin framework. | Mostly complete (see Studio's `docs/notion-gaps.md` for outstanding tasks). |
| **Knowledge Base** | RetainPDF library: Documents, collections, reading progress, search; Studio: Backlinks, repository. | Notes and books are not integrated: cannot search together, no indication of "this originates from which page of which book." |
| **PDF Translation** | RetainPDF: Layout-preserving, handles formulas, OCR, glossary. | Complete. |
| **AI Agent** | Studio: AI panel connected to Claude / Codex / pi via ACP, with MCP service and `studio` command. The AI can create, edit pages, and search the repository. | AI cannot access the RetainPDF library. RetainPDF's own AI (`backend/ai`) is currently paused. |
| **Book to Notes** | RetainPDF can convert PDFs to Markdown (`services/jobs/reader/markdown.rs`); Studio has a "split" feature that works for long documents (up to 500 pages) without issues. | Missing the intermediate step: converting books into a tree of notes based on the table of contents or heading levels, preserving images, formulas, numbering, and references. The Studio gap list mentions "Import from Word/PDF to Markdown." |
| **AI Calculation and Visualization** | Studio: `job`, `xtb`, `crest`, `qc`, `energy` plugins, Gaussian/ORCA output parsing, 3D molecules. Interactive visualization has a phased plan (see Studio's `docs/plans/interactive-chemistry.md`). | Need to confirm or add tools for submitting calculations, reading results, and inserting them into notes. Path playback and interactive spectra are still in the planning stages. |

RetainPDF library already has the groundwork for "annotations and cross-book notes" (`retainpdf-library/collection_workspace.rs`), but lacks a proper editor.

## Discussion Decisions

### Move Frontend, Keep Backend Separate

- **Move the frontend to Studio.** Both sides use React, radix-ui, tailwind, lucide, and xterm, so components can be directly moved. The `frontend/web` directory contains many UI elements (sidebar, settings, AI chat, terminal, list pages) that Studio already has, so they don't need to be duplicated. The parts that need to be moved are those specific to RetainPDF: the reader (`frontend/packages/reader` - original and translated text side-by-side), translation task parameters and progress, and the library details.
- **Keep the backend as an engine.** The Rust interface and Python pipeline consist of approximately 350,000 lines of code, including the layout-preserving translation, and don't need to be rewritten in Node. Studio will run it as a subprocess and use HTTP interfaces and the MCP tool to interact with it.

### Translation via Pipeline, AI for Scheduling and Proofreading

Avoid using agents like Claude and Codex to translate entire books segment by segment: it's slow, expensive, unstable, and doesn't preserve the layout. The plan is:

- Use RetainPDF's existing pipeline for translation: using cheaper models for bulk translation, a glossary, and layout preservation.
- Use the AI agent for scheduling and proofreading: helping users create tasks, select parameters, monitor progress, identify poorly translated sections for re-translation, extract terminology from notes, and convert books into notes after translation.

### Maintain Pure Markdown Data

- Notes (including those generated from books) will be in Studio's folder structure, not in a database. The AI will directly read the files, and Git will manage them.
- The original books (PDFs, translations, page images) will remain in RetainPDF's data directory, with notes referencing specific pages.
- The knowledge base will initially use full-text indexing for notes and books, with "reference" links. The AI will use tools to search and read. If that's not sufficient, a vector search can be added later.

### Use Only One AI System

Use Studio's AI panel (ACP). RetainPDF's `backend/ai` and the AI chat in the reader will not be restored; they will be frozen and eventually deleted after the migration.

## Rules to Follow for Projects Over 1 Million Lines of Code

The user estimates that the codebase will exceed 1 million lines of code. At this scale, the biggest challenges are not just writing code, but also verification and understanding: both humans and AI can only see a small portion at a time. Therefore:

1. **Only communicate via contracts.** Studio interacting with RetainPDF will only use HTTP and MCP, with formats defined in the `contracts/` directory, avoiding direct code references.
2. **Vertical functionality should be implemented as plugins.** Chemistry, calculation, and visualization will be implemented as plugins within Studio (`plugins/`) or as domain packages within RetainPDF, keeping the core code small.
3. **Continuously add and remove code.** Line count is a cost. Code that can be removed immediately includes the paused `backend/ai` (26,000 lines), frozen multi-user code (approximately 5,300 lines, still being compiled and tested), and old code marked with "old" (check the `route_usage` statistics first).
4. **Tests should only run on changed parts.** Currently, the CI process takes 8-12 minutes. As the codebase grows, it will be necessary to select and run tests only on the modified packages.
5. **Do not merge repositories.** The two repositories will be connected via contracts. Merging them will only be considered after a unified desktop shell is developed.

## Migration Sequence (Draft)

Each step should be usable on its own, and the old frontend should continue to work until the new frontend is fully integrated into Studio.

| Step | Task | Location |
|---|---|---|
| 1 | Allow Studio to use the backend engine: Studio starts and manages the Rust API; enable source validation; determine how to pass keys; provide an MCP tool for agents (to create translation tasks, check progress, read translations, and search the library). | RetainPDF backend |
| 2 | Add the RetainPDF page to Studio, initially including the reader and library list. | Studio |
| 3 | Enable referencing PDFs: display a PDF page in a note, open the reader from the note, and convert a book to notes. | Both sides |
| 4 | Move the translation task interface and settings, then freeze `frontend/web`. | Studio |
| 5 | Create a unified desktop package. | Both sides |

Each step should be completed and tested before moving on to the next.

## Open Questions

- **Should the web version and Docker deployment be kept?** Studio currently only works on the local machine. If it's to be kept, Studio needs to be deployable outside of the development server. This will determine how source validation and key management are implemented.
- **Packaging:** Currently, Studio only has `npm run dev` and a Tauri-based Mac application. To make it usable, it needs to be packaged as a distributable application, including the Rust service, Python runtime, and OCR dependencies. RetainPDF has experience with packaging for three platforms using Electron, and that experience should be leveraged. The choice of desktop shell (Electron or something else) is still under discussion.
- **Studio plugins cannot register individual pages:** Currently, plugins can only add panels, commands, and blocks. A new interface for registering pages needs to be added to Studio's core.
- **Where should the notes generated from books be stored?** Should they be directly written to Studio's `blog/` directory, or should they be exported to a separate folder for the user to choose?
- **The blog publishing (Astro, GitHub Pages) should be kept separate and not be part of the core functionality.**
- **The Studio repository has its own rules:** commits are allowed but not pushed; only local paths, usernames, and hostnames are used.