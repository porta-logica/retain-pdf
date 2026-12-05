> English translation of [docs/ops/planning/backend-review/20261024-上传边收边写到磁盘.md](../../../../../../docs/ops/planning/backend-review/20261024-上传边收边写到磁盘.md). The Chinese original is authoritative.

# Uploading: Reading and Writing to Disk Simultaneously

Server-side engineering review of M5 (see [Server-side engineering review](20261024-Backend%20Engineering%20Review.md)).

## Previously

The `read_multipart_field_limited` function in `POST /api/v1/uploads` reads the entire file into a `Vec` (expanding by a factor, peaking at nearly twice the file size),
and the processing function then copies this data using `to_vec()` and passes it to the upload service. The memory budget (`RUST_API_UPLOAD_BUFFER_MIB`, default 512) is only checked after all bytes have been read.
When three 200 MiB uploads arrive simultaneously, the instantaneous memory usage can exceed 1 GB, rendering the budget essentially useless.

## Now

- The request body is read and written in chunks to `uploads/.incoming/<random>.part` (1 MiB write buffer) while simultaneously calculating the SHA256 hash and byte statistics
  (as in `uploads/incoming.rs` in `retainpdf-ingest`). Only one buffer is used during the reading process.
- Once the reading is complete, `UploadService::store_incoming_for` renames the temporary file to `uploads/<id>/<filename>` (on the same disk, no copying).
  The fingerprint is calculated during the reading process, just like before, and is the same as the fingerprint calculated for the entire file.
- If the filename is not a `.pdf` or the disk space is already at its limit, the upload is rejected before any data is received, avoiding the need to read several hundred MB.
- The size limit is checked during the writing process (the smaller of the processing function limit and the service limit). If the limit is exceeded, a 413 error is returned, and any data that has already been received is deleted.
- The remaining disk space is checked every 16 MiB. If the limit of 503 `insufficient_storage` is reached, any data that has already been received is deleted. When checking after the entire file has been received, only the data that still needs to be written (the copy after fixing or normalization) is counted. The original copy is already on disk.
- If the request is interrupted or the verification fails, the temporary file is deleted during its destruction. If the process is terminated, `UploadService::new` (when starting the service) deletes temporary files that are older than one hour.
- The external interface remains unchanged: the returned values, errors, and status codes are the same as before.

## What Remains Unchanged

- The memory usage is still based on the file size: the number of pages is determined by `lopdf::Document::load`, which reads the entire PDF file into memory before parsing it. To truly reduce memory usage that grows with the file size, it would be necessary to switch to counting pages based on a read-only cross-reference table, which is a separate topic.
- `UploadService::store`/`store_for` (which pass bytes from memory for testing and internal calls) still works and shares the same checksum validation and storage with the new path.
- Other multipart interfaces (font import, glossary import, backup and restore, etc.) have not been changed, as their limits are lower or they are not frequently used.

## Testing

- `retainpdf-ingest` `uploads::incoming`: The data written in chunks has the same SHA256 hash and file content as the entire file. The temporary file is deleted during destruction if the naming process is not executed.
  If the size limit of 413 is exceeded, the partially received file is deleted. If the disk space is checked and found to be insufficient after receiving 16 MiB, the partially received file is deleted with a 503 error. When starting, only temporary files older than one hour are deleted.
- `rust_api` `api_tests::uploads`: A successful upload results in the received bytes being stored on disk. The fingerprint is the same as that calculated for the entire file. There are no temporary files remaining in the `.incoming/` directory.
  The existing limitations (exceeding the limit, the repair tool is not available, exceeding the memory budget) still apply. Additionally, the "no files left in the upload directory" check now also looks at the `.incoming/` directory.