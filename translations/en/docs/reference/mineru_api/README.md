> English translation of [docs/reference/mineru_api/README.md](../../../../../docs/reference/mineru_api/README.md). The Chinese original is authoritative.

# MinerU API Documentation

This document provides information about the MinerU external API and usage instructions for projects.
It differs from `paddle_ocr_api/` in the following ways:

- `paddle_ocr_api/`: Documentation for RetainPDF's OCR adapter.
- `mineru_api/`: Official MinerU API reference.

If you need to modify the OCR integration for the RetainPDF main branch, refer to [paddle_ocr_api/README.md](../../core/paddle_ocr_api/README.md) and [Rust API Documentation](../../core/rust_api/README.md) first.

MinerU offers two types of document parsing APIs to meet different requirements:

🎯 **Precise Parsing API:** Requires a token. Supports single or batch files, and outputs tables, formulas, and multiple formats.
⚡ **Agent Lightweight Parsing API:** No login required. Rate limiting based on IP address to prevent abuse. Designed for AI agent workflows.

Comparison Table

| Feature             | 🎯 Precise Parsing API                               | ⚡ Agent Lightweight Parsing API                           |
|----------------------|----------------------------------------------------|-----------------------------------------------------------|
| Requires Token?    | ✅ Yes                                            | ❌ No (IP rate limiting)                               |
| API Endpoint        | /api/v4/extract/task or /api/v4/file-urls/batch | /api/v1/agent/parse/url or /api/v1/agent/parse/file       |
| Model Version       | pipeline (default) / vlm (recommended) / MinerU-HTML | Fixed pipeline lightweight model                           |
| File Size Limit     | ≤ 200MB                                          | ≤ 10MB                                                  |
| Page Limit          | ≤ 600 pages                                        | ≤ 20 pages                                               |
| Batch Support       | ✅ Yes (≤ 200)                                   | ❌ Single file only                                         |
| Output Format       | Zip file containing Markdown, JSON, and exportable to docx/html/latex | Markdown only (CDN link)                                 |
| Invocation Method | Asynchronous (submit → poll)                     | Asynchronous (submit → poll)                            |

🎯 **Precise Parsing API**

Requires a token. Supports the pipeline, vlm, and MinerU-HTML models. Supports both single files and batch processing.

Overview

The MinerU Precise Parsing API is designed for complex documents that require high precision and deep, structured extraction. It intelligently recognizes and processes various complex layouts, multi-modal content (e.g., tables, mathematical formulas, charts, images, multi-column layouts), and converts document content into high-quality structured data.

Key Features:

*   **Extreme Accuracy:** Provides industry-leading parsing accuracy, especially for non-standard and complex documents.
*   **Deep Structure:** Not just text extraction, but also a deep understanding of the document's layout and semantics, outputting structured data with rich hierarchical relationships.
*   **Multi-Modal Support:** Comprehensive support for accurate recognition and extraction of various content types, including text, tables, images, and formulas.
*   **Complex Layout Adaptation:** Effectively handles complex document scenarios such as scanned documents, disordered layouts, and watermarks.

File Restrictions:

| Restriction            | Limit Value |
|-------------------------|-------------|
| Maximum File Size      | 200 MB      |
| Maximum Page Count     | 600 pages   |
| Supported File Types   | PDF, Images (png/jpg/jpeg/jp2/webp/gif/bmp), Doc, Docx, Ppt, PPTx |

Single File Parsing

Creating a Parsing Task

This section describes how to create a parsing task via the API. Users must first obtain a token. Note:

*   The maximum file size is 200MB, and the maximum number of pages is 600.
*   Each account has a daily quota of 2000 pages with high priority. Pages exceeding this limit will have a lower priority.
*   Due to network limitations, requests to URLs from foreign countries (e.g., github, aws) may time out.
*   This API does not support direct file uploads.
*   The header must include the `Authorization` field in the format `Bearer <space> <token>`.

Python Request Example (for pdf, doc, ppt, and image files):

```python
import requests

token = "your_api_token"
url = "https://mineru.net/api/v4/extract/task"
header = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {token}"
}
data = {
    "url": "https://cdn-mineru.openxlab.org.cn/demo/example.pdf",
    "model_version": "vlm"
}

res = requests.post(url, headers=header, json=data)
print(res.status_code)
print(res.json())
print(res.json()["data"])
```

Python Request Example (for HTML files):

```python
import requests

token = "your_api_token"
url = "https://mineru.net/api/v4/extract/task"
header = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {token}"
}
data = {
    "url": "https://****",
    "model_version": "MinerU-HTML"
}

res = requests.post(url, headers=header, json=data)
print(res.status_code)
print(res.json())
print(res.json()["data"])
```

CURL Request Example (for pdf, doc, ppt, and image files):

```bash
curl --location --request POST 'https://mineru.net/api/v4/extract/task' \
--header 'Authorization: Bearer ***' \
--header 'Content-Type: application/json' \
--header 'Accept: */*' \
--data-raw '{
    "url": "https://cdn-mineru.openxlab.org.cn/demo/example.pdf",
    "model_version": "vlm"
}'
```

CURL Request Example (for HTML files):

```bash
curl --location --request POST 'https://mineru.net/api/v4/extract/task' \
--header 'Authorization: Bearer ***' \
--header 'Content-Type: application/json' \
--header 'Accept: */*' \
--data-raw '{
    "url": "https://****",
    "model_version": "MinerU-HTML"
}'
```

Request Parameter Description

| Parameter  | Type     | Required | Example                                        | Description                                                                                                                                                                                                                                                                                           |
|------------|----------|----------|------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `url`      | string   | Yes      | `https://static.openxlab.org.cn/opendatalab/pdf/demo.pdf` | The URL of the file, supporting .pdf, .doc, .docx, .ppt, .pptx, images (png/jpg/jpeg/jp2/webp/gif/bmp), and .html formats.                                                                                                                                                                        |
| `is_ocr`   | bool     | No       | `false`                                          | Whether to enable the OCR function. Default is `false` and is only valid for the `pipeline` and `vlm` models.                                                                                                                                                                                             |
| `enable_formula` | bool     | No       | `true`                                           | Whether to enable formula recognition. Default is `true` and is only valid for the `pipeline` and `vlm` models.  Note: For the `vlm` model, this parameter only affects the parsing of inline formulas.                                                                                                 |
| `enable_table`  | bool     | No       | `true`                                           | Whether to enable table recognition. Default is `true` and is only valid for the `pipeline` and `vlm` models.                                                                                                                                                                                             |
| `language` | string   | No       | `ch`                                             | Specifies the document language. Default is `ch`.  Valid values can be found in the language value reference.  Only valid for the `pipeline` and `vlm` models.                                                                                                                                   |
| `data_id`  | string   | No       | `abc**`                                          | The data ID associated with the parsing object. Composed of uppercase and lowercase English letters, numbers, underscores (_), hyphens (-), and periods (.).  Must not exceed 128 characters.  Used to uniquely identify your business data.                                                                   |
| `callback` | string   | No       | `http://127.0.0.1/callback`                    | The URL where the parsing results will be sent. Supports HTTP and HTTPS protocols. If this field is empty, you must periodically poll the parsing results. The callback endpoint must support the POST method, UTF-8 encoding, and `Content-Type: application/json` data transmission. The parameters `checksum` and `content` will be included. The MinerU parsing service will call your callback endpoint to return the detection results. |
| | | | | The `checksum` is a string composed of the user UID, a seed, and the content, generated using the SHA256 algorithm. The user UID can be found in your user center. To prevent tampering, you can generate a string using the above algorithm when you receive the push results and verify it against the checksum. |
| | | | | The `content` is a JSON string that you must parse and convert back into a JSON object.  See the task result return example for an example of the content structure.                                                                                                                                                                                              |
| | | | |  If your server's callback endpoint receives a push from the MinerU parsing service and returns an HTTP status code of 200, it indicates successful receipt.  Any other HTTP status codes are considered failures.  In case of a failed receipt, MinerU will attempt to push the detection results up to 5 times before stopping.  If the receipt fails after 5 attempts, please check the status of your callback endpoint. |
| `seed`     | string   | No       | `abc**`                                          | A random string used for signing the callback request. Composed of English letters, numbers, and underscores, and must not exceed 64 characters. You can define this string. Used to verify that the request originated from the MinerU parsing service when receiving content security callbacks. |
| | | | | This field must be provided when using a callback.                                                                                                                                                                                                                                                              |
| `extra_formats` | array of strings | No | `["docx","html"]` |  Defaults to Markdown and JSON. This parameter only supports docx, html, and latex.  It is not valid for HTML files. |
| `page_ranges` | string | No | `1-600` | Specifies the page range, in the format of a comma-separated string. For example: "2,4-6" means to select page 2, page 4 to page 6 (including 4 and 6, the result is [2,4,5,6]); "2--2" means to select from page 2 to the second-to-last page (where "-2" represents the second-to-last page). |
| `model_version` | string | No | `vlm` | MinerU model version, with three options: pipeline, vlm, and MinerU-HTML. The default is pipeline.  If parsing an HTML file, you must explicitly specify `MinerU-HTML`.  If parsing a non-HTML file, you can choose pipeline or vlm. |
| `no_cache` | boolean | No | `false` | Whether to bypass the cache. Default is `false`.  The API server caches URL content for a period of time. Setting this to `true` will ignore the cached results and retrieve the latest content from the URL. |
| `cache_tolerance` | integer | No | 900 | Cache tolerance time (in seconds). Default is 900 (15 minutes). Represents the valid time of the URL content cache. This parameter is only valid when `no_cache` is `false`. |

Response Parameter Description

| Parameter | Type    | Example            | Description                                                                                                                                       |
|-----------|---------|--------------------|---------------------------------------------------------------------------------------------------------------------------------------------------|
| `code`    | int     | 0                  | API status code. 0 indicates success.                                                                                                                |
| `msg`     | string  | `ok`               | API processing message. "ok" indicates success.                                                                                                       |
| `trace_id`| string  | `c876cd60b202f2396de1f9e39a1b0172` | Request ID.                                                                                                                               |
| `data.task_id`   | string  | `a90e6ab6-44f3-4554-b459-b62fe4c6b436` | Extraction task ID, used to query task results.                                                                                             |
| `data.data_id` | string | `abc**`           | The data ID associated with the parsing object.                                                                                                |
| `data.state`   | string  | `done`             | Task processing status. `done`: completed, `pending`: queued, `running`: in progress, `failed`: failed, `converting`: format conversion in progress. |
| `data.full_zip_url` | string | `https://cdn-mineru.openxlab.org.cn/pdf/018e53ad-d4f1-475d-b380-36bf24db9914.zip` | URL of the compressed file containing the parsing results.                                                                                                       |
| `data.err_msg` | string | `File format not supported, please upload a file of the required type.` | Error message for parsing failures (only valid when `state=failed`).                                                                                                      |
| `data.extract_progress.extracted_pages` | int | `1` | Number of pages extracted from the document (valid only when `state=running`).                                                                                                      |
| `data.extract_progress.start_time` | string | `2025-01-20 11:43:20` | Document parsing start time (valid only when `state=running`).                                                                                                     |
| `data.extract_progress.total_pages` | int | `2` | Total number of pages in the document (valid only when `state=running`).                                                                                                     |

Response Example

```json
{
  "code": 0,
  "data": {
    "task_id": "a90e6ab6-44f3-4554-b4***",
    "state": "running",
    "err_msg": "",
    "extract_progress": {
      "extracted_pages": 1,
      "total_pages": 2,
      "start_time": "2025-01-20 11:43:20"
    }
  },
  "msg": "ok",
  "trace_id": "c876cd60b202f2396de1f9e39a1b0172"
}
```

```json
{
  "code": 0,
  "data": {
    "task_id": "47726b6e-46ca-4bb9-******",
    "state": "done",
    "full_zip_url": "https://cdn-mineru.openxlab.org.cn/pdf/018e53ad-d4f1-475d-b380-36bf24db9914.zip",
    "err_msg": ""
  },
  "msg": "ok",
  "trace_id": "c876cd60b202f2396de1f9e39a1b0172"
}
```

Batch File Parsing

Local File Batch Upload and Parsing

This section describes how to use the API for batch uploading and parsing of local files.  This API allows you to request upload links for multiple files, and after uploading the files, the system will automatically submit parsing tasks.  Note:

*   The requested upload links are valid for 24 hours. Please complete the file uploads within the validity period.
*   When uploading files, do not set the `Content-Type` request header.
*   After the files are uploaded, you do not need to call the submit parsing task API. The system will automatically scan the completed files and submit the parsing tasks.
*   A single request can request links for up to 200 files.
*   The header must include the `Authorization` field in the format `Bearer <space> <token>`.

Python Request Example (for pdf, doc, ppt, and image files):

```python
import requests

token = "your_api_token"
url = "https://mineru.net/api/v4/file-urls/batch"
header = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {token}"
}
data = {
    "files": [
        {"name":"demo.pdf", "data_id": "abcd"}
    ],
    "model_version":"vlm"
}
file_path = ["demo.pdf"]
try:
    response = requests.post(url, headers=header, json=data)
    if response.status_code == 200:
        result = response.json()
        print('response success. result:{}'.format(result))
        if result["code"] == 0:
            batch_id = result["data"]["batch_id"]
            urls = result["data"]["file_urls"]
            print('batch_id:{},urls:{}'.format(batch_id, urls))
            for i in range(0, len(urls)):
                with open(file_path[i], 'rb') as f:
                    res_upload = requests.put(urls[i], data=f)
                    if res_upload.status_code == 200:
                        print(f"{urls[i]} upload success")
                    else:
                        print(f"{urls[i]} upload failed")
        else:
            print('apply upload url failed,reason:{}'.format(result["msg"]))
    else:
        print('response not success. status:{} ,result:{}'.format(response.status_code, response))
except Exception as err:
    print(err)
```

Python Request Example (for HTML files):

```python
import requests
```

```python
import requests

token = "replace with your API token"
url = "https://mineru.net/api/v4/file-urls/batch"
header = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {token}"
}
data = {
    "files": [
        {"name": "demo.html", "data_id": "abcd"}
    ],
    "model_version": "MinerU-HTML"
}
file_path = ["demo.html"]

try:
    response = requests.post(url, headers=header, json=data)
    if response.status_code == 200:
        result = response.json()
        print('response success. result:', result)
        if result["code"] == 0:
            batch_id = result["data"]["batch_id"]
            urls = result["data"]["file_urls"]
            print('batch_id:', batch_id, 'urls:', urls)
            for i in range(0, len(urls)):
                with open(file_path[i], 'rb') as f:
                    res_upload = requests.put(urls[i], data=f)
                    if res_upload.status_code == 200:
                        print(f"{urls[i]} upload success")
                    else:
                        print(f"{urls[i]} upload failed")
        else:
            print('apply upload url failed, reason:', result["msg"])
    else:
        print('response not success. status:', response.status_code, ', result:', response)
except Exception as err:
    print(err)

# Example CURL request (for PDF, DOC, PPT, image files):
# curl --location --request POST 'https://mineru.net/api/v4/file-urls/batch' \
# --header 'Authorization: Bearer ***' \
# --header 'Content-Type: application/json' \
# --header 'Accept: */*' \
# --data-raw '{
#     "files": [
#         {"name":"demo.pdf", "data_id": "abcd"}
#     ],
#     "model_version": "vlm"
# }'

# Example CURL request (for HTML files):
# curl --location --request POST 'https://mineru.net/api/v4/file-urls/batch' \
# --header 'Authorization: Bearer ***' \
# --header 'Content-Type: application/json' \
# --header 'Accept: */*' \
# --data-raw '{
#     "files": [
#         {"name":"demo.html", "data_id": "abcd"}
#     ],
#     "model_version": "MinerU-HTML"
# }'

# Example CURL file upload:
# curl -X PUT -T /path/to/your/file.pdf 'https://****'

# Request body parameter descriptions:

# Parameter | Type | Required | Example | Description
# --------- | -------- | -------- | -------- | -----------
# enable_formula | bool | No | true | Whether to enable formula recognition (default: true).  Only valid for pipeline and vlm models. Note: For vlm models, this parameter only affects inline formulas.
# enable_table | bool | No | true | Whether to enable table recognition (default: true). Only valid for pipeline and vlm models.
# language | string | No | ch | Specifies the document language (default: ch).  Valid values are listed in the language value reference. Only valid for pipeline and vlm models.
# file.name | string | Yes | demo.pdf | Filename. Supports .pdf, .doc, .docx, .ppt, .pptx, images (png/jpg/jpeg/jp2/webp/gif/bmp), and .html formats. We strongly recommend including the correct file extension in the filename.
# file.is_ocr | bool | No | true | Whether to enable OCR (default: false). Only valid for pipeline and vlm models.
# file.data_id | string | No | abc** | Data ID corresponding to the parsing object.  Must consist of uppercase and lowercase English letters, numbers, underscores (_), hyphens (-), and periods (.).  Must not exceed 128 characters.  Can be used to uniquely identify your business data.
# file.page_ranges | string | No | 1-600 | Specifies the page range. Format: comma-separated string. For example: "2,4-6" means pages 2, 4, 5, and 6 (inclusive). "2--2" means from page 2 to the second-to-last page.
# callback | string | No | http://127.0.0.1/callback | URL for receiving parsing results. Supports HTTP and HTTPS protocols. If this field is empty, you must poll the parsing results periodically. The callback interface must support the POST method, UTF-8 encoding, Content-Type:application/json data transmission, and parameters checksum and content. The parsing interface sets the checksum and content according to the following rules and format, calls your callback interface to return the detection results.
#   checksum: A string formed by concatenating the user UID + seed + content, generated using the SHA256 algorithm.  You can find your user UID in your personal center. To prevent tampering, you can generate a string using the above algorithm when you receive the push result and verify it against the checksum.
#   content: A JSON string that you must parse and convert back into a JSON object.  See the task query result return example for an example of the content format, which corresponds to the data section of the task query result.
# Note: If your server-side callback interface receives a push result from the Mineru parsing service and returns an HTTP status code of 200, it indicates successful reception. All other HTTP status codes are considered failures. If the reception fails, Mineru will repeatedly push the detection result up to 5 times until it is successfully received. If it is not received successfully after 5 repeated pushes, it will not be pushed again. We recommend that you check the status of your callback interface.
# seed | string | No | abc** | A random string used for signing the callback notification request. Must consist of English letters, numbers, and underscores (_), and must not exceed 64 characters.  You define this value to verify that the request originated from the Mineru parsing service when receiving a content security callback notification.
# Note: This field must be provided when using a callback.
# extra_formats | [string] | No | ["docx","html"] | Default export formats are markdown and json.  No need to set these. This parameter only supports one or more of docx, html, and latex.  Invalid for files with the HTML format.
# model_version | string | No | vlm | Mineru model version. Three options: pipeline, vlm, MinerU-HTML. Default: pipeline. If parsing an HTML file, you must explicitly specify model_version as MinerU-HTML. If it is not an HTML file, you can choose pipeline or vlm.

# Response parameter descriptions:

# Parameter | Type | Example | Description
# --------- | -------- | -------- | -----------
# code | int | 0 | API status code. Success: 0
# msg | string | ok | API processing message. Success: "ok"
# trace_id | string | c876cd60b202f2396de1f9e39a1b0172 | Request ID
# data.batch_id | string | 2bb2f0ec-a336-4a0a-b61a-**** | Batch extraction task ID, which can be used to query parsing results in batches.
# data.file_urls | [string] | ["https://mineru.oss-cn-shanghai.aliyuncs.com/api-upload/***"] | File upload URLs.

# Example response:
# {
#   "code": 0,
#   "data": {
#     "batch_id": "2bb2f0ec-a336-4a0a-b61a-241afaf9cc87",
#     "file_urls": ["https://***"]
#   },
#   "msg": "ok",
#   "trace_id": "c876cd60b202f2396de1f9e39a1b0172"
# }

# Batch upload API description:
# This API is used for creating extraction tasks in batches.

# Note:
# - A single request cannot contain more than 200 URLs.
# - File size cannot exceed 200MB, and the number of pages cannot exceed 600.
# - Due to network restrictions, GitHub, AWS, and other foreign URLs may time out.
# - The header must include the Authorization field in the format Bearer + space + Token.

# Python request example (for PDF, DOC, PPT, image files):
# import requests
#
# token = "replace with your API token"
# url = "https://mineru.net/api/v4/extract/task/batch"
# header = {
#     "Content-Type": "application/json",
#     "Authorization": f"Bearer {token}"
# }
# data = {
#     "files": [
#         {"url": "https://cdn-mineru.openxlab.org.cn/demo/example.pdf", "data_id": "abcd"}
#     ],
#     "model_version": "vlm"
# }
# try:
#     response = requests.post(url, headers=header, json=data)
#     if response.status_code == 200:
#         result = response.json()
#         print('response success. result:', result)
#         if result["code"] == 0:
#             batch_id = result["data"]["batch_id"]
#             print('batch_id:', batch_id)
#         else:
#             print('submit task failed, reason:', result["msg"])
#     else:
#         print('response not success. status:', response.status_code, ', result:', response)
# except Exception as err:
#     print(err)

# Python request example (for HTML files):
# import requests
#
# token = "replace with your API token"
# url = "https://mineru.net/api/v4/extract/task/batch"
# header = {
#     "Content-Type": "application/json",
#     "Authorization": f"Bearer {token}"
# }
# data = {
#     "files": [
#         {"url": "https://***", "data_id": "abcd"}
#     ],
#     "model_version": "MinerU-HTML"
# }
# try:
#     response = requests.post(url, headers=header, json=data)
#     if response.status_code == 200:
#         result = response.json()
#         print('response success. result:', result)
#         if result["code"] == 0:
#             batch_id = result["data"]["batch_id"]
#             print('batch_id:', batch_id)
#         else:
#             print('submit task failed, reason:', result["msg"])
#     else:
#         print('response not success. status:', response.status_code, ', result:', response)
# except Exception as err:
#     print(err)

# Example CURL request (for PDF, DOC, PPT, image files):
# curl --location --request POST 'https://mineru.net/api/v4/extract/task/batch' \
# --header 'Authorization: Bearer ***' \
# --header 'Content-Type: application/json' \
# --header 'Accept: */*' \
# --data-raw '{
#     "files": [
#         {"url": "https://cdn-mineru.openxlab.org.cn/demo/example.pdf", "data_id": "abcd"}
#     ],
#     "model_version": "vlm"
# }'

# Example CURL request (for HTML files):
# curl --location --request POST 'https://mineru.net/api/v4/extract/task/batch' \
# --header 'Authorization: Bearer ***' \
# --header 'Content-Type: application/json' \
# --header 'Accept: */*' \
# --data-raw '{
#     "files": [
#         {"url": "https://***", "data_id": "abcd"}
#     ],
#     "model_version": "MinerU-HTML"
# }'

# Request body parameter descriptions: (See above for detailed descriptions)

# Request body example:
# {
#   "files": [
#     {
#       "url": "https://cdn-mineru.openxlab.org.cn/demo/example.pdf",
#       "data_id": "abcd"
#     }
#   ],
#   "model_version": "vlm"
# }

# Response parameter descriptions: (See above for detailed descriptions)

# Example response:
# {
#   "code": 0,
#   "data": {
#     "batch_id": "2bb2f0ec-a336-4a0a-b61a-241afaf9cc87"
#   },
#   "msg": "ok",
#   "trace_id": "c876cd60b202f2396de1f9e39a1b0172"
# }

# Batch retrieval of task results:
# Use this API to batch query the progress of extraction tasks.

# Python request example:
# import requests
#
# token = "replace with your API token"
# batch_id = "The batch_id returned from the previous batch submission"
# url = f"https://mineru.net/api/v4/extract-results/batch/{batch_id}"
# header = {
#     "Content-Type": "application/json",
#     "Authorization": f"Bearer {token}"
# }
#
# res = requests.get(url, headers=header)
# print(res.status_code)
# print(res.json())
# print(res.json()["data"])

# Example CURL request:
# curl --location --request GET 'https://mineru.net/api/v4/extract-results/batch/{batch_id}' \
# --header 'Authorization: Bearer *****' \
# --header 'Accept: */*'
# Response parameter descriptions: (See above for detailed descriptions)
```

Parameters | Type | Example | Description
---|---|---|---
code | int | 0 | Interface status code. 0 indicates success.
msg | string | ok | Interface processing information. "ok" indicates success.
trace_id | string | c876cd60b202f2396de1f9e39a1b0172 | Request ID
data.batch_id | string | 2bb2f0ec-a336-4a0a-b61a-241afaf9cc87 | Batch ID
data.extract_result.file_name | string | demo.pdf | File name
data.extract_result.state | string | done | Task processing state. "done" indicates completion. "waiting-file" indicates that the system is waiting for file upload to queue and submit the parsing task. "pending" indicates that the task is in the queue. "running" indicates that the task is being processed. "failed" indicates parsing failure. "converting" indicates format conversion in progress.
data.extract_result.full_zip_url | string | https://cdn-mineru.openxlab.org.cn/pdf/018e53ad-d4f1-475d-b380-36bf24db9914.zip | Compressed package of the file parsing result.
For detailed information on parsing results for non-HTML files, please refer to: https://opendatalab.github.io/MinerU/reference/output_files/.  `layout.json` corresponds to the intermediate processing result (middle.json), `_model.json` corresponds to the model inference result (model.json), `_content_list.json` corresponds to the content list (content_list.json), and `full.md` is the Markdown parsing result.

The parsing results for HTML files are slightly different: `full.md` is the Markdown parsing result, and `main.html` is the extracted main content in HTML format.
data.extract_result.err_msg | string | File format not supported. Please upload a file of the correct type. | Reason for parsing failure. This field is valid only when `state=failed`.
data.extract_result.data_id | string | abc | The data ID corresponding to the parsed object.
Note: If `data_id` is passed in the parsing request parameters, the corresponding `data_id` will be returned here.
data.extract_result.extract_progress.extracted_pages | int | 1 | Number of pages parsed from the document. Valid only when `state=running`.
data.extract_result.extract_progress.start_time | string | 2025-01-20 11:43:20 | Document parsing start time. Valid only when `state=running`.
data.extract_result.extract_progress.total_pages | int | 2 | Total number of pages in the document. Valid only when `state=running`.

Response Example

```json
{
  "code": 0,
  "data": {
    "batch_id": "2bb2f0ec-a336-4a0a-b61a-241afaf9cc87",
    "extract_result": [
      {
        "file_name": "example.pdf",
        "state": "done",
        "err_msg": "",
        "full_zip_url": "https://cdn-mineru.openxlab.org.cn/pdf/018e53ad-d4f1-475d-b380-36bf24db9914.zip"
      },
      {
        "file_name": "demo.pdf",
        "state": "running",
        "err_msg": "",
        "extract_progress": {
          "extracted_pages": 1,
          "total_pages": 2,
          "start_time": "2025-01-20 11:43:20"
        }
      }
    ]
  },
  "msg": "ok",
  "trace_id": "c876cd60b202f2396de1f9e39a1b0172"
}
```

Common Error Codes
Error Code | Description | Suggested Solution
---|---|---
A0202 | Token error | Check if the token is correct. Ensure that it has the "Bearer" prefix or obtain a new token.
A0211 | Token expired | Obtain a new token.
-500 | Parameter error | Ensure that the parameter types and Content-Type are correct.
-10001 | Service error | Please try again later.
-10002 | Request parameter error | Check the request parameter format.
-60001 | Failed to generate upload URL | Please try again later.
-60002 | Failed to retrieve matching file format | File type detection failed. Ensure that the file name and link contain the correct suffix (pdf, doc, docx, ppt, pptx, png, jpg), and that the file is one of these types.
-60003 | File read error | Check if the file is corrupted and try uploading it again.
-60004 | Empty file | Please upload a valid file.
-60005 | File size exceeds limit | Check the file size. The maximum supported size is 200MB.
-60006 | Number of pages exceeds limit | Split the file and try again.
-60007 | Model service temporarily unavailable | Please try again later or contact technical support.
-60008 | File read timeout | Check if the URL is accessible.
-60009 | Task submission queue is full | Please try again later.
-60010 | Parsing failed | Please try again later.
-60011 | Failed to retrieve valid file | Ensure that the file has been uploaded.
-60012 | Task not found | Ensure that the task_id is valid and has not been deleted.
-60013 | No permission to access this task | You can only access tasks that you have submitted.
-60014 | Cannot delete tasks that are running | Deleting tasks that are running is not supported.
-60015 | File conversion failed | You can manually convert the file to PDF and then upload it.
-60016 | File conversion failed | File conversion to the specified format failed. Try exporting to a different format or retrying.
-60017 | Retry limit reached | Please try again after the model is upgraded.
-60018 | Daily parsing task limit reached | Please try again tomorrow.
-60019 | HTML file parsing quota exceeded | Please try again tomorrow.
-60020 | File splitting failed | Please try again later.
-60021 | Failed to read the number of pages in the file | Please try again later.
-60022 | Web page read failed | This may be due to network issues or rate limiting. Please try again later.