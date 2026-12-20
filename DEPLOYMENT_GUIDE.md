# UPAY SERVICES — aaPanel + Docker Compose Production Deployment Guide

This guide covers deploying **UPAY SERVICES** with Docker Compose ([`compose.yaml`](compose.yaml)) on an Ubuntu Server managed through **aaPanel**, keeping all four services isolated:

| Service | Container | Host Binding (Loopback Only) | Container Port | Public Domain | Persistent Volume / Secret Mount |
|---|---|---|---|---|---|
| `mysql` | `upay_mysql` | *None* (`upay_internal` network only) | `3306` | — | `upay_mysql_data:/var/lib/mysql` |
| `tools` | `upay_tools` | `127.0.0.1:8001` | `8001` | `https://tools.upayservices.com` | `upay_tools_storage:/var/lib/upayservices/tools_storage` + `firebase-sa.json:ro` |
| `public_website` | `upay_public_website` | `127.0.0.1:8000` | `8000` | `https://upayservices.com` | `firebase-sa.json:ro` |
| `admin_panel` | `upay_admin_panel` | `127.0.0.1:5500` | `80` | `https://console.upayservices.com` | Generates `runtime-config.js` at startup from public env vars |

> **Critical Data & Security Rule:**
> Never put live MySQL dumps, real user/application/inquiry records, `.env*` files, or Firebase service-account JSON credentials into GitHub or inside Docker images. In production, both Django apps require **MySQL** (`USE_SQLITE=False` and `TOOLS_USE_SQLITE=False`). SQLite is allowed only in local development (`DJANGO_DEBUG=True`).

---

## Deployment Sequence (Ubuntu + aaPanel + Docker Compose + Cloudflare Tunnel)

### Step 1 — Prepare Ubuntu & Install aaPanel Safely
1. Connect to your Ubuntu 22.04/24.04 server via SSH and install updates (`sudo apt update && sudo apt upgrade -y && sudo apt install -y git curl openssh-server`).
2. Install aaPanel using the current official installer from `https://www.aapanel.com/new/download.html`.
3. Immediately secure aaPanel's management interface:
   - Log into aaPanel and change the default **username** and **password**.
   - Change the **panel port** and set a custom **security entrance** path.
   - Enable panel **HTTPS** and restrict the aaPanel management port via firewall (`ufw` / host firewall) to your trusted management/LAN IP or VPN/SSH tunnel only. **Never** expose the aaPanel management UI through your public Cloudflare Tunnel.
4. Inside aaPanel, open the **Docker** section and enable/install **Docker Engine** and **Docker Compose** (`docker compose version` should report v2+).

### Step 2 — Clone the Repository
```bash
sudo mkdir -p /srv/upayservices
sudo chown -R "$USER":"$USER" /srv/upayservices
git clone <your-repository-url> /srv/upayservices
cd /srv/upayservices
```

### Step 3 — Prepare Host Secrets & Per-App Environment Files
1. Store your Firebase Admin SDK service-account JSON **outside the repository and outside every public webroot**:
   ```bash
   sudo mkdir -p /etc/upayservices/secrets
   # From your local machine: scp <firebase-sa>.json <user>@<server>:/tmp/firebase-sa.json
   sudo mv /tmp/firebase-sa.json /etc/upayservices/secrets/firebase-sa.json
   # UID/GID 10001 matches appuser inside public_website and tools containers
   sudo chown 10001:10001 /etc/upayservices/secrets/firebase-sa.json
   sudo chmod 400 /etc/upayservices/secrets/firebase-sa.json
   ```
   > **Important:** Create `/etc/upayservices/secrets/firebase-sa.json` as an actual file *before* starting Docker Compose; otherwise Docker will create an empty directory at that path.

2. Create the four environment files from their checked-in templates (and lock down permissions):
   ```bash
   cd /srv/upayservices
   cp .env.mysql.example .env.mysql
   cp public_website/.env.production.example public_website/.env.production
   cp tools/.env.production.example tools/.env.production
   cp admin_panel/.env.production.example admin_panel/.env.production
   chmod 600 .env.mysql public_website/.env.production tools/.env.production admin_panel/.env.production
   ```

3. Fill required production values carefully:
   - **`.env.mysql`**: Set strong unique `MYSQL_ROOT_PASSWORD`, `DB_PASSWORD`, and `TOOLS_DB_PASSWORD`.
   - **`tools/.env.production`**:
     - Generate an independent `DJANGO_SECRET_KEY` (>= 50 random chars).
     - Set `TOOLS_DB_HOST=mysql`, `TOOLS_DB_NAME=upay_tools_db`, `TOOLS_DB_USER=upay_tools`, matching `TOOLS_DB_PASSWORD`.
     - Set `DJANGO_ALLOWED_HOSTS=tools.upayservices.com,tools` (`tools` is required so `public_website` reaches `http://tools:8001` over `upay_internal`).
     - Set a strong `TOOLS_INTERNAL_API_SECRET` (>= 32 random chars).
     - Set `FIREBASE_SERVICE_ACCOUNT_PATH=/etc/upayservices/secrets/firebase-sa.json` and your project `FIREBASE_WEB_API_KEY`.
   - **`public_website/.env.production`**:
     - Generate an independent `DJANGO_SECRET_KEY` (>= 50 random chars).
     - Set `DB_HOST=mysql`, `DB_NAME=upay_public_db`, `DB_USER=upay_web`, matching `DB_PASSWORD`.
     - Set `TOOLS_SERVICE_URL=http://tools:8001` and the **exact same** `TOOLS_INTERNAL_API_SECRET` as `tools/.env.production`.
     - Set `FIREBASE_SERVICE_ACCOUNT_PATH=/etc/upayservices/secrets/firebase-sa.json`, `RESEND_API_KEY`, verified `RESEND_FROM_EMAIL`, `INQUIRY_NOTIFICATION_EMAILS`, `CLOUDINARY_URL`, and read-only external `TRACKING_DB_*` credentials.
   - **`admin_panel/.env.production`** *(public client values ONLY — zero backend secrets)*:
     - Keep `ADMIN_BUILD_MODE=production`, `ADMIN_API_BASE_URL=https://upayservices.com`, `PUBLIC_WEBSITE_URL=https://upayservices.com`.
     - Fill public Firebase Web SDK config (`FIREBASE_API_KEY`, `FIREBASE_AUTH_DOMAIN`, `FIREBASE_PROJECT_ID`, `FIREBASE_STORAGE_BUCKET`, `FIREBASE_MESSAGING_SENDER_ID`, `FIREBASE_APP_ID`, `FIREBASE_MEASUREMENT_ID`).

### Step 4 — Confirm Persistent Volumes & First-Time MySQL Setup
[`compose.yaml`](compose.yaml) defines two named persistent volumes:
- `upay_mysql_data` (`/var/lib/mysql`)
- `upay_tools_storage` (`/var/lib/upayservices/tools_storage`)

[`deploy/mysql/init/01-init-databases.sh`](deploy/mysql/init/01-init-databases.sh) runs **only once** when `upay_mysql_data` is completely empty, creating `upay_public_db` (least-privilege user `upay_web`) and `upay_tools_db` (least-privilege user `upay_tools`). If `upay_mysql_data` already exists, MySQL ignores `/docker-entrypoint-initdb.d/` and preserves existing data.

### Step 5 — Build & Start the Compose Stack
```bash
cd /srv/upayservices
docker compose build
docker compose up -d
docker compose ps
```
Verify all four containers (`upay_mysql`, `upay_tools`, `upay_public_website`, `upay_admin_panel`) reach `healthy` status.

> If you are migrating existing MySQL data from another machine instead of starting blank, restore your dump **before or right after Step 5** following [`DATABASE_SETUP_AND_BACKUP_GUIDE.md`](DATABASE_SETUP_AND_BACKUP_GUIDE.md#4-moving-existing-mysql-data-to-the-server-outside-github).

### Step 6 — Run Database Migrations Explicitly (First-Time & Schema Changes)
```bash
docker compose exec tools python manage.py migrate
docker compose exec public_website python manage.py migrate --database=default
```
> Never run migrations on the read-only `tracking` database alias (`ExternalTrackingRouter` automatically skips it).

Provision your initial verified Super Admin account if not already restored from your DB dump:
```bash
docker compose exec public_website python manage.py provision_super_admin --email <verified-super-admin-email>
```

### Step 7 — Import Starter Tools Once (First-Time Setup Only)
Starter HTML tools in `tools/safe/` remain tracked in Git. Import them into `upay_tools_db` and the persistent `upay_tools_storage` volume **once manually** (do not schedule this on container startup):
```bash
docker compose exec tools python manage.py import_legacy_tools
```
This command is idempotent and skips any slug already imported; subsequent tool uploads and updates from the Admin Panel stay safely inside `upay_tools_storage`.

Verify container endpoints on loopback before exposing them externally:
```bash
curl -fsS -H "Host: tools.upayservices.com" -H "X-Forwarded-Proto: https" http://127.0.0.1:8001/healthz
curl -fsS -H "Host: upayservices.com" -H "X-Forwarded-Proto: https" http://127.0.0.1:8000/healthz
curl -fsS http://127.0.0.1:5500/healthz
```

### Step 8 — Configure aaPanel Nginx Reverse Proxies
Inside aaPanel (**Website → Add Site → Reverse Proxy**), create three sites forwarding to loopback-bound containers only:

1. **`upayservices.com`** (`www.upayservices.com`) → Proxy to `http://127.0.0.1:8000`
   - Pass `Host $host`, `X-Real-IP $remote_addr`, `X-Forwarded-For $proxy_add_x_forwarded_for`, and `X-Forwarded-Proto $scheme` (or `https` if behind Cloudflare Tunnel).
   - Set `client_max_body_size 15m;` (supports image & candidate PDF uploads).
2. **`console.upayservices.com`** → Proxy to `http://127.0.0.1:5500`
   - Ensure `X-Robots-Tag "noindex, nofollow" always;` is preserved.
   - `admin_panel` Nginx already enforces `Cache-Control: no-store` on `/config/runtime-config.js`.
3. **`tools.upayservices.com`** → Proxy to `http://127.0.0.1:8001`
   - Set `client_max_body_size 15m;` (supports up to 10 MB `.zip` tool uploads).
   - Pass `Host $host`, `X-Real-IP $remote_addr`, `X-Forwarded-For $proxy_add_x_forwarded_for`, and `X-Forwarded-Proto $scheme`.
   - Ensure `X-Robots-Tag "noindex, nofollow" always;` is present.

*(Static files for both Django containers are served cleanly out of the box via WhiteNoise + `collectstatic` built into each image.)*

### Step 9 — Configure Cloudflare Tunnel (After Local Loopback Checks Pass)
1. Install `cloudflared` on the Ubuntu Server and create/authenticate a named tunnel (`cloudflared tunnel create upay-prod`).
2. Route DNS CNAMEs (`upayservices.com`, `www.upayservices.com`, `console.upayservices.com`, `tools.upayservices.com`) to `<TUNNEL_UUID>.cfargotunnel.com` (proxied).
3. Configure `/etc/cloudflared/config.yml` ingress to forward those four hostnames to local aaPanel Nginx (`http://127.0.0.1:80` or HTTPS origin port) and return `http_status:404` as fallback.
4. Keep firewall ports `3306`, `8000`, `8001`, `5500`, `80`, and `443` closed to the public internet; permit only LAN/management SSH and outbound `cloudflared` traffic.
5. In **Firebase Console → Authentication → Settings → Authorized domains**, ensure `upayservices.com`, `console.upayservices.com`, and `tools.upayservices.com` are authorized.

### Step 10 — Backups, Restore & Safe Code Upgrades

#### Safe Code Upgrade Procedure (Preserves MySQL & Tools Storage)
**NEVER run `docker compose down -v` in production** (`-v` destroys persistent volumes!). To deploy an update safely:
```bash
cd /srv/upayservices
# 1. Take a pre-upgrade backup (see DATABASE_SETUP_AND_BACKUP_GUIDE.md)
git pull --ff-only
# 2. Rebuild and recreate app containers without wiping volumes
docker compose up -d --build tools public_website admin_panel
# 3. Run schema migrations explicitly (never re-run first-time init or import_legacy_tools blindly)
docker compose exec tools python manage.py migrate
docker compose exec public_website python manage.py migrate --database=default
docker compose exec public_website python manage.py check --deploy
```

#### Automated Backups & Restore
See [`DATABASE_SETUP_AND_BACKUP_GUIDE.md`](DATABASE_SETUP_AND_BACKUP_GUIDE.md) for daily `mysqldump` commands (`upay_public_db` and `upay_tools_db`), `upay_tools_storage` volume archives, and verified restore commands.
