# UPAY SERVICES — Production Deployment & Operations Guide (cPanel & VPS)

This guide covers portable, hosting-neutral deployment for:
- **Public Website + Django API Backend:** `https://upayservices.com` (`public_website/`, WSGI `config.wsgi:application`)
- **Tools Portal (`tools_portal` Django app):** `https://tools.upayservices.com` (`public_website/`, host-routed via `ToolsHostRoutingMiddleware` -> `config.tools_urls`)
- **Admin Panel Static Frontend:** `https://console.upayservices.com` (`admin_panel/app/`)

> **Important:** Never commit `.env`, `.env.*`, `db.sqlite3`, `admin_panel/app/config/runtime-config.js`, or Firebase Admin SDK `*-firebase-adminsdk-*.json` files to Git or include them in deploy archives.

---

## 1. Environment Variables & Secret Storage

### Backend (`public_website/.env` or host environment)
Use [public_website/.env.example](file:///Users/vikaschauhan/Desktop/algocoretech/upayservices/public_website/.env.example) as the reference template:

| Variable | Production Requirement | Notes |
|---|---|---|
| `DJANGO_DEBUG` | `False` | Enforces production hardening |
| `DJANGO_SECRET_KEY` | Strong random value (>= 32 chars) | Insecure `django-insecure-*` values are rejected |
| `DJANGO_ALLOWED_HOSTS` | `upayservices.com,www.upayservices.com,console.upayservices.com,tools.upayservices.com` | Wildcard `*` is rejected in production |
| `USE_SQLITE` | `False` | SQLite is blocked when `DJANGO_DEBUG=False` |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | MySQL / MariaDB connection | Portable across cPanel & VPS |
| `PUBLIC_WEBSITE_URL` | `https://upayservices.com` | Used for canonical URLs & sitemap fallbacks |
| `ADMIN_PANEL_BASE_URL` | `https://console.upayservices.com` | Must be HTTPS and non-localhost |
| `TOOLS_PORTAL_URL`, `TOOLS_PORTAL_HOSTS` | `https://tools.upayservices.com`, `tools.upayservices.com` | Enables host routing to `tools_portal` without a separate Flask server |
| `TOOLS_STORAGE_ROOT` | Absolute path outside app source tree (e.g. `/var/lib/upayservices/tools_storage`) | Stores uploaded tool HTML/ZIP packages (`0750`) |
| `TOOLS_SESSION_TIMEOUT_SECONDS` | `600` (default 10 min) | Idle/max session limit for Tools users |
| `CORS_ALLOWED_ORIGINS` | `https://console.upayservices.com` | Localhost rejected when `DJANGO_DEBUG=False` |
| `CSRF_TRUSTED_ORIGINS` | `https://upayservices.com,https://www.upayservices.com,https://console.upayservices.com,https://tools.upayservices.com` | Must match HTTPS origins |
| `FIREBASE_WEB_API_KEY` | Public Firebase Web API Key | Used by Django for server-mediated Tools password verification & lockout tracking |
| `SECURE_SSL_REDIRECT` | `True` | Redirect HTTP -> HTTPS |
| `SECURE_USE_PROXY_SSL_HEADER` | `True` | Trusts `X-Forwarded-Proto: https` behind Nginx/Apache/cPanel |
| `SECURE_HSTS_SECONDS` | `31536000` | 1-year HSTS (set lower first during initial rollout if desired) |
| `FIREBASE_SERVICE_ACCOUNT_PATH` | Absolute path outside webroot | e.g. `/etc/upayservices/secrets/firebase-sa.json` with `chmod 600` |
| `RESEND_API_KEY`, `RESEND_FROM_EMAIL` | Secret key & verified sender | Required for device-verification emails |
| `CLOUDINARY_URL` | Restricted `Media Library User` + folder `Contributor` URL | Never expose in frontend; setup key is not needed at runtime |
| `TRACKING_DB_*` | Read-only tracking MySQL connection (`SELECT`-only user) | Optional alias `tracking` |

### Firebase Service-Account Key Handling
1. Do **not** bundle `*-firebase-adminsdk-*.json` inside deploy tarballs/ZIPs or under `public_html/` / `staticfiles/`.
2. On **VPS:** place the JSON file in a root/service-user-owned directory outside the repo (e.g., `/etc/upayservices/secrets/firebase-sa.json`, `chmod 600`), and set `FIREBASE_SERVICE_ACCOUNT_PATH` in the systemd/environment file.
3. On **cPanel:** upload the JSON file via SFTP into `/home/<cpanel_user>/secrets/firebase-sa.json` (outside `public_html`), restrict permissions to `0600`, and set `FIREBASE_SERVICE_ACCOUNT_PATH` in cPanel **Setup Python App** environment variables.

---

## 2. Database Setup (MySQL / MariaDB)

1. Create a MySQL/MariaDB database (`utf8mb4` / `utf8mb4_unicode_ci`) and dedicated application user with least-privilege permissions on `DB_NAME`.
2. Ensure `USE_SQLITE=False` and configure `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD`.
3. Install dependencies and apply migrations (never run migrations on the read-only `tracking` database; `ExternalTrackingRouter` enforces this automatically):
   ```bash
   python3 -m venv .venv
   .venv/bin/pip install -r public_website/requirements.txt
   # On cPanel/VPS if WSGI server uses gunicorn:
   .venv/bin/pip install gunicorn
   .venv/bin/python public_website/manage.py migrate --noinput
   ```
4. Collect static assets:
   ```bash
   .venv/bin/python public_website/manage.py collectstatic --noinput
   ```
5. Provision the initial Super Admin using an already verified Firebase account:
   ```bash
   .venv/bin/python public_website/manage.py provision_super_admin --email <verified-super-admin-email>
   ```

6. Import the 8 legacy tools from `tools/safe/` into `TOOLS_STORAGE_ROOT`:
   ```bash
   .venv/bin/python public_website/manage.py import_legacy_tools
   ```

---

## 3. Running `manage.py check --deploy` Safely

You can verify Django deployment checks offline with non-secret dummy values (never print or use real production secrets):

```bash
DJANGO_DEBUG=False \
DJANGO_SECRET_KEY='dummy-non-secret-validation-key-with-at-least-fifty-unique-chars-012345' \
DJANGO_ALLOWED_HOSTS='upayservices.com,www.upayservices.com,console.upayservices.com,tools.upayservices.com' \
USE_SQLITE=False \
DB_NAME='upay_public_db' \
DB_USER='upay_web' \
DB_HOST='127.0.0.1' \
PUBLIC_WEBSITE_URL='https://upayservices.com' \
ADMIN_PANEL_BASE_URL='https://console.upayservices.com' \
TOOLS_PORTAL_URL='https://tools.upayservices.com' \
CORS_ALLOWED_ORIGINS='https://console.upayservices.com' \
CSRF_TRUSTED_ORIGINS='https://upayservices.com,https://www.upayservices.com,https://console.upayservices.com,https://tools.upayservices.com' \
public_website/.venv/bin/python public_website/manage.py check --deploy
```

---

## 4. Building & Hosting the Admin Panel (`https://console.upayservices.com`)

1. Copy `admin_panel/.env.production.example` to `admin_panel/.env.production` on your build environment and populate the public Firebase Web SDK fields + HTTPS URLs (`https://upayservices.com`). Do **not** alter `admin_panel/.env` used for local development.
2. Generate `admin_panel/app/config/runtime-config.js` in production mode (refuses `http://` or `localhost`/`127.0.0.1` URLs):
   ```bash
   python3 admin_panel/scripts/build_config.py --mode production
   ```
   *(Or from `admin_panel/`: `npm run build:config:prod`.)*
3. Deploy the contents of `admin_panel/app/` cleanly as static files to the `console.upayservices.com` virtual host / document root.
   - Ensure `X-Robots-Tag: noindex, nofollow` is served or preserved alongside `<meta name="robots" content="noindex, nofollow">` on all Admin Panel pages.
   - Add SPA/clean rewrite rules only if needed; standard `.html` filenames (`login.html`, `dashboard.html`, etc.) work out of the box.

---

## 5. Platform-Specific Setup

### Option A: Shared cPanel Hosting
1. Configure domains/subdomains:
   - `upayservices.com` / `www.upayservices.com`: proxied to **Setup Python App** (Passenger WSGI) pointing to `public_website/` with application startup file `config/wsgi.py` and callable `application`.
   - `console.upayservices.com`: static document root serving built `admin_panel/app/`.
2. Enable AutoSSL / Let's Encrypt HTTPS certificates on `upayservices.com`, `www.upayservices.com`, and `console.upayservices.com`.
3. Configure Apache `.htaccess` / cPanel static alias so `/static/` serves `public_website/staticfiles/` directly.
4. Set all backend environment variables inside cPanel **Setup Python App** and keep secret files outside `public_html`.

### Option B: VPS (Ubuntu/Debian + Nginx + Gunicorn + systemd)
1. Run Django under a dedicated non-root system user via systemd + Gunicorn:
   ```ini
   [Service]
   User=upayapp
   Group=www-data
   WorkingDirectory=/srv/upayservices/public_website
   EnvironmentFile=/etc/upayservices/backend.env
   ExecStart=/srv/upayservices/.venv/bin/gunicorn config.wsgi:application \
     --bind unix:/run/upayservices/gunicorn.sock \
     --workers 3 --timeout 60
   ```
2. Terminate TLS (Let's Encrypt / Certbot) in Nginx:
   - Server block 1 (`upayservices.com`, `www.upayservices.com`):
     - Serve `/static/` directly from `/srv/upayservices/public_website/staticfiles/`.
     - Proxy application routes (`/`, `/api/`, etc.) to `unix:/run/upayservices/gunicorn.sock` passing `X-Forwarded-Proto $scheme`, `X-Forwarded-For $proxy_add_x_forwarded_for`, and `Host $host`.
   - Server block 2 (`console.upayservices.com`):
     - Serve `/srv/upayservices/admin_panel/app/` with `add_header X-Robots-Tag "noindex, nofollow" always;`.

---

## 6. Backups & Restores

1. **Automated Daily MySQL Backups (off-server or encrypted):**
   ```bash
   mysqldump --single-transaction --routines --triggers -h "$DB_HOST" -u "$DB_USER" -p "$DB_NAME" | gzip > "upay_public_db_$(date +%F).sql.gz"
   ```
2. **Restore Verification:**
   ```bash
   gunzip -c upay_public_db_YYYY-MM-DD.sql.gz | mysql -h "$DB_HOST" -u "$DB_USER" -p "$DB_NAME"
   ```
3. Retain at least 14 daily and 4 weekly encrypted backups outside the application server, along with encrypted copies of `/etc/upayservices/` secret configs.

---

## 7. Legacy Local Media (`public_website/media/uploads/`) Migration Plan

New Admin Panel uploads go directly to Cloudinary (`upay-services/production/<module>/...`), while **13 legacy PNG files** currently exist under `public_website/media/uploads/`:
- `admin_users/` (1), `employees/` (1), `hero/` (1), `interns/` (1), `profile/usr-113/` (1), `services/` (7).

**Why action is needed before cutover:** Local `MEDIA_URL` is only served in `DEBUG=True` (`config/urls.py`). In production (`DEBUG=False`), any DB record still pointing to `/media/uploads/...` or a local `ImageField` value will 404 unless migrated or served from persistent storage.

**Recommended Migration Steps (before removing any local files):**
1. Audit all DB rows across `SiteConfig` (`welcome_image`, `about_image`, `about_story_image`), `HeroSlide` (`image`, `image_url`), `Service` (`image`, `image_url`), `Branch` (`photo`), `TeamMember` (`photo`), `RegistrationCertification` (`document_file`, `document_url`), `OfferPromotion` (`banner_image`), `Testimonial` (`customer_photo`, `customer_photo_url`), `GalleryItem` (`image`, `image_url`), `Employee` (`photo`, `photo_url`), `Intern` (`photo`, `photo_url`), and `AdminUserProfile` (`photo`, `photo_url`).
2. For each active record referencing a local file:
   - Public website assets -> upload via `upload_image_to_cloudinary(..., delivery_type='upload')` under `upay-services/production/<module>/`, save the Cloudinary `secure_url` in `*_url`, and clear the legacy `ImageField`.
   - Admin-only HR/profile assets (`employees`, `interns`, `admin_users`, `profiles/<user_code>`) -> upload with `delivery_type='authenticated'` and save the signed URL cleanly in `photo_url`.
3. Verify all rendered Admin Panel & public website images load with `https://res.cloudinary.com/...` URLs and HTTP 200.
4. Keep a backup archive of `public_website/media/` for 30 days after cutover before deleting any local media files.

---

## 8. Standalone Tools Service (`tools/` -> `tools.upayservices.com`), Docker, Nginx & Cloudflare Tunnel Notes

1. **Standalone Service Boundary & Docker Deployment**:
   - The Tools portal is a **standalone Django project** inside `tools/` (`tools/config/wsgi.py`), completely independent of `public_website/` (`upayservices.com`) and built with its own container definition (`tools/Dockerfile`, zero Flask runtime).
   - Mount `TOOLS_STORAGE_ROOT` (e.g. `/var/lib/upayservices/tools_storage`) as a persistent Docker/host volume outside the application source tree so admin-uploaded tool packages survive container rebuilds.
   - Supply all Tools database (`TOOLS_DB_*`), Firebase (`FIREBASE_SERVICE_ACCOUNT_PATH`, `FIREBASE_WEB_*`), and internal bridge (`TOOLS_INTERNAL_API_SECRET`) variables through `tools/.env` or container secrets (see `tools/.env.example`). Never copy `public_website/.env` or put `TOOLS_INTERNAL_API_SECRET` in browser JavaScript.
2. **Server-to-Server Admin Panel Bridge**:
   - `public_website` exposes RBAC-protected Admin API proxy routes (`/api/admin/tools/`, `/api/admin/tools-users/`, `/api/admin/tools-logs/`) that authenticate requests server-side to the standalone `tools/` internal API using `TOOLS_SERVICE_URL` and the shared `X-Tools-Service-Secret` (`TOOLS_INTERNAL_API_SECRET`).
   - Browser clients (`console.upayservices.com`) never call `tools/internal/api/*` directly and never see `TOOLS_INTERNAL_API_SECRET`.
3. **Nginx Reverse Proxy & Cloudflare Tunnel (`tools.upayservices.com`)**:
   - Add a dedicated Nginx server block for `tools.upayservices.com` proxying to the standalone `tools` service container/Gunicorn upstream (e.g. `http://tools:8001` or `http://127.0.0.1:8001`), forwarding `Host $host`, `X-Forwarded-Proto $scheme`, and `X-Forwarded-For $proxy_add_x_forwarded_for`, and serving `/static/` from the `tools` container's `staticfiles/`.
   - In Cloudflare Zero Trust / `cloudflared` ingress & DNS, create a `CNAME` record for `tools.upayservices.com` -> your tunnel `<UUID>.cfargotunnel.com` (proxied) and route `hostname: tools.upayservices.com` to the Nginx/Tools upstream alongside `upayservices.com` and `console.upayservices.com`.
4. **Tool Isolation & Content-Security Rules**:
   - All uploaded `.html`/`.htm`/`.zip` files are validated for size (`2 MB` HTML / `10 MB` ZIP / `25 MB` extracted / max `150` files), allowed static extensions, symlinks, and path traversal, then stored in `TOOLS_STORAGE_ROOT` (unmapped to `/media/` or `/static/`).
   - Tool HTML runs inside a sandboxed `<iframe sandbox="allow-scripts allow-forms allow-downloads allow-modals allow-popups">` AND HTTP response headers `Content-Security-Policy: sandbox allow-scripts allow-forms allow-downloads allow-modals allow-popups; frame-ancestors 'self';` + `X-Frame-Options: SAMEORIGIN`. Because `allow-same-origin` is omitted, uploaded tool scripts run in an opaque `null` origin and cannot read `tools.upayservices.com` cookies (`upay_tools_sessionid` / `upay_tools_csrftoken`), localStorage/sessionStorage, or parent login DOM.
   - Static/ZIP relative assets load via HMAC-signed short-lived capability tokens (`/sandbox/<slug>/<token>/<asset_path>`) verified on every request against active tool & active `ToolsUserProfile` status.
5. **Lockout & Firebase Considerations**:
   - Password verification is mediated on the standalone `tools/` Django backend (`accounts:signInWithPassword` + `verify_firebase_id_token`), enforcing persistent DB-backed lockouts (`5 wrong attempts -> 30 min`, next `5 -> 24 hr` until success) BEFORE calling Firebase so even valid credentials cannot bypass an active lock.
   - Remaining consideration: Firebase's public Web Identity Toolkit endpoint independently accepts requests using a project's public Web API Key outside this portal; however, bypassing the login UI cannot issue a `tools.upayservices.com` session cookie while the Tools server lock or user deactivation is active.
