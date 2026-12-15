# Contributing to FuelTrip

## Data integrity rules

1. **No invented data.** Mileage, prices, station names, brands, opening status, engine capacity and model
   years must come from a cited source. If a source does not state a value, leave it empty.
2. **Mileage rows** (`data/vehicles/mileage.csv`) need: exact variant, `kmpl`, `category`
   (`official_claimed` | `independent_test` | `user_reported`), `source_url`, `source_organization`,
   `source_type`, `test_methodology` (or empty), and for `approved` rows a named `reviewer` and `verified_on`.
   A second person verifies the source before a row is approved.
3. **Prices** come only from a source approved under decision D16 (none yet). Never commit a price literal
   outside `services/api/tests/fixtures/` (CI checks this).
4. **Test fixtures** live only in `services/api/tests/fixtures/`, are named "TEST FIXTURE …", and are
   loaded only with `FUELTRIP_ALLOW_TEST_FIXTURES=true` into databases ending in `_dev` or `_test`.
5. **Imports are repeatable and auditable**: every run is recorded in `data_import_runs`; count changes over
   15% are quarantined for review; records are never deleted (marked inactive instead).

## Privacy rules

- Do not log coordinates, search text, route geometry, user mileage or user price (the logging filter scrubs
  them; add new sensitive keys to `fueltrip_api/core/logging.py`).
- No third-party analytics SDKs.
- Nothing about a user's trip is persisted on the server.

## Code

- Backend: `uv run ruff check services pipelines`, `uv run pytest`.
- Frontend: `pnpm exec tsc --noEmit`, `pnpm exec vitest run`, `pnpm exec playwright test`, `pnpm build`.
- User-facing text goes in `apps/web/src/messages/{en,hi}.json` (keys must match; a test enforces it).
- After changing API schemas: export OpenAPI and regenerate types (`apps/web/src/lib/api/schema.d.ts`):
  `uv run python -c "import json;from fueltrip_api.main import create_app;json.dump(create_app().openapi(),open('apps/web/src/lib/api/openapi.json','w'),indent=1)"`
  then `cd apps/web && npx openapi-typescript src/lib/api/openapi.json -o src/lib/api/schema.d.ts`.
- New external services must be added behind an adapter (`services/api/src/fueltrip_api/providers/`).

## Pull requests

Include: what changed, tests run (with results), and for data changes the provenance checklist above.
