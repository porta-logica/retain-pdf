> English translation of [backend/relay/README.md](../../../../backend/relay/README.md). The Chinese original is authoritative.

# retainpdf-relay: Translation relay service for per-page pricing

Details about the plan and user-defined rules can be found in the [subscription for per-page translation](../../docs/ops/planning/translation-subscription/20261127-Subscription%20Model%20for%20Translated%20Content%20(Sold%20by%20Page).md).
The desktop version still translates on the user's computer. When you choose the "RetainPDF subscription," OCR and model requests go through here, using our key.

- The **key is only in the server's environment variables**; the library only stores the variable name. Invitation codes, device tokens, and order credentials are only stored as SHA-256 hashes.
- The client only receives the device token and the credentials for each order (valid only for that order, with a token limit, and expires upon settlement or timeout).
- When forwarding, the model is changed to the one assigned to this tier (the client cannot choose this). Response headers from the upstream server are not returned, and information like the key is removed from error messages.
- **No management endpoint** is provided: all backend operations are commands executed on the server.

## Endpoint

| Method | Address | Authentication | Functionality |
|---|---|---|---|
| `POST` | `/v1/devices/activate` | None | `{invite_code, device_name}` → {device_token}; one invitation code can only be linked to one device (returns `409`). |
| `GET` | `/v1/me` | Device token | Tier, end date of the current period, page quota for the current period, and remaining pages. |
| `POST` | `/v1/orders` | Device token | Create an order: `{mode: classic|agent, pages, job_ref?}`. A preliminary charge of `pages × 1 or 3` is applied. Insufficient quota results in a `402` error. A maximum of 3 orders can be active concurrently. |
| `POST` | `/v1/orders/{id}: Charge the minimum of the preliminary charge and the calculated fee (calculated pages × multiplier). The calculated pages cannot exceed the number of OCR pages seen by the relay. |
| `POST` | `/v1/orders/{id}>/cancel` | Device token | The preliminary charge is fully refunded. |
| `POST` | `/relay/anthropic/v1/messages` | Order credential (`x-api-key`) | Forwards to the Anthropic connection for this tier. |
| `POST` | `/relay/openai/v1/chat/completions`, `/relay/openai/v1/responses` | Order credential (`Bearer`) | Forwards to the OpenAI connection for this tier. |
| `POST` | `/relay/glm/api/paas/v4/layout_parsing` | Order credential (`Bearer`) | Forwards to GLM-OCR; rejects requests if the number of OCR pages reaches the page limit for the order. |

The token limit for this order ( `pages × the per-page limit for this tier`) is used. If the order exceeds this limit, a `429 order_token_budget_exceeded` error is returned.
If an order remains open for more than 24 hours without being settled, the service will charge for the used tokens, converting them into pages every 10 minutes, and the remaining tokens will be refunded.

## Backend Commands

```
export RELAY_DB=/var/lib/retainpdf-relay/relay.sqlite
retainpdf-relay admin tier-set --tier classic --protocol anthropic --base-url https://api.anthropic.com/v1 \
--model claude-haiku-5-5 --key-env RELAY_KEY_ANTHROPIC --per-page-tokens 40000
retainpdf-relay admin tier-set --tier agent --protocol anthropic --base-url https://api.anthropic.com/v1 \
--model claude-haiku-5-5 --key-env RELAY_KEY_ANTHROPIC --per-page-tokens 80000
retainpdf-relay admin tier-set --tier ocr --protocol glm_ocr --base-url https://open.bigmodel.cn/api/paas/v4/layout_parsing \
--model glm-ocr --key-env RELAY_KEY_ZHIPU
retainpdf-relay admin tier-show
retainpdf-relay admin invite-create --plan standard --note 内测-张三 # The invitation code will only be displayed once.
retainpdf-relay admin credits-grant --account acct_… --pages 200 --note 补偿
retainpdf-relay admin renew --account acct_… [--plan pro]
retainpdf-relay admin device-unbind acct_… / account-disable acct_…
retainpdf-relay admin accounts
retainpdf-relay admin usage --since 2026-12-01
```

Tier levels: `basic` 400 pages, `standard` 1200 pages, `pro` 2400 pages / 30 days (¥9.9 / ¥29.9 / ¥59.9, unified price); `--months N` creates N consecutive periods, with each period generating one invitation code; unused credits in the current period are reset to zero.

## Running

```bash
RELAY_DB=relay.sqlite RELAY_PUBLIC_URL=https://relay.example.com:8443 \
RELAY_KEY_ANTHROPIC=… RELAY_KEY_ZHIPU=… \
retainpdf-relay serve --listen 127.0.0.1:8790
```

Deployment (not yet implemented): Only listens on the local machine; the upstream reverse proxy automatically handles certificate generation and only serves HTTPS;
Runs under a dedicated system user; keys are stored in environment files that only the user can read (systemd `EnvironmentFile`, permissions 600); each key has spending limits and alerts configured in the provider's console.

## Testing

`cargo test -p retainpdf-relay`: Tests arithmetic (tier levels, multipliers, calculations, timeouts), data sanitization, usage parsing; end-to-end tests (using a local upstream mock) cover activation, order creation, forwarding, calculations,
token limits, cancellation, timeouts, key leakage prevention, and ensure that the original text is not stored in the database.
