> English translation of [backend/api/frontend_request_example.md](../../../../backend/api/frontend_request_example.md). The Chinese original is authoritative.

# Frontend Request Examples

This document is intended for frontend integration and provides the most commonly used sequences of calls, headers, request bodies, and example code.

Use in conjunction with the main document:

- [docs/api/](../../docs/api/README.md) (External API specifications)
- [Rust API README](README.md)
- [CURRENT_API_MAP](CURRENT_API_MAP.md)

Document Conventions:

- This document provides frontend integration examples and is not the source of truth for API specifications. Refer to `docs/api/` for the official specifications.
- Frontend requests should adhere to the formalized request structures grouped together.
- Old, flattened field structures have been removed and are no longer supported.
- The frontend only needs to be aware of the API contracts and does not need to depend on internal Rust module names.

## 1. 5 Values You Must Prepare

When calling the Rust API, the frontend must prepare at least the following values:

1. `X-API-Key`
2. `mineru_token`
3. `base_url`
4. `api_key`
5. `model`

Meaning:

- `X-API-Key`: Your own Rust backend access key.
- `mineru_token`: MinerU's API key.
- `base_url`: The OpenAI-compatible URL of the model service.
- `api_key`: The API key of the model service.
- `model`: The model name.

Optional but recommended fields for frontend support:

- `translation.math_mode`: Formula translation mode.
  - `direct_typst`: Default mode, which directly outputs the text along with the inline math using `$...$`.
  - `placeholder`: A conservative mode for compatibility with older formula protection chains.

## 2. Call Sequence

Recommended frontend sequence:

1. Upload PDF.
2. Create a task using the `upload_id` returned from the upload.
3. Poll the task status.
4. After success, download the PDF / Markdown / Bundle.

## 3. Upload PDF

Request:

```http
POST /api/v1/uploads
X-API-Key: your-rust-api-key
Content-Type: multipart/form-data
```

Frontend Example:

```ts
async function uploadPdf(file: File, backendKey: string, developerMode = false) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("developer_mode", String(developerMode));

  const resp = await fetch("http://127.0.0.1:41000/api/v1/uploads", {
    method: "POST",
    headers: {
      "X-API-Key": backendKey,
    },
    body: formData,
  });

  const data = await resp.json();
  if (!resp.ok || data.code !== 0) {
    throw new Error(data.message || "upload failed");
  }
  return data.data;
}
```

Upon success, you will receive:

```json
{
  "upload_id": "20260327-abc123",
  "filename": "paper.pdf",
  "bytes": 1832451,
  "page_count": 18,
  "uploaded_at": "2026-03-27T18:20:31+08:00"
}
```

Upload Restrictions:

- By default, the backend does not impose additional restrictions on PDF size and page count.
- If the deployment environment is configured with `RUST_API_UPLOAD_MAX_BYTES` / `RUST_API_UPLOAD_MAX_PAGES`, the actual limits received from the server should be considered.

## 4. Create Task

Request:

```http
POST /api/v1/jobs
X-API-Key: your-rust-api-key
Content-Type: application/json
```

Explanation:

- The value `workflow: "book"` represents the official protocol value for the complete main pipeline.
- The OCR provider is selected based on `ocr.provider`, not `workflow`.
- If you only want to run OCR, first use `POST /api/v1/uploads` to obtain the `upload_id`, and then use `POST /api/v1/jobs` with `workflow="ocr"` and `source.upload_id` (the old `POST /api/v1/ocr/jobs` has been removed as of 2026-10-18).
- For local debugging, you can use `retainpdf-pipeline provider-case`; the production API main chain is orchestrated by the Rust `job_runner`.
- If you only want to run OCR, prioritize using `retainpdf-pipeline provider-ocr --spec <job_root>/specs/provider.spec.json`.

### 4.1 DeepSeek Example

Recommended request body:

```json
{
  "workflow": "book",
  "source": {
    "upload_id": "20260327-abc123"
  },
  "ocr": {
    "provider": "mineru",
    "mineru_token": "your-mineru-api-key"
  },
  "translation": {
    "base_url": "https://api.deepseek.com/v1",
    "api_key": "your-deepseek-api-key",
    "model": "deepseek-flash",
    "mode": "sci",
    "math_mode": "direct_typst",
    "workers": 50,
    "batch_size": 1,
    "glossary_id": "glossary-20260411-abc123",
    "glossary_entries": [
      {"source": "band gap", "target": "带隙", "note": "materials"}
    ]
  },
  "render": {
    "render_mode": "auto"
  }
}
```

### 4.2 OpenAI-Compatible API Example

```json
{
  "workflow": "book",
  "source": {
    "upload_id": "20260327-abc123"
  },
  "ocr": {
    "provider": "mineru",
    "mineru_token": "your-mineru-api-key"
  },
  "translation": {
    "base_url": "http://127.0.0.1:10001/v1",
    "api_key": "your-openai-compatible-api-key",
    "model": "Q3.5-turbo",
    "mode": "precise",
    "math_mode": "direct_typst",
    "workers": 4,
    "batch_size": 1,
    "glossary_id": "",
    "glossary_entries": []
  },
  "render": {
    "render_mode": "auto"
  }
}
```

Frontend Example:

```ts
type CreateJobPayload = {
  workflow?: "book" | "translate" | "render";
  source: {
    upload_id: string;
  };
  ocr: {
    provider?: "mineru" | "paddle";
    mineru_token: string;
    page_ranges?: string;
  };
  translation: {
    base_url: string;
    api_key: string;
    model: string;
    mode?: "sci" | "precise";
    math_mode?: "placeholder" | "direct_typst";
    workers?: number;
    batch_size?: number;
    rule_profile_name?: string;
    custom_rules_text?: string;
    glossary_id?: string;
    glossary_entries?: Array<{
      source: string;
      target: string;
      note?: string;
    }>;
  };
  render?: {
    render_mode?: string;
    compile_workers?: number;
  };
};

async function createJob(payload: CreateJobPayload, backendKey: string) {
  const resp = await fetch("http://127.0.0.1:41000/api/v1/jobs", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-API-Key": backendKey,
    },
    body: JSON.stringify(payload),
  });

  const data = await resp.json();
  if (!resp.ok || data.code !== 0) {
    throw new Error(data.message || "create job failed");
  }
  return data.data;
}
```

### 4.3 Current Mandatory Validation

`POST /api/v1/jobs` currently enforces validation of:

- `source.upload_id`
- `ocr.mineru_token`
- `translation.base_url`
- `translation.api_key`
- `translation.model`

In addition:

- `base_url` must start with `http://` or `https://`.

The current agreement for `translation.math_mode`:

- If not specified, it defaults to `direct_typst`.
- If the frontend wants to expose an experimental switch, the text should directly indicate "Direct output experiment mode for formulas".
- `direct_typst` only affects the formula processing link in the translation stage and does not change the way the rendering interface is called.

### 4.4 How to Pass a Glossary

Recommended approach:

- The frontend should first call `POST /api/v1/glossaries` to save the "naming glossary" list, and then only pass `translation.glossary_id` in the task.
- If it's only a temporary glossary for a single task, pass `translation.glossary_entries` directly.
- If the frontend has an Excel file, the backend does not directly parse Excel files.
- If the frontend only has a CSV text file, it can first call `POST /api/v1/glossaries/parse-csv` to convert it into a standard entry.

Merge Rules:

- The naming glossary is the base layer.
- `glossary_entries` in the task is the override layer.
- For the same `source`, the entry in the task overrides the entry.

Current behavior boundary:

- Glossary v1 only participates in prompt injection and result statistics.
- It does not perform forced text replacement after translation is complete.

## 5. Polling Task Status

Request:

```http
GET /api/v1/jobs/{job_id}
X-API-Key: your-rust-api-key
```

Frontend Example:

```ts
async function getJob(jobId: string, backendKey: string) {
  const resp = await fetch(`http://127.0.0.1:41000/api/v1/jobs/${jobId}`, {
    headers: {
      "X-API-Key": backendKey,
    },
  });

  const data = await resp.json();
  if (!resp.ok || data.code !== 0) {
    throw new Error(data.message || "get job failed");
  }
  return data.data;
}

async function pollJobUntilDone(jobId: string, backendKey: string) {
  while (true) {
    const job = await getJob(jobId, backendKey);
    const status = job.status;

    if (status === "succeeded" || status === "failed" || status === "canceled") {
      return job;
    }

    await new Promise((resolve) => setTimeout(resolve, 2000));
  }
}
```

The recent job list API will also return the aggregated protocol:

- `items[].invocation`
- `invocation_summary.stage_spec_count`
- `invocation_summary.unknown_count`

Note:

- Do not use `progress.percent >= 90` to determine completion.
- You must use the `status` to determine if it is finished.
- `queued` means the task has been created but may be waiting for an execution slot.
- The task details' `invocation` can be directly used to display the stage spec protocol used by the current task.
  - `invocation.input_protocol`
  - `invocation.stage_spec_schema_version`

## 6. Download Results

Common interfaces:

- PDF: `GET /api/v1/jobs/{job_id}/files/output/translated.pdf`
- Markdown (JSON): `GET /api/v1/jobs/{job_id}/reader/markdown`
- Markdown (raw): `GET /api/v1/jobs/{job_id}/files/output/ocr.md`
- Bundle (zip): `GET /api/v1/jobs/{job_id}/files/output/all.zip`

Old addresses (`/pdf`, `/markdown`, `/markdown?raw=true`, `/download`) have been removed as of 2026-10-18 and return 404. Refer to the download overview [Download Overview](../../docs/api/07-Artifact%20Downloads/01-Download%20Overview.md) for the new addresses.

It is more recommended that the frontend first retrieves the task details or product details and then uses the `actions` returned by the server:

- `actions.download_pdf.url`
- `actions.open_markdown.url`
- `actions.open_markdown_raw.url`
- `actions.download_bundle.url`

## 7. Complete Frontend Example

```ts
async function runPdfTranslateFlow(file: File, config: {
  backendKey: string;
  mineruToken: string;
  modelBaseUrl: string;
  modelApiKey: string;
  model: string;
  mode?: "sci" | "precise";
  mathMode?: "placeholder" | "direct_typst";
}) {
  const upload = await uploadPdf(file, config.backendKey, false);

  const job = await createJob({
    workflow: "book",
    source: {
      upload_id: upload.upload_id,
    },
    ocr: {
      provider: "mineru",
      mineru_token: config.mineruToken,
    },
    translation: {
      base_url: config.modelBaseUrl,
      api_key: config.modelApiKey,
      model: config.model,
      mode: config.mode ?? "sci",
      math_mode: config.mathMode ?? "direct_typst",
      workers: 50,
      batch_size: 1,
    },
    render: {
      render_mode: "auto",
    },
  }, config.backendKey);

  const finalJob = await pollJobUntilDone(job.job_id, config.backendKey);

  if (finalJob.status !== "succeeded") {
    throw new Error(finalJob.stage_detail || "job failed");
  }

  return {
    jobId: finalJob.job_id,
    pdfUrl: finalJob.actions.download_pdf.url,
    markdownUrl: finalJob.actions.open_markdown.url,
    bundleUrl: finalJob.actions.download_bundle.url,
  };
}
```

## 8. Frontend Variable Naming Recommendations

It is recommended that the frontend clearly distinguish between variables:

- `backendKey`: The `X-API-Key` for the Rust API.
- `mineruToken`: MinerU's key.
- `modelBaseUrl`: The URL of the model service.
- `modelApiKey`: The API key of the model service.
- `model`: The model name.
- `mathMode`: The formula translation mode, defaulting to `direct_typst`.

## 9. When to Enable `math_mode`

By default, `direct_typst` is recommended. If the frontend wants to expose a switch, it should be placed in the advanced options, but `placeholder` should not be the default value.

- For regular tasks: Do not specify, or explicitly specify `direct_typst`.
- Only use `placeholder` when you need to revert to the old formula protection chain.
- If the frontend wants to create a switch, it is recommended to pass a string directly and avoid inferring whether the document "has many formulas" on the frontend.

This will avoid confusion when integrating with multiple service providers.