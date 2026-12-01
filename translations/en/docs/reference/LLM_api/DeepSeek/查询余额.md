> English translation of [docs/reference/LLM_api/DeepSeek/查询余额.md](../../../../../../docs/reference/LLM_api/DeepSeek/查询余额.md). The Chinese original is authoritative.

## DeepSeek Balance Query

The official DeepSeek balance query API is used to check if the current API account has sufficient balance for making calls. If RetainPDF needs to perform DeepSeek Key validation on the frontend or backend, this API can be used to supplement the detection of issues like "402 Insufficient Balance."

## API Endpoint

```http
GET https://api.deepseek.com/user/balance
Authorization: Bearer <DEEPSEEK_API_KEY>
Accept: application/json
```

Note: This API endpoint does not include `/v1`. The default `base_url` for the chat API in the project is `https://api.deepseek.com/v1`, but the balance API should be called using `https://api.deepseek.com/user/balance`, and should not be concatenated as `https://api.deepseek.com/v1/user/balance`.

## curl Example

```bash
curl -L -X GET "https://api.deepseek.com/user/balance" \
  -H "Accept: application/json" \
  -H "Authorization: Bearer ${DEEPSEEK_API_KEY}"
```

## Successful Response

```json
{
  "is_available": true,
  "balance_infos": [
    {
      "currency": "CNY",
      "total_balance": "110.00",
      "granted_balance": "10.00",
      "topped_up_balance": "100.00"
    }
  ]
}
```

Field Descriptions:

| Field | Type | Description |
|---|---|---|
| `is_available` | `boolean` | Indicates whether the account has sufficient balance for API calls. |
| `balance_infos` | `object[]` | A list of balances for different currencies. |
| `balance_infos[].currency` | `string` | The currency, which can be `CNY` or `USD`. |
| `balance_infos[].total_balance` | `string` | The total available balance, including granted and topped-up balances. |
| `balance_infos[].granted_balance` | `string` | The unexpired granted balance. |
| `balance_infos[].topped_up_balance` | `string` | The topped-up balance. |

## Recommendations for RetainPDF Integration

- For token connectivity testing, first call `/v1/models` to check if the Key is valid, and then call `/user/balance` to check if the balance is available.
- If `is_available=false` or the API returns `402`, the frontend should display "DeepSeek balance insufficient" instead of just "Key invalid."
- This balance API is only applicable to the official DeepSeek API. If users have configured OpenRouter, Silibase Flow, or other compatible services, this API should not be called.

Reference: DeepSeek Official Documentation: "Get User Balance / 查询余额".