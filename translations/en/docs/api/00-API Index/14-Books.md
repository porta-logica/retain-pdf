> English translation of [docs/api/00-接口目录/14-书.md](../../../../../docs/api/00-接口目录/14-书.md). The Chinese original is authoritative.

# Books (Documents)

<!-- Generated from the API registration table (backend/api/src/app/endpoints.rs) by backend/api/src/api_tests/route_manifest.rs.  Do not modify manually:
     UPDATE_ROUTES=1 cargo test -p retainpdf-api --lib route_manifest -->

31 APIs. Belongs to the [API Directory](../00-API%20Index.md); See the same location for the values of "Who can use", "Responsible party", and "Who is using". The address prefix `/api/v1` is omitted.

| Method | Address | Who can use | Responsible | Who is using | Description | Old Address | Handler Function |
|---|---|---|---|---|---|---|---|
| GET | `/documents` | signed | library | web, cli, agent | List of books |  | `library_data::list_documents_route` |
| GET | `/documents/:document_id` | signed | library | web, cli, agent | A single book |  | `library_data::get_document_route` |
| PATCH | `/documents/:document_id` | signed | library | web, cli, agent | Update book information (title, reading status) |  | `library_data::patch_document_route` |
| PUT | `/documents/:document_id/tags` | signed | library | cli, agent | Set book tags (set to exactly these tags) |  | `tags::set_document_tags_route` |
| DELETE | `/documents/:document_id` | signed | library | web | Delete a book and its associated tasks |  | `library_data::delete_document_route` |
| GET | `/documents/:document_id/translation-coverage` | signed | library | web | Which pages have translations |  | `library_data::get_document_translation_coverage_route` |
| GET | `/documents/:document_id/reading` | signed | library | web | Which task to open for reading this book (including merged reading); `version` selects the translation version |  | `library_data::get_document_reading_route` |
| GET | `/documents/:document_id/translation-versions` | signed | library | web | Translation versions of this book and the current version |  | `library_data::list_document_translation_versions_route` |
| PUT | `/documents/:document_id/translation-version` | signed | library | web | Switch the current translation version (null reverts to auto: fetches the latest version for each page) |  | `library_data::set_document_translation_version_route` |
| PATCH | `/documents/:document_id/translation-versions/:version_id` | signed | library | web | Rename, hide, or restore a translation version |  | `library_data::patch_document_translation_version_route` |
| GET | `/documents/:document_id/files` | signed | library | none | List of files for the book: original text, cover, thumbnail, original text page preview |  | `library_data::list_document_files_route` |
| GET | `/documents/:document_id/files/:name` | signed | library | web | Get a file for the book: source.pdf, cover.jpg, thumbnail.jpg |  | `library_data::document_file_route` |
| GET | `/documents/:document_id/files/pages/:page` | signed | library | agent | Preview image of a specific page of the original text |  | `library_data::document_page_file_route` |
| POST | `/documents/:document_id/translate` | signed | library | web, cli, agent | Translate this book (create a translation task, which can reuse existing OCR data) |  | `library_data::translate_document_route` |
| POST | `/documents/:document_id/ocr` | signed | library | web | Perform OCR on this book |  | `library_data::ocr_document_route` |
| GET | `/documents/:document_id/metadata-suggestions` | signed | library | web | Metadata suggestions for the book (title, author, etc.) |  | `library_data::list_document_metadata_suggestions_route` |
| POST | `/documents/:document_id/metadata-suggestions` | signed | library | web | Create a metadata suggestion |  | `library_data::create_document_metadata_suggestion_route` |
| POST | `/documents/:document_id/metadata-suggestions/:suggestion_id/apply` | signed | library | web | Apply a metadata suggestion |  | `library_data::apply_document_metadata_suggestion_route` |
| GET | `/documents/:document_id/ask-threads` | signed | library | web | Question and answer records for reading pages: places where questions have been asked on the book (without the question and answer text, marked with a "?") |  | `ask_threads::list_ask_threads_route` |
| POST | `/documents/:document_id/ask-threads` | signed | library | web | Record a question (anchor, agent, can be linked to the first few answers) |  | `ask_threads::create_ask_thread_route` |
| GET | `/documents/:document_id/ask-threads/:thread_id` | signed | library | web | A question and its answers |  | `ask_threads::get_ask_thread_route` |
| PATCH | `/documents/:document_id/ask-threads/:thread_id` | signed | library | web | Modify a question: replace the entire answer (write a new answer for each round), change the agent or ACP session ID |  | `ask_threads::patch_ask_thread_route` |
| DELETE | `/documents/:document_id/ask-threads/:thread_id` | signed | library | web | Delete a question |  | `ask_threads::delete_ask_thread_route` |
| GET | `/documents/:document_id/notes` | signed | library | web, cli, agent | Reading-page notes for this book (sorted by page, then vertical position on the page; notes in the trash are not listed) |  | `notes::list_notes_route` |
| POST | `/documents/:document_id/notes` | signed | library | web, cli, agent | Record a note (pinned to a spot on a book page: page, original / translation, block, position on the page, selected text; which conversation it was saved from) |  | `notes::create_note_route` |
| PATCH | `/documents/:document_id/notes/:note_id` | signed | library | web, cli, agent | Change a note's body text and position |  | `notes::patch_note_route` |
| DELETE | `/documents/:document_id/notes/:note_id` | signed | library | web, cli, agent | Delete a note (moves it to the trash) |  | `notes::delete_note_route` |
| GET | `/documents/:document_id/ask-messages` | closed | library | none | Places in this book where questions were asked: all questions with a page number in reader ask conversations that belong to this book (draws the "?" on book pages; global conversations have no owner, so this is closed in multi-user mode) |  | `ask_conversations::document_ask_messages_route` |
| GET | `/documents/:document_id/jobs` | signed | library | web | Job history for this book |  | `library_data::list_document_jobs_route` |
| GET | `/search` | signed | library | web, cli, agent | Full-text search |  | `library_data::search_blocks_route` |
| POST | `/book-folder/export` | closed | library | cli | Export the book library as a Markdown folder for AI reading (`<data directory>/books/`); disabled in the multi-user version |  | `library_data::export_book_folder_route` |