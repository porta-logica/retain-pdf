> English translation of [docs/ops/planning/backend-review/20261028-重复上传用硬链接共用一份.md](../../../../../../docs/ops/planning/backend-review/20261028-重复上传用硬链接共用一份.md). The Chinese original is authoritative.

# Reusing the same file with hard links for repeated uploads (2026-10-28)

This is part of the automatic cleanup of the data directory (rule defined by user on 2026-10-28: "reuse with hard links" for repeated uploads). The other two features – deleting duplicate intermediate files and derived cache duration – are in separate branches. Task directories for failed or canceled tasks are not automatically deleted (as specified by the user).

## Problem

Each upload creates a new `uploads/<upload_id>/` directory containing a complete copy of the file. If the same book is uploaded twice (e.g., using a different device, re-importing, or creating multiple tasks), two identical PDF files are stored on the disk. The book's ID (`documents`) is a SHA256 hash, so identical books should only have one copy, but the upload records and the files themselves are separate.

## Solution

In `retainpdf-ingest`, the `uploads/staging.rs` file calls `share_existing_copy` before saving the upload record:

- It uses `db.upload_with_content_hash` to find the existing upload with the same content hash. The hash is calculated based on the original bytes (scoped content hash, meaning it's calculated separately for each user). This ensures that only uploads from the same user are linked.
- If a matching file exists, a hard link is created in the new directory, pointing to the existing file (first creating a file named `.<filename>.link`, then renaming it to replace the newly uploaded file). The newly uploaded file is then deleted.
- If a hard link cannot be created (e.g., due to the file system not supporting it, like on FAT) or the renaming fails, the newly uploaded file is kept, the upload succeeds normally, and no error is raised.
- The upload records still have their own directories and IDs, and the API returns the same information. Deleting one of these records (e.g., during cleanup or when deleting a book) only deletes that specific record; the other record remains accessible.

The existing file might have been modified (e.g., re-written by PyMuPDF). If the original bytes are the same, the "repaired" version is considered the same document, and either version can be used. Files in the upload directory are only replaced with a new copy (this is how repair works) and are not modified in place. The code has been reviewed and does not contain any instances of directly writing to the `stored_path`, so reusing the same file is considered safe.

## Not Implemented

- When creating a task, the uploaded file is copied to `jobs/<task>/source/` using `std::fs::copy` (in `page_subset.rs`), but this is not converted to a hard link. It hasn't been thoroughly investigated whether the pipeline might modify the original file, and modifying it could potentially corrupt the uploaded file. On macOS, `std::fs::copy` uses APFS's copy-on-write feature, so it doesn't consume additional space. On Windows and Linux, it does.
- When creating a new book from an existing uploaded file (`source_document.rs`), a new copy is still created. However, it first checks for existing uploads with the same content, and if found, it is linked to the existing upload.
- Existing duplicate uploads are not merged.
- When backing up the entire data directory, hard links are copied as two separate files. After restoring, they are still functional, but no longer share the same file.

## Verification

- A new test `uploads::tests::uploading_the_same_pdf_again_shares_one_file_and_either_can_be_deleted` verifies that uploading the same PDF twice creates a hard link (link count of 2 on Unix systems) in the directory, and a temporary file is not left behind. If the content is different, a new file is created (link count of 1). Deleting the directory of the first upload still allows access to the second upload. The original file is no longer present (but the record remains), and a new copy is created as expected.
- Disabling the call to `share_existing_copy` causes the test to fail with the message "the second upload links to the first copy". Re-enabling it makes the test pass.
- A complete set of pre-merge checks can be found in the merge documentation. Hard link testing was not performed on Windows.