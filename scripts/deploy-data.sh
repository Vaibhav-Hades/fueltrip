#!/usr/bin/env bash
# Copy the schema and the REAL pump data from the local development database to a hosted PostGIS database (Neon).
#
#   NEON_DATABASE_URL='postgresql://user:pass@host/db?sslmode=require' bash scripts/deploy-data.sh
#
# Run this in your own terminal: the connection string is a secret and must never be pasted into a chat,
# committed, or logged. It copies only reference + pump tables (no staging rows, no fixtures) and refuses to run
# against a database that already contains pumps.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
: "${NEON_DATABASE_URL:?Set NEON_DATABASE_URL to your Neon connection string (use the direct, non-pooled one)}"
PGBIN="$ROOT/.tools/pgsql/bin"; [ -x "$PGBIN/pg_dump.exe" ] || [ -x "$PGBIN/pg_dump" ] || PGBIN="$(dirname "$(command -v pg_dump)")"
export PGPASSWORD=fueltrip
LOCAL=(-h localhost -p 55432 -U fueltrip -d fueltrip_dev)
DUMP="$ROOT/infra/volumes/hosted-data.sql"
mkdir -p "$ROOT/infra/volumes"

echo "1/5 Checking the local data is real (no test fixtures)..."
FIX=$("$PGBIN/psql" "${LOCAL[@]}" -tAc "select (select count(*) from fuel_pumps where is_test_fixture) + (select count(*) from vehicle_brands where is_test_fixture) + (select count(*) from mileage_references where is_test_fixture) + (select count(*) from fuel_prices where is_test_fixture)")
[ "$FIX" = "0" ] || { echo "Refusing: $FIX test-fixture rows in the local database."; exit 1; }

echo "2/5 Creating the schema on the hosted database (Alembic)..."
( cd "$ROOT/services/api" && FUELTRIP_DATABASE_URL="$NEON_DATABASE_URL" uv run alembic upgrade head )

echo "3/5 Checking the hosted database is empty..."
N=$("$PGBIN/psql" "$NEON_DATABASE_URL" -tAc "select count(*) from fuel_pumps")
[ "$N" = "0" ] || { echo "Refusing: hosted fuel_pumps already has $N rows. Use a fresh database/branch."; exit 1; }

echo "4/5 Exporting reference data and pumps..."
"$PGBIN/pg_dump" "${LOCAL[@]}" --data-only --no-owner --no-privileges \
  -t data_sources -t fuel_brands -t data_import_runs -t fuel_pumps -t fuel_pump_source_links \
  -t vehicle_brands -t vehicle_models -t vehicle_variants -t mileage_references \
  -f "$DUMP"

echo "5/5 Loading into the hosted database (single transaction)..."
"$PGBIN/psql" "$NEON_DATABASE_URL" -v ON_ERROR_STOP=1 --single-transaction -q -f "$DUMP"
"$PGBIN/psql" "$NEON_DATABASE_URL" -tAc "analyze; select 'pumps loaded: '||count(*) from fuel_pumps; select 'database size: '||pg_size_pretty(pg_database_size(current_database()))"
echo "Done. (Local dump kept at infra/volumes/hosted-data.sql, git-ignored.)"
