#!/bin/sh
# Generates non-secret /opt/admin_panel/app/config/runtime-config.js at container startup
# using public client-only environment variables (never backend secrets).
set -eu

exec_mode="${ADMIN_BUILD_MODE:-production}"
echo "[admin_panel] Generating runtime-config.js in '${exec_mode}' mode..."
python3 /opt/admin_panel/scripts/build_config.py --mode "$exec_mode"
