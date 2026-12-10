> English translation of [docs/ops/planning/translation-subscription/20261127-按页卖翻译的订阅.md](../../../../../../docs/ops/planning/translation-subscription/20261127-按页卖翻译的订阅.md). The Chinese original is authoritative.

# Subscription for Translations Sold by Page

2026-11-27, Proposal, **Not yet started**. The user wants to sell translation subscriptions using their own GLM-OCR key and large language model key. This is different from the commercial website version that was discontinued on 10-16:
We will not be reopening the website or enabling the frozen multi-user code. The translation will still run on the user's local desktop application, but the OCR and model requests will be routed through our relay service, using our keys.

## User Requirements (2026-11-27, one question at a time)

1. **Selling Translations, Not AI:** "I'm selling translations, not AI. Is that okay?" The user is purchasing translations by the page, and will not have access to the models or the API.
2. **Monthly Subscription:** (Asked "Should we use a prepaid balance deducted per page, or a monthly subscription with a set number of pages? Or both?" The user responded "A subscription is better, it's more profitable.")
3. **Unified "Page Limit":** Normal translation: 1 page consumes 1 unit. Agent translation: 1 page consumes 3 units (price: ¥0.025 / ¥0.075, exactly three times). Unused units are reset to zero at the end of the month; additional units can be purchased at the same price.
4. **Three Tiers, Unified Price:** The backend initially proposed three tiers with volume discounts, but the user suggested "I recommend a unified price, not a discount based on the number of pages." We then agreed on the following prices:

| Tier | Price | Page Limit | Price per Page |
|---|---|---|---|
| Basic | ¥9.9 / month | 400 | ¥0.0248 |
| Standard | ¥29.9 / month | 1200 | ¥0.0249 |
| Professional | ¥59.9 / month | 2400 | ¥0.0250 |

Additional units: ¥0.025 / page (the exact package size will be determined later, e.g., ¥5 = 200 page units).

## Costs (Calculated from actual usage data of local jobs)

`data/jobs/*/artifacts/token-usage.v1.jsonl`, 80+ successful jobs, average page output:

| | Input per Page | Output per Page | Cache Hit Rate |
|---|---|---|---|
| Normal Translation (Haiku 5.5, a few books with hundreds of pages) | ~7000-10000 | ~900-1500 | ~3000 |
| Agent Translation (Haiku 5.5, translated by chapter) | ~11000-18000 | ~2000-4500 | ~4000 |

Haiku 5.5: Input $0.10 / Output $0.50 per million tokens (requests do not exceed 100,000 tokens). GLM-OCR user tests show that 100,000 pages cost less than ¥80 (less than ¥0.001 per page, negligible).
Assuming 1 USD = 7.2 CNY:

| | Cost per Page | Revenue | Gross Profit |
|---|---|---|---|
| Normal | ~¥0.012 | ¥0.025 | ~52% |
| Agent (Regular Book) | ~¥0.024 | ¥0.075 | ~68% |
| Agent (Heavy Book, Worst Case) | ~¥0.04 | ¥0.075 | ~47% |

Therefore, even using the most expensive agent tier, the gross profit margin is over 40% (Basic tier: worst-case cost of ¥5.3, Standard: ¥16, Professional: ¥32). Not included: payment processing fees (approximately 0.6%), retries for failed jobs (request caching can save a lot), server costs, refunds. The true profit from subscriptions comes from the **unused units** (reset to zero each month).
The appeal of the higher tiers will not come from price reductions, but from valuable benefits that cost almost nothing (priority queuing, carrying over unused units for one month, etc. - to be determined).

## Implementation: Desktop Application + Relay Service

Desktop version ── (token received upon login + proof of this transaction) ──> Relay service ── (our GLM-OCR / large model key) ──> Zhipu / Model provider.
│
└ Account, subscription, page quota, order creation, metering, rate limiting, settlement.

- **Keys are only used in the relay service**; none are included in the desktop application (including them in the installation package would be equivalent to making them public). Users can still use their own keys (BYOK), and the subscription option simply adds a provider option in the settings.
- **The relay service is kept lightweight:** It verifies the token, checks the quota, substitutes our key and forwards the request, and records usage based on actual consumption. The external interface is the same as what the current client recognizes (Anthropic Messages, OpenAI Chat Completions, GLM-OCR), and the client already supports custom `base_url` (available for translation and GLM-OCR, in `retainpdf-config/src/providers.rs`). Changes are concentrated in the login, order creation, and quota display sections.
- **It cannot be a general-purpose large model endpoint** (we are selling translation services, not an API). For each translation, an **order** must be created first, and subsequent requests must include the proof of that order. Quota and tokens are calculated per order:

1. Order creation: The client reports the number of pages and the tier (normal / agent). The relay service **reserves** a page quota based on `number of pages × 1 or 3`, and returns a proof and token limit for that order. (The page limit is typically 3 times the normal usage: approximately 40,000 tokens for normal users and 80,000 tokens per page for agent users, as determined by the internal accounting system).
2. Forwarding: Only the proof from that order is recognized. The model is selected by the relay service (the client cannot choose more expensive models); requests exceeding the token limit for that order are rejected. Each account and device has limits on concurrency and rate.
3. Settlement: After the translation is complete, the quota is debited based on the **actual number of translated pages**. Unused quota is refunded. If the entire order fails, the entire amount is refunded. The number of pages is determined by the relay service (OCR processing also goes through it, so it knows how many pages there are). The number of pages reported by the client is only used for reconciliation.
4. Orders that are not settled within a certain time (e.g., 24 hours) are automatically closed and the used tokens are calculated and deducted, preventing reserved quota from being held indefinitely.

- The following features can be implemented based on this: "Automatic retries for unclear request results" (without double-charging), "If the translation fails, resume the translation and do not re-charge OCR," and per-page quota for the multi-user version (database v23 `page_quota`, use the idea but do not enable multi-user code).

## Key Security (User reminder on 2026-11-27: "Remember to avoid key leaks.")

Our GLM-OCR and large model keys, if leaked, would allow others to use our resources to run models, so we operate under the assumption that "they will be targeted."

- **The key is only stored on the server of the relay service:** It is not included in the desktop installation package, the frontend code, the repository, or the CI logs. It should be stored in server environment variables or a key management system (the repository should only contain variable names). Files like `.env` should be added to `.gitignore`. Different keys should be used for development, internal testing, and production environments.
- **The client cannot access the key; it only receives short-term credentials with limited permissions:**
- Login tokens: These can be revoked, and the system only stores the hash of the token, not the original token.
- Credentials for each request: These are only valid for that specific request, have a token limit, and expire after a single settlement or timeout. If these credentials are compromised, the maximum damage is limited to the quota for that specific request, not our main key.
- **The key is not included in forwarded requests:** Before forwarding errors from the upstream server to the client, the request headers and body are removed, leaving only the status code and the error code from the service provider. The relay service's logs and usage statistics (`usage`) do not store the key or complete request headers. Sensitive information (`sk-…`, `Bearer …`, `x-api-key`) is masked before being logged.
- **Only HTTPS is used:** The relay service does not provide any endpoints for "reading configuration" or "viewing environment variables". The management backend has its own authentication mechanism and is only accessible on the internal network or via a whitelist.
- **The service provider console sets limits:** Each key can be assigned daily/monthly spending limits and alerts (available for services like Zhipu and Anthropic). The relay service also aggregates costs on a daily basis. If usage exceeds expectations (e.g., an account uses ten times its usual amount in a single day), the account is automatically suspended and an alert is triggered.
- **What to do if a key is compromised:** The key can be changed at any time (changing the key only requires updating the server configuration, without requiring a new client version). Login tokens and credentials for individual requests can be revoked in batches. This process should be documented in the operations manual, and a trial run should be performed before deployment.
- **The repository continues to follow the rules in CLAUDE.md:** Do not commit or print keys or tokens. User-provided keys should not be written to files; users should be reminded to invalidate and reissue them.

## Data for the Relay Service (Draft)

| Table | What is stored |
|---|---|
| `accounts` | Account information (login method to be determined), status |
| `devices` | Devices used for login, tokens (revocable), last usage time |
| `subscriptions` | Tier, billing period start and end dates, quota for the period, renewal method, status |
| `credit_ledger` | Page quota transactions: additions (subscription, top-up, compensation), deductions, settlements, refunds, zeroing; the balance is calculated from the transactions |
| `orders` | One request: tier (regular/agent), number of pages, pre-deducted quota, token limit, tokens used, status (open/settled/refunded/expired) |
| `usage` | For each forwarded request: request, model, input/output/cache tokens, cost, results; used for reconciliation and analyzing utilization |

## Payments (**Postponed**): User requested to "Can we delay the payment feature? We need to focus on other things first.")

We will initially focus on the parts that do not require payments (Step 1: Invitation code + administrator manually assigns quota for internal testing). The following is what was found before the postponement, and we will revisit it later:

- Personal Alipay QR codes cannot be used for website automatic payments: The central bank prohibits the use of personal static QR codes for remote and commercial payments, and there are no callback notifications, so automatic activation is not possible.
- Options for personal accounts: Alipay "In-Person Payment" does not require submitting a business license (has personal limits, originally intended for in-person scanning, and some users have been banned, so automatic renewal is not possible). Third-party payment processors (e.g., Yirenfu, ZPAY, XorPay) – First, we need to determine if "the money is directly settled into your Alipay account or first into the platform's account" – the latter is "two-clearing"). Creator platforms (e.g., those with official Webhooks and order APIs) – These may have monthly plans that align with the three tiers, and the platform takes a commission.
- The most stable long-term solution: Registering as an individual business and using the official Alipay website/app payment feature.

### Candidate: Yirenfu

The user raised a question [Pay individually](https://ai6666.com/opcpay/)("Individuals can now receive payments through Alipay," offering options like one-time purchases, subscription packages (based on duration or number of uses), and point packages. The server-side system can verify entitlements and process redemption.)
I have reviewed the publicly available two-page document (the cover page and the onboarding documentation)

- Suitable locations: Individuals can receive payments (without requiring a corporate entity); "Subscription packages" should align with the first version's "monthly purchase with manual renewal" – a 30-day subscription package provides the corresponding page credit limit.
- Things not explicitly stated on the page that you should clarify before using: The operating entity and business license (only the ICP registration number:蜀ICP备2025127594号-4), whether it's a licensed payment institution or a payment collection service, the merged payment institution,
where the money goes first, the fee rate, the settlement cycle, the withdrawal threshold, refunds, terms of service, and privacy policy, whether there is automatic renewal (periodic deduction), and whether the payment completion status can be returned to our server;
The documentation page only has a brief overview (and previously displayed "page loading failed").
- Approach: In the transit service, the payment receiving method should be a **replaceable channel**. The channel only needs to inform us that "a certain account purchased a certain package" (through a callback or by us checking),
The allocation, deduction, and refund of page credits are recorded in our own `credit_ledger`, and our records are the definitive ones. We should not consider the channel's "benefits and verification" as the sole record. When switching to WeChat, Alipay's official channels, or other providers, the core functionality should remain unchanged.
Before using it formally, perform a test transaction with a small amount.

## Things to Decide (One at a Time)

- **Compliance:** Providing large language model-generated content to the public within China may require registration or filing with relevant authorities for generative AI services. Simply calling it "translation" may not be sufficient – it's important to have someone knowledgeable confirm this.
- **Service Provider** Terms: On 2026-11-27, a user judged that "using other people's API keys should be fine." Based on this assessment, it will no longer be listed separately.
- **Login Methods:** Email verification code / mobile phone number / WeChat.
- **Models for the Standard Tier:** Haiku 5.5, or a cheaper domestic model (deepseek-v4-flash, qwen3.8-flash). The latter may offer higher profit margins, but the quality must be comparable.
- **Location and Implementation of the Relay Service:** It is recommended to create a separate Rust service within the repository (reusing existing packages for error classification and usage tracking) and avoid using the frozen, multi-user code. Deploy it on a small cloud server.
- **Additional Benefits for Premium Tier**, package sizes, refund policies, and trial periods (number of pages offered to new users).
- **Target Market (Domestic or International):** This decision will affect payment methods, compliance requirements, and server location.

## Step 1: Design (User input on 2026-11-27: Focus on the minimum viable product for the transit service, and postpone the payment functionality for now.)

The user placed another three orders (one question at a time)

- **Login:** For the internal testing phase, the **invitation code serves as the username**. The backend system generates invitation codes and distributes them to internal testers. For the desktop version, users enter the code once to bind it to the device (the backend can revoke or change the device binding). Later, when adding an email address or phone number, the account can be transferred.
- **Models:** "We can control these from the backend." Each tier (standard, agent) is configured with a connection in the backend (protocol, address, model name, key). These settings can be changed at any time without releasing a new version. The default model is Haiku 5.5.
Users cannot select models directly in the client. The model name included in the request is automatically changed to the one configured for the selected tier by the intermediary service.
- **Servers:** **Located overseas** (small cloud servers in Japan, Singapore, and the United States). Anthropic does not provide services to mainland China; if the servers were located in China, Haiku would not function. Overseas servers do not require ICP filing, and both domestic models and GLM-OCR can still be used.

### Where to put it, and what to write with

- A new, independent Rust service `backend/relay` has been created in the warehouse (executable file `retainpdf-relay`, using axum and a custom SQLite library), which does not depend on `rust_api` and does not interact with the frozen, multi-user code.
- Deployment: A small overseas server, with a reverse proxy (e.g., Caddy) that automatically signs certificates and only allows HTTPS; the key is stored in the server's environment variables, and the library only records the variable name.
- **No management web interface, no management endpoints**: Backend operations are commands executed on the server (`retainpdf-relay admin ...`, run via SSH, directly modifying the SQLite library). The only external attack surfaces are the following two types of endpoints.
If a management web interface is needed in the future, it should be developed and authenticated separately.

### Endpoints

Used by the client (the desktop backend calls it, including a device token `Authorization: Bearer <device token>`):

| Method | Address | Function |
|---|---|---|
| `POST` | `/v1/devices/activate` | `{invite_code, device_name}` → `{device_token}`. One invitation code is linked to one device, which must be unbound by the backend first. |
| `GET` | `/v1/me` | Tier, current date, current period quota, remaining amount. |
| `POST` | `/v1/orders` | Create an order `{mode: "classic" | "agent", pages, job_ref}` → `{order_id, order_token, credits_reserved, token_budget, expires_at, endpoints}`; returns a `402` error if the quota is insufficient, and no credit is deducted. |
| `POST` | `/v1/orders/{order_id}/settle` | Settle `{translated_pages}` → `{credits_charged, credits_refunded}` |
| `POST` | `/v1/orders/{order_id}/cancel` | If the entire order is not completed, the reserved amount is fully refunded. |

Forwarding (includes the order token `order_token`, placed in the original location where each company stores its key: Anthropic's `x-api-key`, OpenAI and ZhiPu's `Authorization: Bearer`):

| Address | Forward to |
|---|---|
| `POST /relay/anthropic/v1/messages` | Anthropic connection configured for this tier |
| `POST /relay/openai/v1/chat/completions`, `/relay/openai/v1/responses` | OpenAI protocol connection (domestic models) configured for this tier |
| `POST /relay/glm/api/paas/v4/layout_parsing` | ZhiPu GLM-OCR |

For each forwarding: The order must be active and not expired; the model name is changed to the one configured for this tier; **requests are rejected if the used tokens reach the limit** (`token_budget = number of pages × per-page limit`). The per-page limit can be adjusted by the backend. Initially, the default is set at approximately 40,000 tokens for standard users and 80,000 tokens for agents. The usage is read from the response and recorded in `usage`. Only the response itself is returned to the client; the upstream response headers and error messages are removed (see "Key Security").
There are limits on the number of requests per minute for each active order per account.

### Settlement rules

- Billing is based on `page count × 1 (standard) or × 3 (agent)`, with an initial deduction. Settlement is calculated as `min(initial deduction, translated pages × multiplier)`, with any remaining amount refunded.
- OCR processing also goes through a relay server, which tracks the number of pages processed. If the client reports a higher number of translated pages than the OCR system detects, the OCR count is used, and a discrepancy is recorded.
- If a request remains unsettled for over 24 hours, the tokens used are converted to pages (divided by the average page usage, not exceeding the initial deduction), the remaining amount is refunded, and the request is canceled.

### Backend Commands (Version 1)

- `admin invite create --plan basic|standard|pro --months 1` / `admin invite revoke` / `admin device unbind`
- `admin credits grant --account … --pages …` (for compensation or internal testing credit allocation)
- `admin tier set --tier classic|agent --protocol anthropic|openai --base-url … --model … --key-env …`, `admin tier show`
- `admin usage report --since …`: Reports page usage, tokens, costs, and profit margins by account and day.

### Client (Step 2) Modifications

- Add a provider option ("RetainPDF subscription") in the settings: This allows users to enter an invitation code for activation, and displays the tier and remaining page allowance.
- When a user selects this option and submits a translation, the backend initiates a billing process for the desktop version. The `order_token` and relay server address are used as translation credentials and OCR credentials for this job (the `base_url` for translation and the address for GLM-OCR can be modified).
- The job is settled based on the number of translated pages. If the job fails, it is canceled. The process for users providing their own API keys remains unchanged.

## Implementation Steps (Each step can be stopped independently)

0. **Clarify Requirements:** Thoroughly understand the items listed above, and clarify the merge process. No code is written in this step.
1. **Minimum Viable Relay Service:** Account management (using invitation codes and manual administrator credit allocation), order creation, initial deduction, forwarding, per-page settlement, and usage tracking. Payment integration is not included. Conduct internal testing with a small group, and verify profit margins against actual accounting records.
2. **Client Integration:** Add the "RetainPDF subscription" option to the settings, implement login functionality, display remaining page allowance, and initiate order creation before submission. Provide a notification if the submission fails and credit is refunded.
3. **Payment:** Implement subscription purchases and add-ons. Provide expiration reminders.
4. **Automatic Renewal, Invoicing, and Reconciliation Backend.**
