# FuelTrip: implementation report (2026-12-15)

All results below were produced by commands actually run in this session on the development machine
(Windows 11, 15.7 GB RAM, 12 logical CPUs, no Docker). Nothing is deployed publicly. Nothing was submitted to
Google Play. **D8 (hosting) and D16 (price source) remain OPEN.**

## 1. What was built

| Area | Location | Summary |
|---|---|---|
| Prototype preserved | `legacy/bunkly/` | Moved with `git mv`. **342 files, SHA-256 identical before and after** (`legacy/bunkly.CHECKSUMS.sha256`). Not modified. |
| Backend | `services/api/` | FastAPI modular monolith (Pydantic 2, SQLAlchemy 2, Alembic, GeoAlchemy2, psycopg 3), versioned `/api/v1`, OpenAPI at `/api/docs` |
| Database | `services/api/alembic/versions/0001_initial_schema.py` | PostgreSQL 17.7 + PostGIS 3.7: 15 tables, constraints, `geography(Point,4326)` with GIST index, **append-only trigger on `fuel_prices`**, **no-delete trigger on `fuel_pumps`** |
| Provider adapters | `services/api/src/fueltrip_api/providers/` | Routing: Valhalla (auto / motorcycle / motor_scooter), OSRM (development only), fixture (tests). Geocoding: Photon → Nominatim fallback, fixture. Prices: `FuelPriceSource` protocol + `NoVerifiedPriceSource` |
| Calculation engine | `services/api/src/fueltrip_api/services/` | Decimal fuel maths, mileage priority (D14), five price states (D4/D18), PostGIS near-route query (1–3 km corridor) |
| Pipelines | `pipelines/` | Geofabrik OSM (pyosmium), Overture (DuckDB), validate → normalise brands → non-fuel filter (Overture only) → de-duplicate (80 m) → stage → **15% quarantine** → apply with history, never delete → report. Vehicle CSV loader with provenance validation. Price ingestion with ₹5 alert and append-only resolution. Guarded test-fixture loader. CLI `fueltrip-pipelines` |
| Web app | `apps/web/` | Next.js 16.5 static export, React 19.3, Tailwind 4.3, Leaflet 1.9 (react-leaflet 5), use-intl (English + Hindi), IndexedDB storage. Pages: planner, results, recent trips, my vehicles, about (with data sources), privacy |
| Brand | `apps/web/public/brand/`, `apps/web/assets/` | Logo mark (SVG), favicon, PWA icons, Android adaptive icon and splash (generated) |
| Android | `apps/web/android/` | Capacitor 9: geolocation, splash, status bar, app, network plugins; foreground location permissions; debug-only cleartext config |
| Infra | `infra/`, `scripts/`, `.github/workflows/` | docker-compose + Dockerfiles (for machines with Docker), no-Docker local Postgres/Valhalla scripts, CI and weekly import workflows |
| Docs | `docs/` | This report, licences register, data-source evaluation, Android guide, runbooks, ADRs 0001–0003 |
| Benchmarks | `benchmarks/` | Valhalla build memory, routing evaluation, API load test (results in `benchmarks/results/`) |

## 2. API (v1)

`GET /api/v1/health` · `GET /api/v1/meta/data-sources` · `GET /api/v1/vehicles/brands` · `GET /api/v1/vehicles/models` ·
`GET /api/v1/vehicles/variants` · `GET /api/v1/vehicles/{id}/mileage` · `GET /api/v1/locations/search` ·
`GET /api/v1/locations/reverse` · `POST /api/v1/trips/route` · `POST /api/v1/fuel/estimate` · `GET /api/v1/fuel/prices` ·
`GET /api/v1/pumps/near-route`

- Errors are stable codes (`route_not_found`, `provider_unavailable`, `route_expired_or_unknown`, `rate_limited`, …), which the client translates.
- Per-IP sliding-window rate limit, keyed on a salted, daily-rotating hash. CORS allow-list.
- A privacy log filter scrubs coordinates, search text and other sensitive keys.
- There are no accounts and no trip history. Routes live only in a 30-minute in-memory store (ADR 0002).

## 3. Test results (executed)

| Suite | Command | Result |
|---|---|---|
| Backend unit + API + PostGIS integration | `uv run pytest services/api/tests -q` | **72 passed** |
| Pipelines | `uv run pytest pipelines/tests -q` | **30 passed** |
| Python lint | `uv run ruff check services pipelines` | **All checks passed** |
| Frontend unit/component | `pnpm test` (Vitest) | **22 passed** |
| Frontend types / lint | `pnpm typecheck`, `pnpm lint` | **clean** |
| End-to-end (real backend + frontend, PostGIS test DB, fixture providers, Pixel 7 viewport) | `pnpm test:e2e` (Playwright) | **8 passed** |
| Static export build | `pnpm build` | **7 routes exported** |
| Android debug / release builds | `./gradlew assembleDebug`, `./gradlew bundleRelease` | **BUILD SUCCESSFUL**: `app-debug.apk` 18.0 MB, unsigned `app-release.aab` 5.6 MB |

Covered scenarios:
- **Vehicles:** motorcycle, scooter and car journeys; user mileage over official claimed; independent test never used as the base; missing mileage; pending rows never served.
- **Reserve:** 0/10/20% shown on a separate line; vehicle age never changes any number.
- **Prices:** verified, under review (₹6 change), last known by user choice, stale, user-entered and missing. Alert resolution writes a new row and keeps history. The append-only and no-delete triggers hold.
- **Pumps:** default 1 km and 3 km corridors, corridor limits, an unknown name stays unknown, duplicate stations merged within a batch and across sources, no pumps found, and a quarantine over 15% that is then released.
- **Location and routing:** GPS granted, GPS denied, invalid destination, routing provider unavailable, geocoder unavailable.
- **App:** Hindi UI, no horizontal overflow on a phone, recent trips saved locally, privacy log scrubbing.

## 4. Real-data runs (development database `fueltrip_dev`)

| Run | Result |
|---|---|
| Geofabrik `southern-zone-latest.osm.pbf` (562 MB, MD5 verified) | 10,539 `amenity=fuel` objects → 775 near-duplicates merged → **9,764 pumps** in 54 s |
| Overture places release 2026-11-18.0, South India bounding box | 17,524 records, 180 rejected as non-fuel businesses (for example car-repair shops misfiled as gas stations), 4,337 linked to existing OSM stations (cross-source de-duplication) → **12,531 additional listings**. Count change on re-run −0.89% (no quarantine). 153 earlier listings were marked inactive and kept |
| Active pumps in dev DB | **22,295** (OSM 9,764 + Overture 12,531), 17,685 with a recognised brand, 0 fixtures |
| Vehicle catalogue / mileage / prices in dev DB | **0 / 0 / 0**: no sourced data has been added. Nothing was fabricated |

## 5. Benchmarks (evidence for D7 and D8)

**Valhalla build, South India** (pyvalhalla 3.9.3, same extract):
- Admins took 36 s.
- Tiles took **674 s**, with a **peak working set of about 5.3 GB** (`benchmarks/results/valhalla-build-memory.csv`).
- Tiles on disk: **1.4 GB**.
- An India-wide build was **not** attempted on this machine, as instructed.

**Routing evaluation** (`benchmarks/results/route-eval-2026-12-15.md`):
- `auto`, `motorcycle` and `motor_scooter` each found **12 of 12** routes.
- Warm p50 latency: 234–721 ms.
- `motorcycle` routes differ from `auto` exactly on the two routes with reported two-wheeler restrictions:
  - Gachibowli → airport via the Outer Ring Road: 33.5 vs 32.4 km
  - Bengaluru → Mysuru: 155.9 vs 143.7 km
  - This suggests OSM access tags are being applied. **It is not yet confirmed against official notices.**
- **Finding:** `motor_scooter` avoids major highways, for example Hyderabad → Warangal 178 km and 242 min vs 145 km and 118 min by car. That may not suit Indian 110–125 cc scooters. It needs a decision on profile tuning before D7 is final.

**API load, one uvicorn worker on this laptop** (`benchmarks/results/api-load-2026-12-15.md`):
- Pumps near a 148 km route at a 1 km corridor: **p50 147 ms** with one user; p50 2.0 s / p95 4.7 s at 50 concurrent users.
- At 3 km on a 358 km route: p50 0.49 s with one user; p50 7.3 s at 50 concurrent users.
- **0 errors** at up to 100 concurrent users.
- Estimates: p50 90–118 ms at 10 concurrent users.
- Responses: 56–179 KiB per pump list, 77 KiB route geometry.
- **Conclusion for D8:** production needs several API workers, connection pooling and possibly result caching or geometry simplification. Free tiers must be checked against these figures.

## 6. Android verification (emulator `FuelTrip_Test_API37`, x86_64, WHPX, software GPU)

| Check | Result |
|---|---|
| First installation and launch | ✔ App opens on the planner (screenshot `docs/screenshots/android-02-home.png`) |
| Location permission | ✔ Native Android dialog "Allow FuelTrip to access this device's location?" (`android-03-permission.png`). Granted "While using the app" |
| GPS fix | ⚠ The emulator only returned its stale default fix (California). The app correctly showed "outside India". A fresh fix could not be injected (`geo fix` accepted but not delivered). **Not verified with a real GPS** |
| Destination search, manual start | ✔ Photon suggestions in the WebView |
| Complete trip calculation | ✔ Secunderabad → Warangal, local Valhalla motorcycle, 148 km, 4.23 L (`android-05-results.png`) |
| Map rendering + pumps | ✔ Route, markers, 120 pumps within 1 km (`android-06-pumps.png`) |
| Backend failure | ✔ "Could not load the vehicle list", app keeps working (`android-07-offline.png`) |
| Application restart | ✔ Trip draft restored from IndexedDB |
| Release AAB | ✔ `./gradlew bundleRelease` → unsigned `app-release.aab` 5.6 MB with release config (https scheme, no cleartext). It was built against the deliberately invalid host `https://api.fueltrip.invalid` only to check the pipeline. Signing is not configured (`docs/android.md`). **No Play submission** |

Bugs found on the phone and fixed:
- dropdown stacking order
- Leaflet controls drawn over the header
- the sticky button sitting behind cards
- horizontal overflow from long pump names
- the map fitting its bounds before the container was sized
- WebView mixed content and cleartext blocking for dev builds (now debug-only config)

## 7. Definition of done

| # | Item | Status |
|---|---|---|
| 1 | Frontend starts | ✔ `pnpm dev` and the static export |
| 2 | Backend starts | ✔ uvicorn |
| 3 | Migrations work | ✔ `alembic upgrade head` on dev and test DBs |
| 4 | Vehicle selection works | ✔ With test fixtures (e2e). **The production catalogue is empty** until sourced data is added. The empty state and the own-mileage path work |
| 5 | Mileage follows source rules | ✔ Tested (D14) |
| 6 | Fuel calculation works | ✔ Decimal, tested |
| 7 | Price states work | ✔ All five tested. No verified source (D16) |
| 8 | Location detection works | ✔ Web (Playwright geolocation). Android permission flow ✔, fresh fix ⚠ (emulator limitation) |
| 9 | Destination search works | ✔ Photon (live) and fixture |
| 10 | Driving routes render | ✔ Local Valhalla, OSRM (dev), fixture |
| 11 | Pump discovery uses validated records | ✔ OSM + Overture with provenance, all `listed_unverified` |
| 12 | Both corridor widths | ✔ 1 km and 3 km |
| 13 | Hindi and English | ✔ (Hindi needs native-speaker review) |
| 14 | Critical tests pass | ✔ 132 automated tests + 8 e2e |
| 15 | No placeholder production prices | ✔ 0 price rows; CI check for price literals |
| 16 | No fabricated production mileage | ✔ 0 mileage rows; CI provenance validation |
| 17 | Works without authentication | ✔ |
| 18 | Android project builds | ✔ Debug APK (18.0 MB) and unsigned release AAB (5.6 MB) |

## 8. Known limitations

- **Vehicle catalogue:** no real vehicles or mileage yet. People need to research and verify about 100 models (`data/vehicles/catalogue_targets.csv`, `SCHEMA.md`).
- **Prices:** no verified source (D16). Users can enter a price, or expenditure shows as unavailable.
- **Pump coverage:** OSM + Overture for South India only in the dev DB. Coverage is partial, and listings are not proof that a pump is open. The non-fuel name filter is a heuristic, so some misclassified Overture places may remain.
- **Routing:** the local Valhalla covers South India only. Motorcycle costing is beta. `motor_scooter` behaviour needs a profile decision. Two-wheeler restrictions depend on OSM tags.
- **Public dev services:** Photon, Nominatim, OSRM and OSM tiles are used at low volume and are not for production.
- **Route store:** in-memory, so a single instance only. A shared cache is needed for horizontal scaling.
- **Translation and legal review:** Hindi needs native-speaker review. The privacy policy is a draft for legal review (DPDP Act). OSM ODbL obligations need licensing review before commercial launch.
- **App ID:** `in.fueltrip.app` is a placeholder (D10 trademark and domain checks pending).

## 9. Remaining external dependencies and production blockers

1. D8 hosting: choose hosts using §5, and verify free-tier policies.
2. D16 verified price source with acceptable terms.
3. Production geocoding and tiles: self-hosted Photon, PMTiles or a contracted provider.
4. India-wide Valhalla on a machine with enough memory (South India peaked at about 5.3 GB). Settle the scooter profile (D7).
5. Sourced vehicle catalogue with named reviewers.
6. Legal: privacy and DPDP, ODbL share-alike, trademark.
7. Android release: HTTPS API, upload key, Play Console account and testing track.
8. Private GitHub remote (not created; it needs your approval and login).
