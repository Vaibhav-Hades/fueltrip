#!/usr/bin/env bash
# Local Valhalla routing (pyvalhalla Windows/Linux binaries) on a REGIONAL extract. Dev only.
#   scripts/valhalla.sh build [region]   # default southern-zone; builds admins + tiles
#   scripts/valhalla.sh serve            # http://localhost:8002
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
V="$ROOT/infra/volumes/valhalla"
REGION="${2:-southern-zone}"
PBF="$ROOT/infra/volumes/osm/$REGION-latest.osm.pbf"
cd "$ROOT"
case "${1:-}" in
  build)
    mkdir -p "$V/tiles"
    [ -f "$V/valhalla.json" ] || uv run valhalla_build_config --mjolnir-tile-dir "$V/tiles" \
      --mjolnir-tile-extract "$V/tiles.tar" --mjolnir-admin "$V/admins.sqlite" \
      --mjolnir-timezone "$V/timezones.sqlite" --mjolnir-concurrency 6 \
      --service-limits-auto-max-distance 3000000 --service-limits-motorcycle-max-distance 3000000 \
      --service-limits-motor-scooter-max-distance 3000000 > "$V/valhalla.json"
    uv run valhalla_build_admins -c "$V/valhalla.json" "$PBF"
    uv run valhalla_build_tiles -c "$V/valhalla.json" "$PBF" ;;
  serve)
    uv run valhalla_service "$V/valhalla.json" 2 ;;
  *) echo "usage: $0 build [region] | serve"; exit 1 ;;
esac
