> English translation of [docs/ops/planning/translation-subscription/20261127-按页卖翻译的订阅.md](../../../../../../docs/ops/planning/translation-subscription/20261127-按页卖翻译的订阅.md). The Chinese original is authoritative.

# Subscription for Translation Services Sold by Page

2026-11-27, Proposal, **Not Started**. The user wants to sell translation subscriptions using their own GLM-OCR key and large language model key. This is different from the commercial website version that was discontinued on 10-16:
We won't be reopening the website, and we won't be enabling the frozen multi-user code. The translation will still run on the user's local desktop application, but the OCR and model requests will be routed through our proxy service, using our keys.

## User Requirements (2026-11-27, one question at a time)

1. **Selling Translation, Not AI**: "I'm selling translation, not AI. Isn't that right?" The user is buying translations by the page, without access to the model or the API.
2. **Monthly Subscription**: (Asked "Charge balance per page / Offer a page quota for a monthly subscription / Both?" The user replied, "A subscription is best, as it's more profitable.")
3. **Unified "Page Quota"**: Standard translation costs 1 page credit, agent translation costs 3 page credits (price: ¥0.025 / ¥0.075, exactly three times). Unused credits are reset at the end of the month, and can be purchased at the same price if needed.
4. **Three Tiers, Unified Price**: The backend initially proposed three tiers with "cheaper prices for larger quantities," but the user suggested, "I suggest a uniform price, not cheaper prices based on the number of pages," and we agreed on the following:

| Tier | Price | Page Quota | Price per Page |
|---|---|---|---|
| Basic | ¥9.9 / month | 400 | ¥0.0248 |
| Standard | ¥29.9 / month | 1200 | ¥0.0249 |
| Professional | ¥59.9 / month | 2400 | ¥0.0250 |

Top-up: ¥0.025 / page quota (specific package size to be determined, e.g., ¥5 = 200 page quota).

## Costs (Calculated from the usage data of real local job)

`data/jobs/*/artifacts/token-usage.v1.jsonl`, 80+ successful job, average pages translated:

| | Input per page | Output per page | Cache Hit Ratio |
|---|---|---|---|
| Standard Translation (Haiku 5.5, a few books, a few hundred pages) | ~7000-10000 | ~900-1500 | ~3000 |
| Agent Translation (Haiku 5.5, translated by section) | ~11000-18000 | ~2000-4500 | ~4000 |

Haiku 5.5: Input $0.10 / Output $0.50 per million tokens (requests do not exceed 100,000 tokens); GLM-OCR users report that 100,000 pages cost less than ¥80 (less than ¥0.001 per page, negligible).
Assuming 1 USD = 7.2 CNY:

| | Cost per page | Revenue | Gross Profit |
|---|---|---|---|
| Standard | ~¥0.012 | ¥0.025 | ~52% |
| Agent (Regular books) | ~¥0.024 | ¥0.075 | ~68% |
| Agent (Heavy books, worst case) | ~¥0.04 | ¥0.075 | ~47% |

Therefore, even using the most expensive agent tier, there is a gross profit margin of over 40% (Basic tier worst-case cost: ¥5.3, Standard: ¥16, Professional: ¥32). Not included: payment processing fees (approx. 0.6%),
failed retries (request caching can save a lot), servers, refunds. The real profit from subscriptions comes from the **unused quota** (reset at the end of the month).
The attractiveness of the higher tiers should not rely on discounts, but on benefits that are almost free (priority queuing, quota rollover for one month, etc. - to be determined).

## How to Implement: Desktop Application + Proxy Service

Desktop version ── (token obtained during login + proof of this transaction) ──> Relay service ── (our GLM-OCR / large model key) ──> ZhiPu / Model provider
│
└ Account, subscription, page quota, order creation, metering, rate limiting, settlement

- **Keys are** only used in the relay service, and none are included in the desktop version (including them in the installation package would be equivalent to making them public). Users can still use their own keys (BYOK), and the subscription simply adds a provider option in the settings.
- **The relay service is** designed to be lightweight: It validates the token, checks the quota, replaces it with our key and forwards it, and records usage based on actual consumption. The external interface is the same as what the current client recognizes (Anthropic Messages, OpenAI Chat Completions, GLM-OCR), and the client already supports a custom `base_url` (available for translation and GLM-OCR, see `retainpdf-config/src/providers.rs`). Changes are concentrated in the login, order creation, and quota display sections.
- **It cannot be** a generic large model interface (we are selling translation services, not an API). For each translation, an **order** must be created first, and subsequent requests must include the proof of this order. Quota and tokens are calculated per order:

1. Order creation: The client reports the number of pages and document type (normal / agent). The relay service **pre-deducts** the page quota based on `number of pages × 1 or 3`, and returns the proof of this order and the token limit (e.g., the per-page limit is 3 times the normal usage: approximately 40,000 tokens for normal documents and 80,000 tokens for agent documents/page, to be finalized in the ledger).
2. Forwarding: Only the proof of this order is recognized; the model is determined by the relay service (the client cannot choose a more expensive model); requests exceeding the token limit for this order are rejected; each account and device has concurrency and rate limits.
3. Settlement: After the translation is complete, the payment is based on the **actual number of translated pages**, and any unused pre-deducted quota is refunded; the entire order is refunded if it fails. The number of pages is determined by the relay service (OCR also goes through it, so it knows the number of pages), while the number reported by the client is only used for reconciliation.
4. Orders that have not been settled will automatically be closed after a timeout (e.g., 24 hours), after converting the used tokens, to prevent the pre-deducted quota from being permanently reserved.

- Ready-made features that can be implemented: "Requests with unclear results are automatically retried" (without repeated charges), "Translation failures result in continued translation and OCR without re-payment", and per-page quota in the multi-user version (database v23 `page_quota`, for inspiration only, do not enable multi-user code).

## Key Security (User mentioned on 2026-11-27: "Remember to avoid key leaks")

Our GLM-OCR and large model keys, if leaked, would allow others to use our models with our money. Therefore, we operate with the assumption that they will be targeted and take precautions accordingly:

- **The key is only stored on the transit service's servers:** It is not included in the desktop installation package, the frontend code, the repository, or the CI logs. It should be placed in server environment variables or a key management system (the repository only contains variable names). Files like `.env` should be added to `.gitignore`. Separate keys should be used for development, internal testing, and production environments.
- **The client cannot access the key; it only receives short-term, limited-permission credentials:**
- Login tokens: These can be revoked, and only the hash is stored in the database, not the original value.
- Credentials for each transaction: These are valid only for that specific transaction, have a token limit, and expire after a single settlement or timeout. If compromised, the worst-case scenario is only the limit for that transaction being used, not our key.
- **The key is not included when forwarding:** Before forwarding error messages from the upstream server to the client, the request headers and request body are removed, leaving only the status code and the provider's error code. The transit service's own logs and usage statistics (the usage) do not store the key or complete request headers. Sensitive information (`sk-…`, `Bearer …`, `x-api-key`) is anonymized before being logged.
- **Only HTTPS is used:** The transit service does not provide any "read configuration" or "view environment variables" endpoints. Access to the management backend requires separate authentication and is only allowed on the internal network or with whitelisting.
- **The provider console sets limits:** Each key has daily/monthly spending limits and alerts (which can be configured for models like those from Anthropic and智谱). The transit service also aggregates costs on a daily basis, and if the usage exceeds expectations (e.g., an account uses ten times its usual amount in a single day), the account is automatically suspended and an alert is triggered.
- **What to do if a key is compromised:** Keys can be changed at any time (changing a key only requires updating the server configuration, no need to release a new client version). Login tokens and transaction credentials can be revoked in bulk. This process should be documented in the operations manual, and a dry run should be performed before deployment.
- **The repository adheres to the CLAUDE.md rules:** Do not commit or print keys or tokens. If a user provides a key, do not write it to a file; instead, remind them to invalidate and reissue it.

## Data for the Transit Service (Draft)

| Table | What it stores |
|--------------|-----------------------------------------------|
| `accounts` | Account (login method to be determined), status |
| `devices` | Devices used for login, tokens (revocable), last used time |
| `subscriptions` | Tier, start and end dates of the current period, page quota for the current period, renewal method, status |
| `credit_ledger` | Page quota transactions: issuance (subscription, top-up, compensation), pre-deduction, settlement, refund, zeroing; balance is calculated from the transactions |
| `orders` | One transaction: tier (standard/agent), number of pages, pre-deduction quota, token limit, tokens used, status (open/settled/refunded/expired) |
| `usage` | Each forwarded request: transaction, model, input/output/cache tokens, cost, result; used for reconciliation and analyzing utilization |

## Payments (**Postponed**): User 2026-11-27 "Can we postpone payments for now? We need to focus on other things first.")

First, implement the parts that don't require payments (step 1: invite code + administrator manually issuing quota for internal testing). The following is what was found before postponing, and we will finalize it later:

- Alipay payment codes for individuals cannot be used for website automatic payments: The central bank prohibits the use of personal static payment codes for remote, commercial payments, and there are no callback notifications, so automatic activation is not possible.
- Options for individuals: Alipay "in-person payment" does not require submitting business licenses (has individual limits, originally designed for in-person scanning, some users have been banned, so automatic renewal is not possible); third-party payment processors (one-person payment, ZPAY, XorPay, etc. - first, ask whether the money is directly credited to the individual's Alipay account, or first to the platform's account - the latter is "two-stage settlement"); creator platforms (have official Webhooks and order APIs, monthly plans align with three tiers, the platform takes a commission).
- Most stable long-term solution: registration of an individual business, and using the official Alipay website/app payment.

### Candidate: One-person payment

Users have suggested [individual payment](https://ai6666.com/opcpay/) (allowing individuals to connect to Alipay for receiving payments), supporting options like one-time purchase, subscription packages, package deals, and point packages. The server-side can check and redeem these entitlements.
I have reviewed the publicly available two pages (homepage and connection documentation):

- Suitable places: Individuals can receive payments (no corporate entity required); the "duration package" should match the first version's "monthly purchase, manual renewal upon expiry" – a 30-day duration package provides the corresponding page credit limit.
- Things that are **not** written on the page, and you need to ask about before using: The operating entity and business license (only the ICP filing number:蜀ICP备2025127594号-4), whether it is a licensed payment institution or an agency, the merged payment institution,
which account the money goes into first, the fee rate, the settlement cycle, and the withdrawal threshold, refunds, terms of service, and privacy policy, whether there is automatic renewal (periodic deduction), and whether the payment completion can trigger a callback to our server;
The access documentation page only has a single overview sentence (and at one point, it displayed "page loading failed").
- Approach: In the transit service, the payment receiving should be implemented as a **replaceable channel**. The channel only needs to tell us "this account purchased this tier / this add-on package" (via callback or we query it),
the issuance, deduction, and refund of page credits are recorded in our own `credit_ledger`, and our records are the definitive ones. We will not treat the channel's "rights and verification" as the only source of truth. In the future, we will switch to WeChat, Alipay official channels, or other providers without affecting the core functionality.
Before using it officially, perform a test transaction with a small amount.

## Things Still to Be Determined (One at a Time)

- **Merge Regulations:** Providing large model-generated content to the public within China may require registration or filing with relevant authorities for generative AI services, and simply calling it "translation" may not be sufficient – it's essential to have someone knowledgeable confirm this.
- provider Terms: On 2026-11-27, a user believed that "using other APIs should not be a major issue." Based on this user's judgment, this point will not be listed separately.
- **Login Methods:** Email verification code / Mobile phone number / WeChat.
- **Which model for the standard tier?** Haiku 5.5, or a cheaper domestic model (deepseek-v4-flash, qwen3.8-flash)? The latter may offer higher profit margins, but the quality needs to be assessed first.
- **Where to place the relay service, and what language to use?** It is recommended to create a separate Rust service within the repository (reusing packages for error classification and usage tracking), avoiding the frozen multi-user code; deploy it on a small cloud server.
- **Additional benefits for premium tiers, package sizes, refund rules, and trial period (how many pages for new users).**
- **Target audience: domestic or international?** (This determines payment methods, merge regulations, and server location).

## Step 1: Design (User defined on 2026-11-27: First, create the minimum viable version of the relay service, and postpone the payment functionality.)

The user placed another three orders (asking about one item at a time)

- **Login:** For the internal testing phase, the **invitation code serves as the username** directly. The backend generates invitation codes and distributes them to internal testers. For the desktop version, entering the code once binds the device (the backend can revoke or change the device). When adding an email address or phone number later, the account will be transferred accordingly.
- **Models:** "We can control this from the backend." – Each tier (standard, agent) will have a dedicated connection configuration in the backend (protocol, address, model name, key used). This can be changed at any time without releasing a new version; the default is Haiku 5.5.
Users cannot select models directly in the client. The model name included in the request will be automatically converted to the corresponding model configured in the backend.
- **Servers:** **Overseas** (small cloud servers in Japan, Singapore, and the United States). Anthropic does not provide services to mainland China. If the server is located in China, Haiku cannot be accessed. Overseas servers do not require ICP filing, and domestic models and GLM-OCR can still be used.

### Where to put it, and what to use to write it

- A new, independent Rust service `backend/relay` (executable `retainpdf-relay`, using axum + a custom SQLite library) has been created in the warehouse. It does not depend on `rust_api` and does not touch the frozen multi-user code.
- Deployment: A small overseas server, with an automatic certificate signing reverse proxy (e.g., Caddy) that only allows HTTPS; the key is stored in the server's environment variables, and only the variable name is stored in the library.
- **No management webpage, no management endpoints**: Backend operations are commands on the server (`retainpdf-relay admin ...`, executed via SSH, directly modifying the SQLite library). The only external attack surfaces are the two types of endpoints listed below.
If a management webpage is needed in the future, it will be implemented and authenticated separately.

### Endpoints

Used by the client (the desktop backend calls it, with a device token `Authorization: Bearer <device token>`):

| Method | Address | What it does |
|---|---|---|
| `POST` | `/v1/devices/activate` | `{invite_code, device_name}` → `{device_token}`. One invitation code is bound to one device, and the device must be unbound from the backend first. |
| `GET` | `/v1/me` | Current tier, date of the current period, credit limit for the current period, remaining credit. |
| `POST` | `/v1/orders` | Create an order `{mode: "classic" \| "agent", pages, job_ref}` → `{order_id, order_token, credits_reserved, token_budget, expires_at, endpoints}`; returns a `402` error if the credit limit is insufficient, and the credit is not deducted. |
| `POST` | `/v1/orders/{order_id}/settle` | Settle `{translated_pages}` → `{credits_charged, credits_refunded}` |
| `POST` | `/v1/orders/{order_id}/cancel` | Cancel the entire order, and the reserved credit is refunded. |

Forwarding (with the order token `order_token`, placed in the original location for each provider: Anthropic's `x-api-key`, OpenAI and Zhipu's `Authorization: Bearer`):

| Address | Forwarded to |
|---|---|
| `POST /relay/anthropic/v1/messages` | Anthropic connection configured for this tier. |
| `POST /relay/openai/v1/chat/completions`, `/relay/openai/v1/responses` | OpenAI protocol connection (domestic models) configured for this tier. |
| `POST /relay/glm/api/paas/v4/layout_parsing` | Zhipu GLM-OCR |

For each forwarding: the order must be active and not expired; the model name is replaced with the one configured for this tier; **requests are rejected if the used tokens reach the limit** (`token_budget = number of pages × limit per page`); the usage is read from the response and recorded in `usage`; only the response itself is returned to the client, and the upstream response headers and error messages are removed (see "Key Security").
There are limits on the number of active orders per account and the number of requests per minute.

### Settlement rules

- Billing is based on `page count × 1 (for regular users) or × 3 (for agents)`, with an initial deduction. Settlement is based on `min(initial deduction, translated pages × multiplier)`, with the remaining amount refunded.
- OCR processing also goes through a relay server, which tracks the number of pages processed. If the client reports a higher number of translated pages than the OCR server detects, the OCR count is used, and an anomaly is recorded.
- If a task remains unsettled for more than 24 hours: the amount used based on the token consumption per page (divided by the average token usage per page, not exceeding the initial deduction) is deducted, the remainder is refunded, and the task is cancelled.

### Backend Commands (Version 1)

- `admin invite create --plan basic|standard|pro --months 1` / `admin invite revoke` / `admin device unbind`
- `admin credits grant --account … --pages …` (for compensation or internal testing credit allocation)
- `admin tier set --tier classic|agent --protocol anthropic|openai --base-url … --model … --key-env …`, `admin tier show`
- `admin usage report --since …`: page count, tokens, cost, and profit margin per account and per day.

### Client (Step 2) Changes Required

- Add a provider "RetainPDF subscription" option in the settings: enter the invitation code for activation, and display the tier and remaining page quota.
- When the user selects this option and submits for translation, the backend for the desktop version first creates an order, using the `order_token` and the relay server address as credentials for this job for translation and OCR (the `base_url` for translation and the GLM-OCR address can be modified).
- The job is settled based on the number of translated pages. If it fails, it is cancelled. The process for users who provide their own API keys remains unchanged.

## Implementation Steps (Each step can be stopped independently)

0. **Define the requirements:** Clearly understand all the items listed above; clarify the merge process. This step does not involve writing any code.
1. **Minimal relay service:** Account management (using invitation code + manual administrator credit allocation), order creation, initial deduction, forwarding, per-page billing, and usage tracking. Payment integration is not included in this version. Conduct internal testing with a few users, using real data to verify profit margins.
2. **Client integration:** Add the "RetainPDF subscription" option in the settings, implement login, display the remaining page quota (how many pages are left, and how many pages this book will require), create an order before submission, and display a prompt if the task fails and the credit is refunded.
3. **Payment:** Purchase packages, add-ons; expiration reminders.
4. **Automatic renewal, invoice, and reconciliation backend.**
