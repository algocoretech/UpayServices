# UPAY SERVICES

UPAY SERVICES is organized as **three independently containerized & deployable applications** plus a dedicated persistent MySQL service orchestrated via [`compose.yaml`](compose.yaml):

| Service | Directory | Container Name | Internal / Loopback Port | Target Domain | Stack |
|---|---|---|---|---|---|
| **MySQL** | [`deploy/mysql/init/`](deploy/mysql/init/) | `upay_mysql` | `3306` (`upay_internal` only, no host port) | Internal only | MySQL 8.4 (`upay_mysql_data` volume) |
| **Public Website & Admin API** | [`public_website/`](public_website/) | `upay_public_website` | `127.0.0.1:8000` -> `:8000` | `https://upayservices.com` | Django + Gunicorn + WhiteNoise + PyMySQL + Cloudinary + Resend + Firebase Admin SDK |
| **Admin Panel** | [`admin_panel/`](admin_panel/) | `upay_admin_panel` | `127.0.0.1:5500` -> `:80` | `https://console.upayservices.com` | Nginx-alpine + static HTML/JS + startup `runtime-config.js` |
| **Standalone Tools Portal** | [`tools/`](tools/) | `upay_tools` | `127.0.0.1:8001` -> `:8001` (also `http://tools:8001`) | `https://tools.upayservices.com` | Standalone Django + Gunicorn + WhiteNoise + PyMySQL + Firebase Admin SDK (`upay_tools_storage` volume) |

---

## Repository Structure

```text
upayservices/
├── compose.yaml                     # Production Docker Compose stack (MySQL + 3 app containers)
├── .env.mysql.example               # Template for server-side MySQL container env (.env.mysql)
├── deploy/
│   └── mysql/init/
│       └── 01-init-databases.sh     # First-time MySQL DB & least-privilege user init script
├── public_website/                  # Django public site, REST APIs, RBAC Admin API & Tools proxy
│   ├── Dockerfile                   # Gunicorn container definition (Django/WhiteNoise)
│   ├── .dockerignore                # Excludes secrets, SQLite DBs, media, PDFs, venvs
│   ├── .env.example                 # Local development env template
│   └── .env.production.example      # Production Docker env template
├── admin_panel/                     # Admin Panel frontend (Nginx static container)
│   ├── Dockerfile                   # Nginx-alpine + startup runtime-config.js builder
│   ├── .dockerignore                # Excludes design UI dumps, .env*, generated runtime-config.js
│   ├── nginx.conf                   # Security/noindex headers & no-store runtime-config.js rule
│   ├── docker-entrypoint.sh         # Generates runtime-config.js on startup from public env vars
│   ├── .env.example                 # Local development public web config template
│   ├── .env.production.example      # Production public web config template (non-secret only)
│   ├── app/                         # Static HTML, CSS, ES Modules, branding assets
│   ├── scripts/                     # build_config.py (validates & generates runtime-config.js)
│   └── ui/                          # Original exported design references (excluded from container)
├── tools/                           # Standalone Django Tools service & sandboxed utility portal
│   ├── Dockerfile                   # Gunicorn container definition (mounts persistent tools_storage)
│   ├── .dockerignore                # Excludes secrets, SQLite DBs, local tool storage, venvs
│   ├── .env.example                 # Local development env template
│   ├── .env.production.example      # Production Docker env template
│   ├── config/                      # Django settings, URLs, WSGI/ASGI entry points
│   ├── portal/                      # Auth, persistent lockouts, internal API, sandbox routes
│   └── safe/                        # Starter HTML tool sources imported once via import_legacy_tools
├── loading/                         # Exported loading-screen HTML design references (non-runtime)
├── unused/                          # Archived obsolete files retained for review
├── *.md                             # Root documentation (README, DEPLOYMENT_GUIDE, DB/API/audit docs)
└── .gitignore                       # Excludes secrets, .env*, JSON keys, SQLite/dumps, runtime storage
```

---

## Architecture & Security Highlights

- **Single Backend Ownership for Public Content & Admin API**: `public_website/` owns `upay_public_db` migrations, public pages, certificate SVG previews, and RBAC-protected `/api/admin/*` endpoints.
- **External Application Tracking (`tracking` alias)**: `public_website/` connects read-only (`SELECT`-only) to `upayssmk_upay_trackingDB.applications`, resolving `service_id` / `sub_service_id` keys via [`public_website/tracking/service_catalog.py`](public_website/tracking/service_catalog.py) while masking phone numbers and omitting amount columns from visible tracking views.
- **Admin Authentication & RBAC**: Firebase ID token verification via Firebase Admin SDK combined with active `AdminUserProfile` checks, single-use Resend email device verification (`7`-day trusted-device window), and `Super Admin` / `Admin` / granular `Staff` permissions.
- **Isolated Tools Portal (`tools/`)**: Separate Django project and MySQL database (`upay_tools_db`) with single-step Firebase Email + Password login gated by active `ToolsUserProfile`, persistent escalating lockouts (`5` failed attempts -> `30m`, next `5` -> `24h`), sandboxed `<iframe>` execution (`allow-same-origin` omitted), and private server-to-server `http://tools:8001/internal/api/*` communication protected by `TOOLS_INTERNAL_API_SECRET`.
- **Database Isolation**: MySQL runs inside `upay_internal` with no host/public port; `upay_web` and `upay_tools` hold privileges strictly scoped to their respective databases. Production forbids SQLite (`USE_SQLITE=False`, `TOOLS_USE_SQLITE=False`).

---

## Local Development Setup

> Never commit real `.env` / `.env.production` files or Firebase service-account JSON credentials. Copy the provided `.env.example` templates for local development.

### 1. Public Website & Admin Backend (`http://127.0.0.1:8000`)

```bash
python3 -m venv public_website/.venv
public_website/.venv/bin/pip install -r public_website/requirements.txt

# Configure public_website/.env from public_website/.env.example (USE_SQLITE=True allowed only when DJANGO_DEBUG=True)
public_website/.venv/bin/python public_website/manage.py migrate --database=default
public_website/.venv/bin/python public_website/manage.py runserver 0.0.0.0:8000
```

Provision your initial verified Super Admin account (when ready):

```bash
public_website/.venv/bin/python public_website/manage.py provision_super_admin --email <your-verified-firebase-email>
```

### 2. Admin Panel (`http://127.0.0.1:5500`)

```bash
# Configure admin_panel/.env from admin_panel/.env.example (public Firebase web config + local API URL)
python3 admin_panel/scripts/build_config.py --mode local
python3 -m http.server 5500 --directory admin_panel/app
```

### 3. Standalone Tools Portal (`http://127.0.0.1:8001`)

```bash
# Uses tools/requirements.txt in production; locally you can run with tools/ or the dev venv
# Configure tools/.env from tools/.env.example
DJANGO_DEBUG=True TOOLS_USE_SQLITE=True public_website/.venv/bin/python tools/manage.py migrate
DJANGO_DEBUG=True TOOLS_USE_SQLITE=True public_website/.venv/bin/python tools/manage.py import_legacy_tools
DJANGO_DEBUG=True TOOLS_USE_SQLITE=True public_website/.venv/bin/python tools/manage.py runserver 0.0.0.0:8001
```

---

## Running Automated Tests

All tests mock external Firebase, Cloudinary, Resend, and read-only tracking calls safely:

```bash
# Public Website, Application Tracking, and Admin API tests
public_website/.venv/bin/python public_website/manage.py test website tracking admin_api -v 2

# Standalone Tools Portal tests
DJANGO_DEBUG=True TOOLS_USE_SQLITE=True public_website/.venv/bin/python tools/manage.py test portal -v 2
```

---

## Production Deployment & Documentation

- See [`DEPLOYMENT_GUIDE.md`](DEPLOYMENT_GUIDE.md) for the complete aaPanel + Docker Compose (`compose.yaml`) deployment workflow, Nginx reverse proxy setup, Cloudflare Tunnel routing, safe code upgrades, and offline MySQL/volume backup & restore steps.
- See [`DATABASE_SETUP_AND_BACKUP_GUIDE.md`](DATABASE_SETUP_AND_BACKUP_GUIDE.md) for migrating existing MySQL data securely outside GitHub and ongoing backup verification.
- Additional project documentation:
  - [`API_DOCUMENTATION.md`](API_DOCUMENTATION.md)
  - [`DATABASE_ERD.md`](DATABASE_ERD.md)
  - [`DATABASE_SCHEMA_DOCUMENTATION.md`](DATABASE_SCHEMA_DOCUMENTATION.md)
  - [`ADMIN_PANEL_BACKEND_AUDIT.md`](ADMIN_PANEL_BACKEND_AUDIT.md)
  - [`ADMIN_PANEL_MODULE_MAPPING.md`](ADMIN_PANEL_MODULE_MAPPING.md)
  - [`ADMIN_PANEL_INTEGRATION_GUIDE.md`](ADMIN_PANEL_INTEGRATION_GUIDE.md)
  - [`ADMIN_PANEL_UI_BACKEND_INTEGRATION_ASSESSMENT.md`](ADMIN_PANEL_UI_BACKEND_INTEGRATION_ASSESSMENT.md)
