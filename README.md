# FuelTrip

Free fuel-trip planner for India: **how much petrol, how much money, and where are the petrol pumps on the way?**
No login. Motorcycles, scooters and petrol cars. Responsive web app + Android (Capacitor).

> Architecture and decisions: [`docs/FuelTrip-Architecture-Proposal.md`](docs/FuelTrip-Architecture-Proposal.md) (v0.4).
> Deploying (Vercel + Render + Neon): [`docs/deployment.md`](docs/deployment.md).
> What was built and verified: [`docs/implementation-report.md`](docs/implementation-report.md).

## Repository layout

```
apps/web/            Next.js 16 static export + React 19 + Tailwind 4 + Leaflet + use-intl (en, hi) + Capacitor 9
  android/           Capacitor Android project
services/api/        FastAPI modular monolith, SQLAlchemy 2, Alembic, PostGIS, provider adapters
pipelines/           Data pipelines (Geofabrik OSM via pyosmium, Overture via DuckDB, vehicles CSV, prices)
data/vehicles/       Production vehicle catalogue (real, cited data only — currently empty, see SCHEMA.md)
data/reference/      Brand aliases and other reference data
benchmarks/          Resource measurements (evidence for decision D8)
infra/               docker-compose (when Docker is available), local volumes (git-ignored)
scripts/             Local dev helpers (Postgres without Docker, Valhalla)
docs/                Architecture, licences, data-source evaluation, Android, runbooks, report
legacy/bunkly/       Original prototype, byte-for-byte (checksums in legacy/bunkly.CHECKSUMS.sha256)
```

## Prerequisites

Python 3.12+ with [uv](https://docs.astral.sh/uv/), Node 24 + pnpm, PostgreSQL 17 + PostGIS 3.x
(Docker **or** the no-Docker local binaries described below), Java 21 + Android SDK for the Android build.

## 1. Database

**Without Docker (Windows, what this repo was developed with):** PostgreSQL 17.7 + PostGIS 3.7 binaries are
unpacked under `.tools/` (git-ignored) and the cluster lives in `.tools/pgdata` on port 55432.

```bash
scripts/local-db.sh start
```

First-time set-up (already done on this machine): download the EDB PostgreSQL 17 Windows binaries zip and the
OSGeo `postgis-bundle-pg17` zip, unzip both into `.tools/pgsql`, then
`initdb -D .tools/pgdata -U fueltrip`, set `port = 55432`, create `fueltrip_dev` and `fueltrip_test`.

**With Docker:** `docker compose -f infra/docker-compose.yml up -d db`

Then apply migrations:

```bash
uv sync --all-packages
cd services/api && FUELTRIP_DATABASE_URL=postgresql+psycopg://fueltrip:fueltrip@localhost:55432/fueltrip_dev uv run alembic upgrade head
```

## 2. Data pipelines

```bash
# Real petrol pump listings from OpenStreetMap (Geofabrik extract; repeatable, checksummed)
uv run fueltrip-pipelines download-osm --region southern-zone         # or --region india (1.7 GB)
uv run fueltrip-pipelines ingest-osm --pbf infra/volumes/osm/southern-zone-latest.osm.pbf --scope southern-zone
# Optional second source (Overture Maps places, DuckDB over S3)
uv run fueltrip-pipelines ingest-overture --scope south --bbox 74,8,85,19.9
# Review anomalies (>15% count change => quarantine)
uv run fueltrip-pipelines quarantine list
uv run fueltrip-pipelines quarantine release <id> --reviewer "Your Name"
# Vehicle catalogue (validated: every mileage row needs full provenance)
uv run fueltrip-pipelines validate-vehicles && uv run fueltrip-pipelines load-vehicles
# Prices: no verified source is approved yet (D16) — this reports that and loads nothing
uv run fueltrip-pipelines ingest-prices
uv run fueltrip-pipelines report
```

`FUELTRIP_DATABASE_URL` selects the target database (default: `fueltrip_dev` on localhost:55432).

## 3. Routing (Valhalla, regional)

```bash
uv pip install pyvalhalla==3.9.3
scripts/valhalla.sh build southern-zone     # admins + tiles (measured: see benchmarks/)
scripts/valhalla.sh serve                    # http://localhost:8002
```

Set `FUELTRIP_ROUTING_PROVIDER=valhalla`. For quick development without local tiles use
`FUELTRIP_ROUTING_PROVIDER=osrm` (public demo server: development only, car profile only).

## 4. Backend

```bash
cp .env.example .env   # then adjust
uv run uvicorn fueltrip_api.main:app --reload --port 8000
# API docs: http://localhost:8000/api/docs
```

## 5. Frontend

```bash
cd apps/web
pnpm install
cp .env.example .env.local
pnpm dev                 # http://localhost:3000
pnpm build               # static export in apps/web/out
```

## 6. Tests

```bash
scripts/local-db.sh start
uv run pytest services/api/tests pipelines/tests -q      # unit + API + PostGIS integration (test DB is rebuilt)
cd apps/web
pnpm exec vitest run                                     # component + unit tests
pnpm exec playwright test                                # end-to-end: real backend + frontend, test fixtures
```

End-to-end tests use the `fueltrip_test` database seeded with **test-only fixtures** and fixture
routing/geocoding providers, so they need no public services. Fixtures are labelled "TEST FIXTURE" and
the API refuses to serve them unless `FUELTRIP_ALLOW_TEST_FIXTURES=true` (never allowed in production).

## 7. Android

See [`docs/android.md`](docs/android.md).

```bash
cd apps/web
NEXT_PUBLIC_API_BASE=http://10.0.2.2:8000 FUELTRIP_ANDROID_DEV=1 pnpm build && npx cap sync android
cd android && ./gradlew assembleDebug        # app/build/outputs/apk/debug/app-debug.apk
```

## Data rules (non-negotiable)

- Never invent mileage figures, petrol prices, station names or station status.
- Mileage is shown only with its source; independent tests are never used as the base figure.
- Prices are shown only when verified (with source and effective date) or entered by the user.
- A pump listing is not proof that a pump is open. Distances from the route are straight-line.
- Test fixtures never enter non-test databases.
