> English translation of [docs/ops/planning/layout-agent/README.md](../../../../../../docs/ops/planning/layout-agent/README.md). The Chinese original is authoritative.

# Layout agent (pending)

First, use the existing layout to format the content, then let the agent review the formatted pages, adjust font sizes and spacing. 2026-11-12 User request: Put the plan on hold for now and focus on translating the tables.
Use the filename format `YYYYMMDD-topic.md`. New decisions should be added in new files, and existing files should be preserved without modification.

| Date | Document | Content |
|---|---|---|
| 2026-11-12 | [Layout agent proposal (pending)](20261112-Layout-Agent-Plan-Deferred.md) | The process will start by selecting problematic pages. The agent will only review the selected pages and adjust a few settings. This involves creating a "layout correction" file and conducting evaluations. We need to determine when to revisit this. |
| 2026-11-22 | [Table layout agent proposal](20261122-Table-Layout-Agent-Plan.md) | User idea: "Iterative table generation, similar to writing code." We need to research existing solutions. The agent will modify the table layout descriptions sent to the engine. The focus will be on rule checking, with visual references as a secondary aid. The process will involve a maximum of 3 rounds. A1-A5: Five steps, with the first three steps being free of charge. |
| 2026-11-22 | [Model request with images](20261122-Include-Images-in-Model-Requests.md) | The Python model's calling layer supports sending images with all three protocols. The new endpoint `POST /providers/translation/ask` allows sending one request to the translation model with up to 4 images. The request body size is increased to 24 MB using the `large_body` option. |
