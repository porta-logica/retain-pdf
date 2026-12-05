> English translation of [docs/ops/planning/toc-agent/20261125-第0步：执行器收图片.md](../../../../../../docs/ops/planning/toc-agent/20261125-第0步：执行器收图片.md). The Chinese original is authoritative.

# Step 0: The Rust Model Executor Receives Images

2026-11-25. This step, shared by both lines (as described in [the arrangement of the two lines](20261125-User-Decision-Agent-Translation-and-Layout-for-Tables-and-TOCs.md)), is the one that wasn't implemented in the [table agent solution](../table-translation/20261123-Package-Table-Agent-Separately.md) (G3) or in the section about [model requests with images](../layout-agent/20261122-Include-Images-in-Model-Requests.md).

## What was done:

- **Executor Messages** (`retainpdf-providers/model_executor/policy.rs`): The `content` field has been changed from accepting only strings to accepting "a string or a list of fragments."
  The fragments should follow the OpenAI Chat format: `text` and `image_url` (`url` + optional `detail`). The executor only uses the `/chat/completions` endpoint and passes the data to the provider as is, without any modifications.
- **Rules:** Images are only included in the `user` message. Only data URLs (png / jpeg / webp / gif) are accepted, not URLs (to prevent the provider from fetching external addresses on our behalf). A maximum of 4 images per request, with each image not exceeding 4 MB after decoding (same as the model request interface). The total text content remains at 512 KB. The fragment list cannot be empty. Any unrecognized fragment types or extra fields will be rejected.
- **Fingerprint Preservation:** The serialized message for plain text remains identical to the previous format (verified through testing). Existing operations are still recognizable as belonging to the same request. The system only stores the fingerprint, not the message content itself.
- **Submission Endpoint** (`POST /internal/model/jobs/:job_id/requests`): The `large_body` parameter is set to 24 MB, while the other two parameters remain at 2 MB.
- **Python:** The `request_chat_content` function no longer rejects requests with images by default. Before sending the request, it checks `model_wire.executor_accepts_images`. Requests with image URLs, images in the `system` section, or more than 4 images will result in an error in the Python code and will not be submitted (to prevent the executor from recording a failure and potentially stopping the entire task).

## What was not done:

- No actual calls were made to image-based models (pending real-world testing by lines 1 and 2, to be performed with paid trials). Providers that do not support images (like DeepSeek) will be rejected by the upstream component. The executor will still record the failure. The calling application must explicitly select the image source when requesting image processing.
- Private request capture (`RETAIN_TRANSLATION_CAPTURE_DIR`, used for benchmarking, disabled by default) still stores the message as is, including any images. This is intended for replaying the complete input.
- The executor limits each unit to a maximum of two requests (initial request + one retry). For multi-turn agent interactions, each round should use a separate unit (the table agent currently creates a new unit for each request based on the hash of the request content). The directory agent will follow this same approach.