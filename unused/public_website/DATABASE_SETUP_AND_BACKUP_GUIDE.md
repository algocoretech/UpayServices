# UPAY SERVICES — MySQL Database Setup, Migration & Backup Guide

## 1. Configured Database Connections

| Alias | Database Name | Purpose | Migration Owner |
|---|---|---|---|
| `default` | `upay_public_db` | Public Website + Admin Panel (`website`, `tracking`, `admin_api`, Django core) | `public_website/` (`python manage.py migrate --database=default`) |
| `tracking` | `upayssmk_upay_trackingDB` | External Application Tracking (`applications` table, `SELECT`-only) | External host (Django `allow_migrate('tracking', ...)` returns `False`) |

## 2. Environment Variables (`public_website/.env`, Placeholders Only)

```ini
# Default MySQL Database
DB_NAME=upay_public_db
DB_USER=upay_web
DB_PASSWORD=<secret>
DB_HOST=127.0.0.1
DB_PORT=3306

# External Read-Only Tracking MySQL Database
TRACKING_DB_ENGINE=mysql
TRACKING_DB_HOST=<remote-host>
TRACKING_DB_PORT=3306
TRACKING_DB_NAME=upayssmk_upay_trackingDB
TRACKING_DB_USER=upayssmk_upay_sync
TRACKING_DB_PASSWORD=<secret>
```

Never commit `.env` or service account JSON files to version control.

## 3. Migration & Verification Commands

```bash
# Check pending model changes
.venv/bin/python manage.py makemigrations --check --dry-run

# Apply migrations strictly to the default database
.venv/bin/python manage.py migrate --database=default

# Run full automated test suite (website + tracking + admin_api)
.venv/bin/python manage.py test website tracking admin_api -v 2
```

## 4. Backup & Restore (`upay_public_db` + `media/`)

```bash
mysqldump -h 127.0.0.1 -P 3306 -u upay_web -p \
  --single-transaction --routines --triggers --set-gtid-purged=OFF \
  upay_public_db | gzip > upay_public_db_$(date +%Y%m%d_%H%M%S).sql.gz

tar -czf upay_media_$(date +%Y%m%d_%H%M%S).tar.gz media/
```
