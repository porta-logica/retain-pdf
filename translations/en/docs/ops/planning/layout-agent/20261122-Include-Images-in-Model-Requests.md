> English translation of [docs/ops/planning/layout-agent/20261122-模型请求带图.md](../../../../../../docs/ops/planning/layout-agent/20261122-模型请求带图.md). The Chinese original is authoritative.

# Model Request with Images (A4 Format for Table Layout Agent)

2026-11-22. User: "Please add an API that can handle images."  The user selected "Implement both": the model calling layer should support images, and a new HTTP interface should be created.

## What was done:

1. **Python Model Calling Layer** (The translation, refinement, and table layout agents all use `request_chat_content`): The `content` of the message can now be a list of fragments.
   The format follows OpenAI's Chat format (using data URLs of the form `text` + `image_url`), and is assembled using `model_wire.text_part` / `image_part`.
   - For OpenAI Chat, the data is sent as is. Responses are changed to `input_text` / `input_image`. For Anthropic, it's converted to `text` / `image` (either base64 encoded or a URL). If consecutive messages from the same role include images, they are combined into a list. System messages only contain text.
   - Text-only requests remain unchanged (the content is still a string). Existing protocol tests still pass (with 7 new tests added, bringing the total to 74).
   - The Rust model executor still only accepts text: requests with images will result in an error in the Python layer, rather than silently dropping the images.
2. **HTTP Interface:** `POST /api/v1/providers/translation/ask` (admin): This interface uses the configuration of the translation interface (Key, address, protocol, model) to query the model once.
   It supports a maximum of 4 images, each with a size limit of 4 MB. The response and usage information are returned. This is implemented in `retainpdf-providers` in `provider_probe/ask.rs`, along with key validation and model list retrieval.
   The same address checking and redirection handling are used. The timeout is 180 seconds. The request body limit is 24 MB: the interface registration includes a `large_body` option (other JSON interfaces have a limit of 2 MB).
   The `translation-providers.v1` contract includes this interface. See section 9 of `docs/core/rust_api/08-Provider 校验接口.md` for details.

## What was not done:

- No actual calls were made to image-based models (this requires payment, and will be tested together with the table layout agent A5. The user has agreed to this).
- Support for images in the Rust model executor.
- Frontend interface: Whether or not to use this interface is determined by the frontend. See `docs/core/frontend/backend-changes-handoff.md` for details on the handover.