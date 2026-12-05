> English translation of [docs/ops/planning/api-reorg/20261019-书库接口删留.md](../../../../../../docs/ops/planning/api-reorg/20261019-书库接口删留.md). The Chinese original is authoritative.

# Deletion and Retention of Library Interface APIs

> Date: 2026-10-19
> Reason: Section 3 of the [Library Interface Audit](20261019-library-interface-audit.md) requires user input.

On 2026-10-19, the user made the following decisions based on the audit recommendations for all four items:

| Task | Decision |
|---|---|
| `/library/books` (book shelf) and `/documents` | Keep `/documents`. Freeze the book shelf and no longer add new fields: <br>• `GET /library/books/:job_id` has no calling party and will be directly deleted; <br>• Add `DELETE /api/v1/jobs/:job_id` under the task lifecycle class, allowing deletion of OCR tasks as well; `DELETE /library/books/:job_id` will be marked as an old address: `old "/api/v1/jobs/:job_id"`; <br>• After the frontend is updated to use `GET /jobs?job_ids=`, then `GET /library/books` will be deleted. |
| Tagging Remnants | Remove all tagging remnants: <br>• On the backend, remove the `tag` parameter and the `tags` result from the AI `list_documents` tool, and update the documentation accordingly; <br>• On the frontend, remove tag filtering and sending; <br>• After both sides stop using these features, the book list and PATCH requests will reject unrecognized fields. |
| `POST /assets`, `GET /assets/:asset_id` | Delete these, along with the `assets` table, `data/assets/`, and `AssetConfig`. |
| Collection Agent Workspace | Add `POST /api/v1/collections/:collection_id/agent-workspace`; mark `GET` as an old address, and delete it after the frontend is updated to use `POST`. Implement ID validation, return 404 if the collection does not exist, and clean up the directory during collection deletion. |

The following items were not discussed with the user and will not be addressed immediately:
- `GET /documents/:id/agent-versions`: This will be addressed together with the document operation interfaces for the AI component.
- Repeatedly uploading the same PDF file creates multiple copies (Audit C11): Changing this would affect the meaning of `upload_id`, so this will be addressed separately in the future.