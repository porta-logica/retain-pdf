> English translation of [docs/reference/LLM_api/DeepSeek/错误码.md](../../../../../../docs/reference/LLM_api/DeepSeek/错误码.md). The Chinese original is authoritative.

This is a direct excerpt from the official error code page. A revised version (including user prompts, how RetainPDF handles issues, and information about missing data) can be found at:
[Service Provider Error Codes · DeepSeek](../../error-codes/llm/deepseek.md).

When using the DeepSeek API, you may encounter the following errors. Below is a list of the reasons for these errors and their corresponding solutions.

Error Code | Description
---|---
400 - Invalid Format | Reason: The request body has an incorrect format.
Solution: Please modify the request body according to the error message.
401 - Authentication Failed | Reason: Incorrect API key, authentication failed.
Solution: Please verify that your API key is correct. If you do not have an API key, please create one first.
402 - Insufficient Balance | Reason: Insufficient balance in your account.
Solution: Please check your account balance and proceed to the recharge page to top up your account.
422 - Invalid Parameter | Reason: Incorrect parameters in the request body.
Solution: Please modify the relevant parameters according to the error message.
429 - Rate Limit Exceeded | Reason: The request rate (TPM or RPM) has reached the limit.
Solution: Please plan your request rate appropriately.
500 - Server Error | Reason: Internal server error.
Solution: Please wait and try again. If the problem persists, please contact us for assistance.
503 - Server Overloaded | Reason: The server is experiencing high load.
Solution: Please try your request again later.