# UPAY SERVICES — MySQL Database Setup, Migration & Backup Guide

## 1. Configured Databases & Isolation

| Service / Alias | Database Name | Purpose | Credentials / User | Migration Owner |
|---|---|---|---|---|
| `public_website` (`default`) | `upay_public_db` | Public Website + Admin Panel (`website`, `tracking`, `admin_api`, Django core) | `upay_web` (scoped strictly to `upay_public_db.*`) | `public_website/` (`manage.py migrate --database=default`) |
| `public_website` (`tracking`) | `upayssmk_upay_trackingDB` | External Application Tracking (`applications` table, `SELECT`-only) | `upayssmk_upay_sync` | External host (`ExternalTrackingRouter` forbids Django migrations) |
| `tools` (`default`) | `upay_tools_db` | Standalone Tools Portal (`ToolsUserProfile`, `PortalTool`, lockouts, audit logs) | `upay_tools` (scoped strictly to `upay_tools_db.*`) | `tools/` (`manage.py migrate`) |

> **Production Database Rule:** Production containers use MySQL (`DB_HOST=mysql` and `TOOLS_DB_HOST=mysql` inside [`compose.yaml`](compose.yaml)). SQLite is strictly disabled when `DJANGO_DEBUG=False`.

---

## 2. First-Time Initialization vs. Upgrades

- **First-Time Initialization**: When Docker starts `mysql` with an empty `upay_mysql_data` volume, [`deploy/mysql/init/01-init-databases.sh`](deploy/mysql/init/01-init-databases.sh) reads `.env.mysql` and creates `upay_public_db`, `upay_tools_db`, `upay_web`, and `upay_tools`.
- **Upgrades & Restarts**: When `upay_mysql_data` already exists, MySQL **skips** `/docker-entrypoint-initdb.d/` automatically so live data is never overwritten. Apply schema updates explicitly via:
  ```bash
  docker compose exec tools python manage.py migrate
  docker compose exec public_website python manage.py migrate --database=default
  ```

---

## 3. Backups (MySQL Containers & `upay_tools_storage` Volume)

Store backups outside the Git repository (for example `/var/backups/upayservices/`, encrypted off-server retention):

```bash
mkdir -p /var/backups/upayservices && chmod 700 /var/backups/upayservices
STAMP=$(date +%F_%H%M%S)

# Read root password from .env.mysql without echoing it in bash history if scripted cleanly
docker compose exec -T mysql sh -c 'exec mysqldump -u root -p"$MYSQL_ROOT_PASSWORD" \
  --single-transaction --routines --triggers --set-gtid-purged=OFF upay_public_db' \
  | gzip > "/var/backups/upayservices/upay_public_db_${STAMP}.sql.gz"

docker compose exec -T mysql sh -c 'exec mysqldump -u root -p"$MYSQL_ROOT_PASSWORD" \
  --single-transaction --routines --triggers --set-gtid-purged=OFF upay_tools_db' \
  | gzip > "/var/backups/upayservices/upay_tools_db_${STAMP}.sql.gz"

# Back up uploaded HTML/ZIP tools in persistent Docker volume upay_tools_storage
docker run --rm \
  -v upay_tools_storage:/data:ro \
  -v /var/backups/upayservices:/backup \
  alpine:3.20 tar -czf "/backup/tools_storage_${STAMP}.tar.gz" -C /data .
```

---

## 4. Moving Existing MySQL Data to the Server (Outside GitHub)

Never push SQL dumps or sqlite files to GitHub or copy them into Docker build contexts. Transfer backups directly to the server over SSH/SCP:

1. **Export from your existing source database** (example using MySQL/MariaDB source):
   ```bash
   mysqldump -h <source-host> -u <source-user> -p \
     --single-transaction --routines --triggers --set-gtid-purged=OFF \
     upay_public_db | gzip > upay_public_db_migration.sql.gz
   ```
   *(Note: If your local preview ran on SQLite and has real records to move cleanly via Django fixtures, export selective non-test content or recreate cleanly via Admin Panel rather than mixing dev SQLite schemas into MySQL. Always exclude temporary `TEST ONLY` preview rows.)*
2. **Copy securely to the Ubuntu server outside the repository**:
   ```bash
   scp upay_public_db_migration.sql.gz <user>@<server>:/var/backups/upayservices/
   ```
3. **Start only `mysql` first (`docker compose up -d mysql`)** so databases and users exist, then restore into `upay_mysql`:
   ```bash
   gunzip -c /var/backups/upayservices/upay_public_db_migration.sql.gz \
     | docker compose exec -T mysql sh -c 'exec mysql -u root -p"$MYSQL_ROOT_PASSWORD" upay_public_db'
   ```
4. **Run pending migrations & deploy checks** before bringing up public traffic:
   ```bash
   docker compose up -d --build tools public_website admin_panel
   docker compose exec public_website python manage.py migrate --database=default
   docker compose exec tools python manage.py migrate
   ```

---

## 5. Restoring from Backups

```bash
# Restore upay_public_db
gunzip -c /var/backups/upayservices/upay_public_db_<STAMP>.sql.gz \
  | docker compose exec -T mysql sh -c 'exec mysql -u root -p"$MYSQL_ROOT_PASSWORD" upay_public_db'

# Restore upay_tools_db
gunzip -c /var/backups/upayservices/upay_tools_db_<STAMP>.sql.gz \
  | docker compose exec -T mysql sh -c 'exec mysql -u root -p"$MYSQL_ROOT_PASSWORD" upay_tools_db'

# Restore tools_storage volume
docker run --rm \
  -v upay_tools_storage:/data \
  -v /var/backups/upayservices:/backup:ro \
  alpine:3.20 tar -xzf "/backup/tools_storage_<STAMP>.tar.gz" -C /data
```
