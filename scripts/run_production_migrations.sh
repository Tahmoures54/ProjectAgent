#!/usr/bin/env bash
set -euo pipefail

# Controlled, operator-invoked production Alembic upgrade.
# This script deliberately never prints DATABASE_URL or other credentials.

if [[ "${PMS_ENV:-}" != "production" ]]; then
  echo "ERROR: Set PMS_ENV=production explicitly before running this script." >&2
  exit 2
fi

database_url="${DATABASE_URL:-${POSTGRES_URL:-}}"
if [[ ! "$database_url" =~ ^postgres(ql)?:// ]]; then
  echo "ERROR: DATABASE_URL or POSTGRES_URL must point to PostgreSQL." >&2
  exit 2
fi

if [[ "${PMS_BACKUP_VERIFIED:-}" != "1" ]]; then
  echo "ERROR: Verify an off-host backup and set PMS_BACKUP_VERIFIED=1 before migrating." >&2
  exit 2
fi

export PMS_AUTO_CREATE_DB=0
export AUTO_DB_UPGRADE=0
export FLASK_APP="${FLASK_APP:-app}"

echo "== Project Agent production migration =="
echo "Environment: production"
echo "Database: PostgreSQL (credentials hidden)"
echo
echo "Migration heads:"
flask --app "$FLASK_APP" db heads
echo
echo "Applying Alembic migrations..."
flask --app "$FLASK_APP" db upgrade
echo
echo "Current database revision:"
flask --app "$FLASK_APP" db current
echo
echo "Migration command completed. Verify /health returns HTTP 200 with schema=ok."
