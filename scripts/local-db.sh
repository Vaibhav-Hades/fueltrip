#!/usr/bin/env bash
# Local PostgreSQL 17 + PostGIS 3.7 without Docker (Windows binaries in .tools/). Dev only.
#   scripts/local-db.sh start | stop | status | psql [db]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PG="$ROOT/.tools/pgsql/bin"
DATA="$ROOT/.tools/pgdata"
export PGPASSWORD=fueltrip
case "${1:-status}" in
  start)  "$PG/pg_ctl" -D "$DATA" -l "$ROOT/.tools/pg.log" start ;;
  stop)   "$PG/pg_ctl" -D "$DATA" stop ;;
  status) "$PG/pg_ctl" -D "$DATA" status ;;
  psql)   "$PG/psql" -h localhost -p 55432 -U fueltrip -d "${2:-fueltrip_dev}" ;;
  *) echo "usage: $0 start|stop|status|psql [db]"; exit 1 ;;
esac
