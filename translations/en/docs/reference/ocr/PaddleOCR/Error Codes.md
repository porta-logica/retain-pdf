> English translation of [docs/reference/ocr/PaddleOCR/错误码.md](../../../../../../docs/reference/ocr/PaddleOCR/错误码.md). The Chinese original is authoritative.

This is an excerpt from the official error code table. A curated version (including all error codes for the asynchronous interface, HTTP status codes, user-facing messages, how to handle "RetainPDF," and "gaps") can be found at:
[Service Provider Error Codes · PaddleOCR](../../error-codes/ocr/paddle.md).

Error Code | Error Code Description | Suggested Solution
---|---|---
401 | Invalid Token | Check the token. Obtain the token from the link: link
500 | System Error | Please contact the official support or try again later.
10001 | Empty File (HTTP status corresponds to 400) | Please check the file.
10002 | File URL cannot be recognized (HTTP status corresponds to 400) | Please check the URL.
10003 | File size exceeds the limit (HTTP status corresponds to 400) | Please check the file.
10004 | Unsupported file format (HTTP status corresponds to 400) | Please check the file.
10005 | File content cannot be parsed (HTTP status corresponds to 400) | Please check the file.
10006 | Number of pages in the file exceeds the limit (HTTP status corresponds to 400) | Please check the file.
10007 | Incorrect model parameters (HTTP status corresponds to 400) | The model does not exist. Please check the model name.
10008 | Incorrect request parameters (HTTP status corresponds to 400) | The "optionalPayload" or "extraFormats" parameter is incorrect. Please correct it according to the "data.errorMsg" prompt.
10009 | Only 100 tasks are allowed to be created for the same "batchId" (HTTP status corresponds to 400) | Please change the "batchId".
10010 | Task submission queue is full | Please try again later.
11001 | "jobId" does not exist (HTTP status corresponds to 404) | Please check the "jobId".
11002 | Job has expired (HTTP status corresponds to 400) | Please change the "JobId".
11003 | Job parsing failed (HTTP status corresponds to 200) | Parsing failed. See "data.errorMsg" for the specific reason.
12001 | Daily page limit reached (HTTP status corresponds to 403) | Exceeded the daily limit. Please refer to the quota documentation for information on how to increase the limit.
12002 | Request frequency too high (HTTP status corresponds to 429) | Please try again later.