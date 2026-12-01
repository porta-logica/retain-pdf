> English translation of [ops/deployment/docker/delivery/README.md](../../../../../../ops/deployment/docker/delivery/README.md). The Chinese original is authoritative.

**Pain Points**

Foreign language papers, textbooks, and technical documents have a high information density, but they are difficult to read:

- High barrier to entry for reading original texts, resulting in low efficiency.
- Ordinary translation tools only produce plain text, and basic formatting, formulas, and images are often lost.
- Translated results are difficult to organize, share, and archive.

**What RetainPDF Does**

Upload a PDF and get a Chinese translation with the original formatting preserved with a single click.

- Outputs translated PDFs, Markdown, and ZIP packages, allowing users to choose the format they need.
- Can be used directly on a web page, and also supports command-line and API access.
- Can process image-based PDFs (scans, screenshots) and is not limited to editable PDFs.

**Translation Effect Examples**

Translation effect for a typical SCI paper:

![Translation effect for a typical SCI paper](../../../../../../ops/deployment/docker/delivery/g-1.png)

Comparison of translation effects for image-based PDFs:

![Comparison of translation effects for image-based PDFs](../../../../../../ops/deployment/docker/delivery/g-2.png)

**Advantages Compared to Similar Solutions**

- Compared to [PDFMathTranslate](https://github.com/PDFMathTranslate/PDFMathTranslate): It addresses the shortcomings of handling image-based PDFs, with more natural integration of inline formulas with the main text, and a lower probability of formatting errors.
- Compared to closed-source solutions like Doc2X: It allows for self-deployment, giving users full control over the interface and result files; real-world tests show that it also provides better overall results.
- Tested to produce results that are close to directly usable, requiring minimal manual reformatting.

# For New Users

If you just want to get the service up and running, follow these steps.

## 1. Check Your Environment

Recommended environment:

- Operating System: `Linux` is preferred, with `Ubuntu 22.04 / 24.04` recommended.
- CPU Architecture: The workflow provides `linux/amd64` and `linux/arm64` images.
- CPU: At least `4 cores`.
- Memory: At least `8GB`, with `16GB` or more recommended.
- Disk: At least `10GB` of available space.
- Network: Must be able to access Docker Hub, MinerU, and your model API.

Note:

- This project primarily requires CPU, memory, and network resources; it does not rely on a dedicated graphics card.
- `Mac M` devices, Raspberry Pi, and ARM servers should use the `linux/arm64` variant of the image.
- For personal use, `4 cores + 8GB` is sufficient to run the service.
- For multiple users, it is recommended to start with `8 cores + 16GB`.

## 2. Install Docker

First, ensure that `docker` and `docker compose` are installed on your system:

```bash
docker --version
docker compose version
```

If not installed, follow the instructions for your operating system.

## 3. Clone the GitHub Repository

```bash
git clone https://github.com/wxyhgk/retain-pdf.git
cd retain-pdf/ops/deployment/docker/delivery
```

## 4. Start the Service

```bash
docker compose up -d
```

After starting, the default access address is:

```text
http://127.0.0.1:40001
```

# For Advanced Users

## File Descriptions

- `docker-compose.yml`:
  Docker orchestration entry point. It pulls the Docker Hub image and starts the `app` and `web` containers by default.
- `docker/app.env`:
  Backend runtime parameters. Controls the path, font, port, concurrency, and upload limits within the container.
- `docker/web.env`:
  Runtime parameters for the Docker public web container. Controls NGINX backend key injection, frontend provider, and default model values.
- `docker/auth.local.json`:
  Rust API authentication whitelist. The frontend and CLI require the backend key configured here to access the API.
  The repository includes a public placeholder key (`replace-with-your-backend-key`) that can be used without modification; the first time the `app` container starts, it will generate a random key to replace it (see "Backend Key" below).

## Common Modifications

### Backend Key

- **Without Modification:** If the `auth.local.json` and `web.env` files still use the placeholder key, a random key will be generated during the first startup of the `app` container. This key will be stored in the `api_key` volume ( `/run/retainpdf-key/backend-api-key` inside the container), and the backend will use it. The `web` container reads the key from the same volume, and NGINX injects it into browser requests. Each time the container starts, the same key is used. Running `docker compose down -v` will delete the volume and generate a new key. The placeholder key will no longer be usable. To obtain the key for direct API access (CLI, direct connection to `41000`):

  ```bash
  docker compose exec app cat /run/retainpdf-key/backend-api-key
  ```

- **Manually Set:** Replace the placeholder keys in `auth.local.json` (in the `api_keys` field) and `web.env` (in the `RETAINPDF_PROXY_API_KEY` field) with the same random string (e.g., generated using `openssl rand -hex 32`). This will prevent the generation of a new key. You can also set the `RUST_API_KEYS` variable in the `app.env` file, which will override the file setting.
- **For Older Compose Files (without the `api_key` volume):** When pulling a new image with an older compose file, a warning will be displayed in the startup log.
- **Backend Listening on `0.0.0.0`:** The backend listens on `0.0.0.0`, so the key must be at least 16 characters long. The development default key `dev-local-key` cannot be used, as the backend will refuse to start.

### `docker/auth.local.json`

- `api_keys`:
  A list of allowed backend keys for the Rust API. The `X-API-Key` header in frontend requests must match one of the values in this list.
- `max_running_jobs`:
  The maximum number of concurrent jobs allowed by the backend.
- `simple_port`:
  The second port that only provides `/health` and `/ready`. It is the port listened to inside the container and defaults to `42000`. It is usually not exposed externally.

### `docker/web.env`

- `FRONT_API_BASE`:
  The API base URL used internally by the frontend. Usually left blank to allow the frontend to use cross-origin proxying.
- `RETAINPDF_PROXY_API_KEY`:
  The backend key that the NGINX container injects into requests that are missing the `X-API-Key` header in the `/api/` path. It must match one of the values in `docker/auth.local.json`; if both sides use the placeholder key, a new key will be generated.
- `FRONT_X_API_KEY`:
  A compatibility field reserved for older non-cross-origin clients. The standard Docker/NGINX deployment should leave this blank to prevent the backend key from appearing in the browser-readable `runtime-config.js` file.
- `FRONT_OCR_PROVIDER`:
  The default OCR provider for the frontend. Currently, `paddle` is recommended, but it can also be switched to `mineru`.
- `FRONT_PADDLE_TOKEN`:
  The default Paddle token provided to the frontend. If left blank, the end-user will be prompted to enter it in a pop-up window.
- `FRONT_MINERU_TOKEN`:
  The default MinerU token provided to the frontend. If left blank, the end-user will be prompted to enter it in a pop-up window.
- `FRONT_MODEL_API_KEY`:
  The default model API key provided to the frontend. If left blank, the end-user will enter it manually.
- `FRONT_MODEL`:
  The default model name, such as `deepseek-flash`.
- `FRONT_BASE_URL`:
  The default model service URL, such as `https://api.deepseek.com/v1`.

### `docker/app.env`

- `PROJECT_ROOT`:
  The root directory of the project inside the container.
- `RUST_API_ROOT`:
  The directory containing the Rust API code.
- `RUST_API_DATA_ROOT`:
  The root directory for runtime data for the Rust API, including uploaded files, task directories, download caches, and the database. `RUST_API_DATA_DIR` is an alias for compatibility.
- `OUTPUT_ROOT`:
  The directory for task output.
- `PYTHON_BIN`:
  The Python interpreter used by the backend to execute Python scripts.
- `TYPST_BIN`:
  The path to the Typst executable.
- `RETAIN_PDF_FONT_PATH`:
  The path to the default Chinese font file.
- `RETAIN_PDF_TYPST_FONT_FAMILY`:
  The default font family name for Typst.
- `RUST_API_PORT`:
  The port that the full API listens on inside the container, defaulting to `41000`.
- `RUST_API_SIMPLE_PORT`:
  The second port that only provides `/health` and `/ready`. It is the port listened to inside the container and defaults to `42000`.
- `RUST_API_MAX_RUNNING_JOBS`:
  The maximum number of concurrent tasks that can run.
- `RUST_API_UPLOAD_MAX_BYTES`:
  The maximum upload size allowed by the backend for regular uploads. `0` means no limit; the current delivery package recommends `209715200`.
- `RUST_API_UPLOAD_MAX_PAGES`:
  The maximum number of pages allowed for regular uploads. `0` means no limit; the current delivery package recommends `300`.
- `RUST_API_MIN_FREE_DISK_MB` (default: `1024`, if not specified, it is this value):
  If the remaining space on the disk where the data volume is located falls below this value, new uploads and new tasks will be rejected with an error message indicating insufficient disk space (running tasks are not affected). Setting it to `0` disables the check. If the disk is full, SQLite will fail to write, causing a batch of task failures, so it's better to reject uploads proactively. To free up space, delete unnecessary tasks in the UI.
- `RUST_API_DERIVED_CACHE_RETENTION_DAYS` (default: `14`; before November 2, 2026, the default is `0`):
  The number of days that derived caches (Word documents, comparison PDFs, linearized PDFs, page previews, rendered preparation caches, and preheating) for completed tasks and books will be retained before being deleted. It is checked once every 6 hours. Deleting these caches will require re-generating them when downloading or re-rendering the entire book (Word documents take several minutes), but the translated PDF, original text, and translation results will not be deleted. If disk space is tight, you can set this to `30`. Otherwise, do not set this value. In addition, you do not need to set this for the OCR original compressed packages, unpacked copies, the previous translation, and the old zip package that are repeatedly stored in successful tasks, which are deleted in each round.
- `RUST_API_ALLOWED_ORIGINS` (default: not specified):
  Additional allowed origins for cross-origin requests. Separate multiple origins with commas, such as `https://pdf.example.com`. In a standard deployment, the frontend uses cross-origin proxying, so you do not need to configure this if accessing the page using a domain name. This is only required if the page is hosted on a different host and you need to make cross-origin requests to the backend.
- `RETAINPDF_ALLOWED_HOSTS` (default: not specified; required after upgrade for domains):
  The hostnames (domain names or machine names) that are allowed to access the page. Separate multiple hostnames with commas, such as `pdf.example.com,nas.local`. The NGINX container only injects the backend key for requests from `localhost`, IP addresses, and the hostnames listed here. If you access the page using a hostname that is not listed, you will receive a `403 Forbidden` error. Requests with the `X-API-Key` header will be forwarded as usual. If you only access the page using `127.0.0.1:40001` or `localhost:40001`, you do not need to configure this. **If you are using a domain name to access the page and upgrade, you must configure this.**
- `RUST_API_ALLOWED_HOSTS` (default: not specified):
  A list of allowed hostnames. If not specified, the backend will not validate the `Host` header. If specified, the backend will only accept requests from these hostnames, `localhost`, and IP addresses (to prevent DNS rebinding). See the "1.1 Single-Machine Mode: Sources and Hosts" section of `docs/core/api/index.md` for more details.

## Explanations

- The current default compose configuration exposes:
  - `127.0.0.1:40001`: Frontend page and cross-origin API proxy.
  - `127.0.0.1:41000`: Full Rust API, for local debugging only.
  - `127.0.0.1:42000`: Second port, providing only `/health` and `/ready` (the old one-step submission API `POST /api/v1/translate/bundle` has been removed as of October 19, 2026).
- `HOST_BIND_ADDRESS` defaults to `127.0.0.1`. Only if you have a reliable network boundary security setup should you explicitly change this to `0.0.0.0`. **Anyone who can access port `40001` has full access to the entire service:** The NGINX will inject the backend key into requests that do not have the `X-API-Key` header, so even requests with the backend key can access all data. If you want to allow access from other machines, add a reverse proxy with a login mechanism in front of it (e.g., the Nginx example in `nginx/retainpdf.example.conf`) instead of directly changing it to `0.0.0.0`. The backend key only protects direct connections to `41000`.
- The frontend accesses the backend through cross-origin proxying; regular users usually do not need to understand the `API Base`.
- The `RETAINPDF_PROXY_API_KEY` is injected by the NGINX container and will not be output to the browser's `runtime-config.js` file. It must match one of the keys in `docker/auth.local.json`.
- The frontend currently uses the `paddle` OCR provider by default.
- The size/page limits displayed in the page are based on the current backend runtime configuration and should not be understood in terms of the old MinerU upstream limits.

# Using a Domain Name and Nginx Reverse Proxy

Only proxy to `127.0.0.1:40001` with the host Nginx; do not directly point the domain name to `41000` or `42000`. The example passes the domain name as the `Host` to the web container, so you must replace `pdf.example.com` with your actual domain name in the configuration.

For example, on Ubuntu:

```bash
sudo apt-get update
sudo apt-get install -y nginx apache2-utils certbot

# RetainPDF is a single-workspace service, so at least add independent access control.
sudo htpasswd -c /etc/nginx/retainpdf.htpasswd retainpdf

# Obtain the certificate after ensuring that port 80 is accessible from the public network.
sudo systemctl stop nginx
sudo certbot certonly --standalone -d pdf.example.com
sudo systemctl start nginx

sudo cp ops/deployment/nginx/retainpdf.example.conf /etc/nginx/sites-available/retainpdf.conf
# Replace pdf.example.com in the configuration with your actual domain name.
sudo ln -sfn /etc/nginx/sites-available/retainpdf.conf /etc/nginx/sites-enabled/retainpdf.conf
sudo nginx -t
sudo systemctl reload nginx
```

The host proxy must also include:

- `client_max_body_size 256m`;
- The SSE (Server-Sent Events) should not buffer for `/api/v1/jobs/:job_id/progress/stream` (the Rust API also includes `X-Accel-Buffering: no`, so it will not be buffered if not configured by the proxy);
- Long request timeouts;
- `Host` / `X-Forwarded-*` headers;
- One of Basic Auth, OAuth2 Proxy, or Cloudflare Access.

If you do not need the host to directly debug the Rust API, you can remove the `ports` for `41000` and `42000` in the `app` container in the compose file; the web container accesses the `app` network on `app:41000` without relying on these host mappings.

## Optional Default Values

If you want the frontend to use the downstream configuration by default, you can continue to configure:

- `FRONT_OCR_PROVIDER`
- `FRONT_PADDLE_TOKEN`
- `FRONT_MINERU_TOKEN`
- `FRONT_MODEL_API_KEY`
- `FRONT_MODEL`
- `FRONT_BASE_URL`

If left blank, the end-user will need to enter these values in the "API Configuration" pop-up window in the upper right corner of the page.

## If You Want to Use Your Own Image Version

You can start the service like this:

```bash
APP_IMAGE=wxyhgk/retainpdf-app:<version> \
WEB_IMAGE=wxyhgk/retainpdf-web:<version> \
docker compose up -d
```

# Multi-User Mode (Commercial Edition)

The default Docker deployment is a **single workspace**: everyone shares the same data, and only external access is restricted by the Basic Auth in front of the NGINX.

In multi-user mode, each user logs in with their own account, and the data is isolated for each account, while the platform uses a unified model and OCR (paid by the platform) for translation, and the usage is charged per page.

| | Single Machine / Single Workspace (Default) | Multi-User |
|---|---|---|
| Access Method | Direct access to the page, with NGINX injecting the backend key for the browser | Username + password login (session cookie) |
| Data | Shared by everyone | Only visible to the user's own account |
| Model and OCR | Each user enters their own key on the page | Unified platform configuration, managed by the administrator in the "Platform Settings" page |
| Usage | Unlimited | Charged per page, issued by the administrator; the administrator does not limit the quota |
| Account | None | Created by the administrator, or users register with an invitation code |

## Deployment Steps

Operate in the `ops/deployment/docker/delivery` directory.

1. **Change the backend key (for use only by internal services).** Replace the placeholder key in `docker/auth.local.json` with a random string (e.g., the output of `openssl rand -hex 32`). In multi-user mode, the browser will no longer use this key; the task service and other internal components still need to use it. **Obtaining this key gives you complete access to all data, so do not leak it.**

2. **Configure multi-user settings** in `docker/multi-user.env` (the details of each item are described in the file):
   - `RETAIN_BOOTSTRAP_ADMIN_PASSWORD`: The password for the first administrator, at least 8 characters.
   - `RETAIN_ALLOWED_ORIGINS`: The addresses that users access from the browser, such as `https://pdf.example.com`.
   - Keep the other settings at their defaults.

3. **Start the service with the overlay configuration:**

   ```bash
   docker compose -f docker-compose.yml -f docker-compose.multi-user.yml up -d
   ```

   For subsequent `pull`, `up -d`, and `down` commands, include both `-f` flags.

   The `docker-compose.multi-user.yml` file will **force the `RETAINPDF_PROXY_API_KEY` in the `web` container to be blank** - you should not change this value yourself. In a single-machine deployment, NGINX injects the backend key for the browser; in multi-user mode, if you still inject the key, the backend will treat each request as coming from an "internal service", allowing access to all user data without login, and logged-in users will bypass data isolation.

4. **Configure HTTPS and a domain name**, following the steps in the "Using a Domain Name and Nginx Reverse Proxy" section above. The only difference is that multi-user mode has built-in login, so the Basic Auth on the host Nginx can be removed (although it can still be kept). The login cookie defaults to only working over HTTPS (`RETAIN_SESSION_COOKIE_SECURE=1`), **so you must configure HTTPS to log in**.

5. **Check before going live** (replace the domain name with your actual domain):

   ```bash
   # Must be 401: Accessing an interface without logging in should be rejected.

- **Billing Rules:** Charges are deducted based on the actual number of selected pages submitted. Refunds are issued in full for failed, canceled, or deleted tasks. OCR and translation are each counted as a single operation. Re-pagination is not charged. Submissions will be rejected if the balance is insufficient, and the remaining number of pages will be displayed.
- **Upload Limits:** These are governed by `RUST_API_UPLOAD_MAX_BYTES` (default: 200 MB) and `RUST_API_UPLOAD_MAX_PAGES` (default: 300 pages) in the `docker/app.env` file, and apply to all accounts.
- **Concurrency:** The number of concurrent tasks running across the entire platform is controlled by `RUST_API_MAX_RUNNING_JOBS` in the `docker/app.env` file (which overrides `max_running_jobs` in `docker/auth.local.json`). The maximum concurrency for translation of a single task is configured in the "Platform Settings" to prevent rate limiting issues with the platform's API key.
- **Data and Backups:** Account information, account balances, and tasks are stored in the database within the `app_data` volume. The platform's API key is located in the `secrets/credentials.json` file within the same volume. Backups must include the entire volume.
- **Ports:** The app is mapped to ports `41000` and `42000` on the host machine for local debugging only and provides access to the internal services.  If not needed, you can remove the `ports` section for the app in the `docker-compose.yml` file. The web container uses the Docker internal network and is not affected.
- **Features Not Available for Website Accounts:** Attachments (AI Q&A from 2026-11-03 has been removed).

## Migrating from a Standalone Deployment

You can directly switch to the multi-user version. Existing data will not be lost, but the "original books and tasks" will be associated with the "local user" account, and website accounts (including the administrator account) will not be able to see them. If you need to preserve the original usage, it is recommended to deploy the multi-user version using a separate data volume.

## Common Issues

- **The app fails to start, and the logs show "RETAIN_BOOTSTRAP_ADMIN_USERNAME and RETAIN_BOOTSTRAP_ADMIN_PASSWORD must be set together":** Either the administrator password was not entered in step 2, or only the password was cleared in step 6, but the username was not removed.
- **The connection is dropped immediately after logging in:** The browser is not storing cookies, typically because you are not using HTTPS. For a production deployment, configure HTTPS. For local testing using `http://127.0.0.1`, you can temporarily change `RETAIN_SESSION_COOKIE_SECURE` to `0`.
- **A "request origin is not allowed" error appears when saving or submitting:** The `RETAIN_ALLOWED_ORIGINS` variable is not set correctly. It must match the protocol, domain, and port in the browser's address bar.
- **The translation submission displays "The platform has not been configured with a translation model / OCR":** Go to "Platform Settings," configure the settings, and save.
- **The submission displays "Insufficient page quota":** The administrator must allocate page quota to the account in the "Account Management" section.

# For Developers

If you want to directly call the API using the CLI instead of the frontend, you can use the following methods.

First, define a few variables:

```bash
export HOST="http://127.0.0.1:40001"
# You can omit the API key when accessing through 40001 (NGINX will add it). For direct access to 41000 or when explicitly using the key, use the automatically generated key (replace with your own key if you have changed it).
export X_API_KEY="$(docker compose exec -T app cat /run/retainpdf-key/backend-api-key)"
export OCR_PROVIDER="paddle"
export PADDLE_TOKEN="your-paddle-token"
export MINERU_TOKEN="your-mineru-token"
export MODEL_API_KEY="your-model-api-key"
export MODEL="deepseek-flash"
export BASE_URL="https://api.deepseek.com/v1"
```

## Health Check

```bash
curl "$HOST/health"
```

## Upload PDF

```bash
curl -X POST "$HOST/api/v1/uploads" \
  -H "X-API-Key: $X_API_KEY" \
  -F "file=@/absolute/path/to/your.pdf"
```

The response will include:

- `upload_id`
- `filename`
- `page_count`

## Create an Asynchronous Task

Fill in the `upload_id` returned from the previous step:

```bash
curl -X POST "$HOST/api/v1/jobs" \
  -H "X-API-Key: $X_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "workflow": "book",
    "source": {
      "upload_id": "your-upload-id"
    },
    "ocr": {
      "provider": "'"$OCR_PROVIDER"'",
      "paddle_token": "'"$PADDLE_TOKEN"'",
      "mineru_token": "'"$MINERU_TOKEN"'"
    },
    "translation": {
      "api_key": "'"$MODEL_API_KEY"'",
      "model": "'"$MODEL"'",
      "base_url": "'"$BASE_URL"'",
      "mode": "sci"
    },
    "render": {
      "render_mode": "auto"
    },
    "runtime": {
      "workers": 100,
      "batch_size": 1,
      "classify_batch_size": 12,
      "compile_workers": 8,
      "timeout_seconds": 1800
    }
  }'
```

The response will include:

- `job_id`
- `status`

## Query Task Status

```bash
curl -H "X-API-Key: $X_API_KEY" \
  "$HOST/api/v1/jobs/your-job-id"
```

Pay attention to the following fields:

- `status`
- `stage`
- `stage_detail`
- `progress`
- `actions`

The typical final states of a task are:

- `succeeded`
- `failed`
- `canceled`

## Download Results

Download the PDF:

```bash
curl -L -H "X-API-Key: $X_API_KEY" \
  "$HOST/api/v1/jobs/your-job-id/files/output/translated.pdf" \
  -o translated.pdf
```

Download the original Markdown (OCR recognition result, not the translation):

```bash
curl -L -H "X-API-Key: $X_API_KEY" \
  "$HOST/api/v1/jobs/your-job-id/files/output/ocr.md" \
  -o ocr.md
```

Download the complete ZIP archive (available only after the task is successful):

```bash
curl -L -H "X-API-Key: $X_API_KEY" \
  "$HOST/api/v1/jobs/your-job-id/files/output/all.zip" \
  -o result.zip
```

## Cancel a Task

```bash
curl -X POST -H "X-API-Key: $X_API_KEY" \
  "$HOST/api/v1/jobs/your-job-id/actions/cancel"
```