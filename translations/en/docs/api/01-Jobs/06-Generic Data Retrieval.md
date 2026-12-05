> English translation of [docs/api/01-任务/06-通用取数.md](../../../../../docs/api/01-任务/06-通用取数.md). The Chinese original is authoritative.

# Universal Data Retrieval

To access existing data within the task directory (e.g., quality control issues, layout blocks, proofreading records, revision history, glossaries, style guides, events, usage statistics, editorial logs, etc.),
**please refer to this section first, and avoid creating new interfaces for individual requests.**  Moved from `docs/core/api/index.md`, section 7.5, on 2026-11-24.

```http
GET /api/v1/jobs/{job_id}/data
GET /api/v1/jobs/{job_id}/data/{dataset}
```

- `GET /data`:  Lists the datasets available for this task, indicates whether files exist, and specifies the available fields (and whether they can be filtered).
- `GET /data/{dataset}`: Retrieves data by name.  Parameters:
  - `fields=a,b`:  Specifies which fields to retrieve.
  - `<field>=value[,value...]`:  Performs an equality filter.  Commas act as "OR" operators, and only fields registered as filterable can be used.
  - `group_by=field`:  Counts records by field. `sort=field` / `sort=-field`: Sorts the results.
  - `offset`, `limit` (1..=1000, default 200, values outside this range return 400).  The response includes a `has_more` flag.  When using `group_by`, `offset` and `limit` are applied after grouping.
    The number of groups is in `group_total`, and `total` still represents the number of rows after filtering (see [Pagination](../00-Conventions/03-Pagination.md)).
- Each record includes a unified `item_id` (three digits), `reader_item_id` (four digits, used for navigation to the reading page), and `page` (starting from 1).
- If a file does not exist, `available=false` is returned, but no error is raised (this also applies when the task does not yet have an output directory).  Datasets that are not registered return a 404 error. Fields that are not registered or cannot be filtered return a 400 error.

## Registered Datasets

The registered datasets are defined in the contract [`contracts/job-data.v1.schema.json`](../../../../../contracts/job-data.v1.schema.json) under the `datasets` key.  To add a new data retrieval request, add a new entry there (specifying the file location, record location, and fields), along with the backend and frontend types, and ensure it adheres to the contract tests. Only registered datasets are accessible, and the path is restricted to the task directory.

Existing datasets: `translation_items` (individual translated segments and their status), `revisions` (translation revision history), `qa_violations` (confirmed quality control issues),
`layout_blocks` (layout results: scaling, font size, overflow status), `refine_fixes` (the last proofreading changes applied to each segment), `escalated` (segments that the editorial team has flagged for review),
`terms`, `term_conflicts` (glossary and multi-candidate terms), `agent_terms`, `agent_term_tickets` (glossaries and ambiguity lists for translation agents), `style_rules`,
`style_guide` (style rules and overview), `events`, `pipeline_events` (task events and fine-grained pipeline events), `token_usage` (model usage statistics),
`editorial_ledger` (editorial logs), `domain_context` (domain classification), `refine_summary` (summary of the last proofreading).  Refer to the contract for the definitive list.

## Examples

- What was changed in this proofreading session: `data/revisions?source=refine&sort=-ts`
- Mark the modified segments on the reading page: `data/revisions?group_by=item_id`
- Segments that overflowed on page 9: `data/layout_blocks?page=9&overflow=true`
- All segments flagged for review: `data/escalated`
- Locked terms: `data/terms?treatment=lock&sort=-frequency`
- The most recent event: `data/events?sort=-seq&limit=1`