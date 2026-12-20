#!/bin/sh
# First-time MySQL initialization script for UPAY SERVICES.
# Mounted at /docker-entrypoint-initdb.d/01-init-databases.sh in compose.yaml.
# Official MySQL Docker entrypoint executes this ONLY when mysql_data is empty,
# so existing databases and data are never overwritten on container upgrades or restarts.
set -eu

: "${MYSQL_ROOT_PASSWORD:?MYSQL_ROOT_PASSWORD must be set}"
: "${DB_NAME:=upay_public_db}"
: "${DB_USER:=upay_web}"
: "${DB_PASSWORD:?DB_PASSWORD must be set}"
: "${TOOLS_DB_NAME:=upay_tools_db}"
: "${TOOLS_DB_USER:=upay_tools}"
: "${TOOLS_DB_PASSWORD:?TOOLS_DB_PASSWORD must be set}"

# Validate safe SQL identifier characters (letters, digits, underscores only)
validate_ident() {
    case "$1" in
        *[!a-zA-Z0-9_]*|"")
            echo "ERROR: Invalid SQL identifier '$1'" >&2
            exit 1
            ;;
    esac
}

validate_ident "$DB_NAME"
validate_ident "$DB_USER"
validate_ident "$TOOLS_DB_NAME"
validate_ident "$TOOLS_DB_USER"

escape_sql_str() {
    printf "%s" "$1" | sed "s/'/''/g"
}

DB_PASS_ESC=$(escape_sql_str "$DB_PASSWORD")
TOOLS_DB_PASS_ESC=$(escape_sql_str "$TOOLS_DB_PASSWORD")

mysql -u root -p"$MYSQL_ROOT_PASSWORD" <<EOSQL
CREATE DATABASE IF NOT EXISTS \`${DB_NAME}\`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS '${DB_USER}'@'%'
  IDENTIFIED BY '${DB_PASS_ESC}';

GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, DROP, REFERENCES, CREATE TEMPORARY TABLES, LOCK TABLES, EXECUTE
  ON \`${DB_NAME}\`.*
  TO '${DB_USER}'@'%';

CREATE DATABASE IF NOT EXISTS \`${TOOLS_DB_NAME}\`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS '${TOOLS_DB_USER}'@'%'
  IDENTIFIED BY '${TOOLS_DB_PASS_ESC}';

GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, DROP, REFERENCES, CREATE TEMPORARY TABLES, LOCK TABLES, EXECUTE
  ON \`${TOOLS_DB_NAME}\`.*
  TO '${TOOLS_DB_USER}'@'%';

FLUSH PRIVILEGES;
EOSQL
