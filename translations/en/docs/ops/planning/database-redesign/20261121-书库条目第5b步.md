> English translation of [docs/ops/planning/database-redesign/20261121-书库条目第5b步.md](../../../../../../docs/ops/planning/database-redesign/20261121-书库条目第5b步.md). The Chinese original is authoritative.

# Library Entry - Step 5b

2026-11-21. Step 5b of the Library Entry model (branch `refactor/db-library-tags`, migration v37).

## Questions Asked Before Starting

- **The recycle bin step will only create the table; the interface will be added later:** Deleting a book will be a complete deletion. The `library_items.deleted_at` column for the recycle bin, as mentioned in step 5a, has already been created.
  Functions like moving, restoring, emptying, and automatic deletion will be defined and implemented by the frontend when the time comes, to avoid having to change rules defined now.
- **The tag interface will be added, but only for adding, not for modification:** The frontend will not be affected, regardless of whether it uses the interface or not.

## What Was Done

- The `collection_documents` table (containing file information for books) has been rebuilt as `collection_items` (containing information for any entry). Since no tables currently point to it, the rebuild is safe.
  The interfaces will continue to add and delete based on books, but the database will find the entry associated with the file.
- Tags are now `tags` and entry tags are `item_tags`. **The tag ID is calculated from the name** (SHA256 of the lowercase version of the name after removing whitespace, using the first 16 characters prefixed with "tag-").
  Tags with the same name created on different devices will be synchronized to the same ID.  The name does not have a unique constraint (to avoid blocking during synchronization if there's a collision), and duplicate checks are performed when creating or renaming a tag.
  Renamed tags retain the original ID calculated from the original name. When creating a tag with the original name again, a random ID is used.
- Relationships between entries are stored in `item_relations` (`related` / `cites` / `derived_from`), and are associated with the subject entry and synchronized together. This step does not have an interface and will be used for notes and highlighting (steps 5c and 5d).
- Interfaces: `GET|POST /api/v1/tags`, `PATCH|DELETE /api/v1/tags/:tag_id`, `PUT /api/v1/documents/:document_id/tags`, filtering of book lists by `tag_id`, and an additional `tags` field for book records (the `library-documents.v1` contract only adds).
- Synchronization: A new type `tag` has been added. The synchronization data for books now includes `item_tags` and `item_relations`. Collection members have been changed to a new table. Format 7. Collection members with the old structure (from other devices, old packages, or locally cached synchronization status) have been rewritten with the new table and column names.

## Verification

- A real library replica (v36, 46 books): After migration, foreign key checks found no violations. A comparison tool compared 742 entries before and after migration, and the only difference was that each book now has `tags: []` (which will be the same after using `--ignore document:record.tags`). There are no collection members in the real library yet.
- New tests: Tags with the same name should not be created multiple times, the ID should be calculated from the name, and renaming a tag should not result in a collision when creating a tag with the original name. Tests include assigning tags to books, filtering by tag, cascading deletion of tags and books, synchronizing tags and book tags to another device, ensuring that tags with the same name on both sides are the same, and that deleting a tag removes it from both sides. Tests also cover the rewriting of collection members with the old structure. The contract tests cover the 5 new interfaces.

## Left for Later

- The interface for the recycle bin (see above).
- Currently, tags can only be applied to books (the interface is book-based). Once notes and highlighting are implemented, the same table structure can be used.