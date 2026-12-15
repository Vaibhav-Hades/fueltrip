# FuelTrip: Architecture Proposal (v0.4, approved direction)

Status: **architecture direction approved. Milestones M0–M5 are authorised for staged development (§16).** No implementation code has been written yet. The detailed plan is in [`M0-M5-Execution-Plan.md`](M0-M5-Execution-Plan.md) and is awaiting go-ahead. Two decisions stay OPEN on purpose because they need evidence: D8 (hosting) and D16 (price source).
Scope: first release for Indian users. No login, no paid infrastructure initially, no AI/ML. Petrol motorcycles, scooters and cars.

Statements about provider free tiers, usage policies and licences marked **(verify)** come from background knowledge and were not re-checked for this document. They must be confirmed before we commit to a provider.

### Change log
| Version | Change |
|---|---|
| v0.1 | First audit and proposal |
| v0.2 | Applied reviewer decisions D2, D3, D4, D5 and D7, and additional decisions A1–A9. Added a decision register (§13), a Valhalla evaluation plan (§5.2), an infrastructure benchmark plan (§9.1), ODbL and provenance obligations (§8.2), Next.js static-export limits (§2.1) and the provider adapter contracts (§3.2). Prototype items marked "discard" are now "not reused, kept in `legacy/`". Placeholder prices and invented mileage are removed from the design. |
| v0.3 | Applied D6 (1–3 km corridor), D9 (English and Hindi, i18n design), D10 (working name, private repo), D12 (no third-party analytics, privacy-safe monitoring), D13 (mileage on the device only), D14 (mileage priority), D15 (Motorcycle and Scooter), D17 (quarantine and alerts, keep history). D8 and D16 stay OPEN pending evidence. Added i18n architecture (§2.2), monitoring (§8.4), anomaly handling (§6D), implementation dependencies (§14) and acceptance criteria (§15). Risks updated. |
| v0.4 | D18 modified: during a price review, show the previous verified price with its date and a "New price under review" warning; no stale price used for cost without the user's explicit choice; history kept. Recorded the staged authorisation of M0–M5 and its restrictions (§16). Updated price rules (§3.3, §6C, §6D), schema, milestones, dependencies and acceptance criteria (AC6a–AC6e, AC23–AC27). Added the local toolchain finding: Docker is not installed (R26). |

---

## 0. Current repository: findings

The folder `D:\Petrol Requirement Project` is **not a git repository**. It holds one working prototype, `Bunkly/`: a static HTML/CSS/JS app, about 630 lines of code plus data.

**Preservation (A5):** the prototype is **kept unchanged** as a reference. At M0 it moves, unmodified, to `legacy/bunkly/` in the new repository. Nothing in it is deleted. "Not reused" below means new code will not build on it, not that it is removed.

| Item in `Bunkly/` | What it is | Verdict |
|---|---|---|
| `app.js` (518 lines) | Location detection, geocoding fallback, routing fallback, pump-along-route maths, Leaflet map, live position on the route, vehicle comparison | **Logic migrated** to TypeScript, FastAPI and PostGIS. The code itself is not reused. |
| `index.html`, `style.css` | Mobile-first UI, teal/amber theme | **Design reference.** Rebuilt in Tailwind. |
| `vehicles.js` | About 100 mileage figures I entered from general knowledge, **no sources** | **Not reused.** It breaks "do not invent mileage". Kept in `legacy/` only, marked as unsourced. |
| `REAL_WORLD = 0.88` factor | An assumed adjustment | **Not reused** (an invented value). |
| `prices.json` | Placeholder prices I entered, **unverified** | **Not reused.** It must never be loaded by the new app. |
| `scripts/update-prices.mjs`, `daily-prices.yml` | Price updater with no source | **Not reused.** Redesigned in §6C. |
| `scripts/fetch-overture.py` | DuckDB export of Overture gas stations (50,612 rows, release 2026-11-18.0) | **Approach reused** in `pipelines/sources/overture.py`. It needs provenance fields added, and it must stop filling the placeholder name "Petrol pump". |
| `scripts/build-pumps.mjs` | OSM and Overture merge, 80 m de-duplication, 1° JSON tiles | **Approach reused** (80 m candidate rule) in the Python and PostGIS pipeline. |
| `data/pumps/`, `scripts/extra/overture.json` | Built outputs | **Not reused** (regenerated with provenance). |
| `weekly-pumps.yml` | Weekly rebuild | **Approach reused** in the new workflow. |

Defects in the prototype that the new design fixes:
1. The prototype downloaded OSM through public **Overpass**, which is rate-limited and not reproducible. Production uses Geofabrik `.osm.pbf` extracts.
2. Unnamed Overture records were labelled "Petrol pump". Production stores `name = NULL` and the UI shows "Unnamed fuel station".
3. The "off the route" figure is a **straight-line** offset. It will be labelled as such (D6).
4. The prototype showed prices that were placeholders I entered. Production shows only verified or user-entered prices (D4).

### Proposed repository layout (monorepo, git)
```
fueltrip/
├─ apps/web/                 Next.js (static export) + React + TS + Tailwind + Leaflet
│  ├─ src/app/               static routes: / (planner), /about, /privacy, /data-sources
│  ├─ src/features/          trip-planner, vehicle-picker, route-map, pump-list, fuel-summary
│  ├─ src/lib/api/           typed client generated from the backend OpenAPI schema
│  ├─ src/lib/platform/      geolocation, storage, network: web vs Capacitor implementations
│  ├─ src/lib/providers/     map-tile adapter (frontend side)
│  ├─ capacitor.config.ts
│  └─ android/               Capacitor Android project
├─ services/api/             FastAPI, deployed independently (own Dockerfile and CI)
│  ├─ app/api/v1/  app/schemas/  app/models/  app/services/
│  ├─ app/providers/         adapters: routing/, geocoding/, prices/ (one module per provider)
│  ├─ app/core/              config, logging, rate limiting, errors
│  ├─ alembic/  tests/  Dockerfile
├─ pipelines/                Python + DuckDB: stations, vehicles, prices
│  ├─ sources/  transform/  load/  tests/
├─ data/
│  ├─ vehicles/              curated, cited CSVs (reviewed through pull requests)
│  └─ reference/             brand aliases, region lookups, test route set
├─ benchmarks/               routing/geocoding resource and quality benchmarks (§5.2, §9.1)
├─ infra/                    docker-compose (postgis, api, valhalla, photon) for local dev
├─ docs/                     this proposal, ADRs, licence and provenance register
└─ legacy/bunkly/            prototype, frozen and unmodified
```

---

## 1. Technical architecture

```
 Android app (Capacitor WebView)            Web browser
   static bundle shipped in the APK           static bundle from a CDN
        └──────────────┬─────────────────────────┘
                       │ HTTPS JSON, versioned /v1, configured by NEXT_PUBLIC_API_BASE
                ┌──────▼─────────────────────────────┐
                │ FastAPI (stateless, separately     │
                │ deployed): geocode · route ·       │
                │ estimate · stations · prices ·     │
                │ vehicles                           │
                └──┬───────────────┬─────────────────┘
                   │               │  provider adapters (§3.2)
         ┌─────────▼────┐   ┌──────▼───────────────────────────────┐
         │ PostgreSQL + │   │ Geocoding: Photon / Nominatim / …     │
         │ PostGIS      │   │ Routing: Valhalla (candidate) / OSRM  │
         └──────▲───────┘   └──────────────────────────────────────┘
                │ GitHub Actions: Python + DuckDB pipelines
                │ (Overture, Geofabrik OSM, cited vehicle CSVs, price source)
 Map tiles: Leaflet → tile adapter → chosen tile provider (§5)
```

Principles:
- **Independent deployment (A4).** The backend is its own deployable unit with its own Dockerfile, CI and versioned OpenAPI contract. The frontend is static files and relies on no Next.js server feature. Either side can be released, scaled or rehosted alone.
- **The backend owns all driving maths.** Distance is always the router's driving distance, never a straight line.
- **Everything is replaceable (A6).** Every external provider is reached only through an adapter interface (§3.2).
- **Provenance on every record.** Each station, mileage figure and price records where it came from, when, and under which licence.
- **Honest states.** Prices: `verified` / `user_entered` / `unavailable`. Stations: `operating_status = unknown` unless a source says otherwise. Mileage: always labelled with its record type and source.
- **No login (A7).** No accounts, sessions or user identifiers. Any user preferences stay on the device.

## 2. Frontend architecture

- **Next.js App Router with `output: 'export'`**, so the build is a static bundle that Capacitor can package (A3).
- **State:** React state plus a small store for the trip form. TanStack Query for API calls (caching, retries, offline state).
- **Journey (bikes and cars, A8):** start (auto-detected, editable) → destination → **category: Motorcycle, Scooter or Car** (D15) → make → model → **exact variant** → **vehicle age** (context only, D2) → optional own mileage (kept on the device, D13) → optional fuel reserve (0/10/20%, D5) → optional own petrol price (only when no verified price exists, D4/D16).
- **Results:** base litres, reserve line, total to carry, cost or "expenditure unavailable", mileage basis with source, and an independent-test comparison line if available (D14). Stations along the route use a **1 km corridor by default**, which the user can widen to **3 km** (D6). Every station shows "**X km from route (straight-line)**" and "Y km along your route from start". The words "detour" and "driving distance to pump" are never used for the offset.
- **Map:** `react-leaflet`, loaded only on the client. Layers: route, start/end, station markers (clustered on long routes), live position. The tile source comes through the tile adapter.
- **API client:** generated from the backend OpenAPI schema (`openapi-typescript`).
- **Styling:** Tailwind with design tokens from the prototype. Large touch targets for low-end Android.
- **Languages:** English and Hindi in v1, with an architecture ready for more (§2.2, D9).
- **Platform layer:** `lib/platform/*` swaps between `@capacitor/*` plugins and browser APIs.
- **On-device storage only (D13):** last vehicle, the user's own mileage, own price, reserve choice, corridor choice and language are kept in `@capacitor/preferences` or `localStorage`. Own mileage and own price are sent to the API only as parameters of a single calculation. The API does not persist or log them. There is no upload or collection of individual mileage in v1.

### 2.1 Static export: unsupported Next.js features (A3)
These must **not** be used. A CI check (`next build` with `output: 'export'`) fails if any are introduced.

| Feature | Status in static export | What we do instead |
|---|---|---|
| Server Components that fetch per request / `dynamic = 'force-dynamic'` | Not supported | Fetch on the client from FastAPI |
| Route Handlers (`app/api/*`) with dynamic behaviour | Not supported | All APIs live in FastAPI |
| Server Actions | Not supported | Plain client `fetch` to FastAPI |
| Middleware | Not supported | None needed. Auth is not used. |
| ISR / `revalidate` / on-demand revalidation | Not supported | Data freshness comes from the API |
| `cookies()`, `headers()`, draft mode | Not supported | Not needed |
| Dynamic routes without `generateStaticParams` | Not supported | Use query strings or client state for trip pages |
| `next/image` default optimiser | Not supported | `images.unoptimized = true`, or pre-sized assets |
| `rewrites`, `redirects`, `headers` in `next.config` | Ignored in export | Configure at the static host if needed |
| Pages-router `i18n` routing config | Not supported | Client-side i18n library |

### 2.2 Internationalisation (D9)
- **Library:** an ICU MessageFormat library that works on the client in a static export (for example `next-intl` in client-only mode, or `react-intl`/FormatJS; final choice at M0). It must handle plurals and gender.
- **Locale handling:** no locale path segments that need middleware. The locale is chosen on the client: saved preference, then device or browser language, then English.
- **Message catalogues:** `apps/web/messages/{en,hi}.json`, with keys for all UI text. **No hard-coded strings** (a lint rule enforces this). English is the source catalogue, and CI fails if a key is missing in a shipped locale.
- **Formatting:** `Intl.NumberFormat('en-IN' | 'hi-IN')` for ₹ and km, using Indian digit grouping (lakh/crore) and `Intl.DateTimeFormat` for effective dates. Western or Devanagari digits are chosen per locale (decision at M0).
- **Fonts and layout:** Noto Sans plus Noto Sans Devanagari, bundled for offline use, plus font subsets for later scripts (Telugu, Tamil, Kannada, …). Layouts use flexible widths because Hindi strings are often longer. All Indian scripts in scope are left-to-right, but logical CSS properties are used anyway.
- **Data in several languages:** place names come from the geocoder (request the user's language and fall back to the default). Vehicle and brand names stay in their official form. Station names are shown as the source gives them.
- **Adding a language later** is only a new catalogue, a font subset and a review. No code changes.
- **Quality:** Hindi translations are reviewed by a native speaker before release. Machine translation is not shipped without review.
- **API:** user-facing messages from the API are error *codes* that the client translates, not English sentences.

Capacitor specifics: `trailingSlash: true` and relative asset paths so files resolve inside the WebView, plus client-side navigation only. Pages that need deep links are pre-rendered as static routes.

## 3. Backend architecture

FastAPI, Pydantic 2, SQLAlchemy 2 (async, `asyncpg`), Alembic, GeoAlchemy2.

### 3.1 API (v1)
| Method / path | Purpose |
|---|---|
| `GET /v1/geocode/search?q=&lat=&lon=` | Destination autocomplete (through the adapter, cached, rate-limited) |
| `GET /v1/geocode/reverse?lat=&lon=` | Name of the start location |
| `GET /v1/vehicles/makes?category=motorcycle\|scooter\|car` | Catalogue browsing (D15) |
| `GET /v1/vehicles/makes/{id}/models`, `/models/{id}/variants` | Catalogue browsing |
| `GET /v1/vehicles/variants/{id}/mileage` | All mileage records for a variant, grouped by type, each with its source |
| `POST /v1/trips/estimate` | Input: start, destination, variant_id, age_years, optional user_mileage_kmpl, reserve_pct (0/10/20), optional user_price_inr. Output: see §3.3 |
| `POST /v1/trips/stations` | Input: route reference, `corridor_m` (default 1000; allowed range set by configuration, initially 1000–3000, D6). Output per station: distance along the route from the start, **geographical (straight-line) distance from the route**, sources, status |
| `GET /v1/fuel-prices?lat=&lon=` | Verified price for the area with source and effective date, or `unavailable` |
| `GET /v1/meta/data-sources` | Dataset versions, freshness, licences and attribution text |
| `GET /healthz`, `/readyz` | Hosting checks |

### 3.2 Provider adapters (A6)
Each external dependency has an interface, at least one implementation, contract tests run against a recorded fixture set, and a choice made in configuration.

| Interface | Methods | Candidate implementations |
|---|---|---|
| `RoutingProvider` | `route(start, end, profile) → Route{geometry, distance_m, duration_s, warnings}` | `ValhallaProvider` (auto / motorcycle / motor_scooter), `OsrmProvider` (dev only) |
| `GeocodingProvider` | `search(q, bias) → [Place]`, `reverse(lat, lon) → Place` | `PhotonProvider`, `NominatimProvider` |
| `TileProvider` (frontend) | `url template, attribution, maxZoom` | OSM standard (dev only), Protomaps PMTiles, keyed tile services |
| `StationSource` (pipeline) | `extract(release) → staged rows with provenance` | `OvertureSource`, `GeofabrikOsmSource` |
| `MileageSource` (pipeline) | `load() → mileage records` | `CuratedCsvSource` |
| `FuelPriceSource` (pipeline) | `fetch(date) → [PriceRecord]` | none approved yet (D16) |

Rules: no provider-specific types outside an adapter. Timeouts, retries, circuit breaker and caching sit in the base adapter. Changing provider means configuration plus one adapter module.

### 3.3 Estimation rules (D2, D3, D4, D5)
- **Driving distance** comes only from `RoutingProvider`. If there is no route, the result is an error, never a straight line.
- **Mileage priority (D14):**
  1. **User-entered actual mileage**, if provided. Labelled "your mileage".
  2. Otherwise the **official claimed** figure for the exact variant (latest approved record). Labelled "official claimed" with source, source type, test conditions and verification date.
  3. **Independent test** figures are **never used as the base**. They are shown on a separate comparison line with their own provenance, for example "independent test: 32 km/l (publisher, date)".
  4. If no user figure and no approved official figure exist → **mileage unavailable**. No fuel quantity is calculated, and the user is invited to enter their own mileage.
  Every response carries the full provenance of each figure it used or displayed.
- **Base fuel:** `base_litres = driving_km ÷ base_mileage_kmpl`.
- **Reserve (D5):** `reserve_litres = base_litres × reserve_pct`, shown on a **separate line** labelled "optional safety reserve", with `total_to_carry = base + reserve`. Mileage is never modified, and the reserve is never presented as predicted consumption.
- **Base fuel only when a base mileage exists.** Otherwise fuel quantity and expenditure are both "unavailable".
- **Vehicle age (D2):** returned as context only, with the message "Actual mileage depends on maintenance, load, traffic and riding style. FuelTrip does not adjust for age." Age never changes the number. Using age only to suggest the matching model-year variant is a possible later feature and is **not** approved (noted under D2).
- **Price and expenditure (D4, D16, D18):** the API returns a `price_state` and never decides on its own to use a price that is under review.
  | `price_state` | When | What the user sees | Cost calculated? |
  |---|---|---|---|
  | `verified` | A verified price exists and no alert is open | Price with source name, URL and effective date. "Today's" only if the effective date is today (IST) | Yes, automatically |
  | `under_review` | The latest fetched price raised a ₹5 alert (D17) | The **previous verified price with its effective date** and a "**New price under review**" warning. It is never called today's or current | **No**, unless the user explicitly picks "use last-known price" (with a warning that it may be out of date) or enters their own price |
  | `user_entered` | The user typed a price | Cost labelled "based on the price you entered" | Yes |
  | `last_known_by_choice` | The user chose the last-known price during a review, or when the verified price is older than the staleness window | Cost labelled "based on last-known price from {date}; may be out of date" | Yes, only after the user chooses |
  | `unavailable` | No verified price, no user choice, no user price | Litres shown; **expenditure "unavailable"** | No |
  No placeholder or default price ever appears. Unverified prices are never served as a price.
- The response returns every basis used: `mileage_basis`, `mileage_source`, `price_status`, `price_source`, `effective_date` and `reserve_pct`, so the UI can explain each number.

## 4. Database architecture (PostgreSQL + PostGIS)

Geometries use `geometry(…, 4326)` with GIST indexes. Distance checks use `geography`.

```
fuel_station
  id uuid pk · name text null · brand text null · brand_normalised text null
  geom geometry(Point,4326) · address · district · state
  operating_status text default 'unknown'        -- never shown as open unless a source states it
  first_seen date · last_seen date · is_active_in_latest bool
  contains_odbl_data bool                         -- true if any contributing source is OSM (§8.2)
fuel_station_source   (provenance; many → one station)
  id · station_id fk · source ('overture'|'osm') · source_record_id · source_release
  upstream_datasets text[] · licence · attribution · raw jsonb · fetched_at

vehicle_make     (id, name)
vehicle_model    (id, make_id, name, category 'motorcycle'|'scooter'|'car', years_from, years_to)
                 -- routing profile by category: car→auto, motorcycle→motorcycle, scooter→motor_scooter (pending §5.2)
vehicle_variant  (id, model_id, name, fuel 'petrol', engine_cc, transmission, model_year_from, model_year_to)

mileage_record
  id · variant_id fk (exact variant, required)
  record_type   'official_claimed' | 'independent_test' | 'user_reported'      -- D3, kept separate
  kmpl numeric not null
  source_url text not null · source_type text not null      -- e.g. manufacturer_spec, brochure, homologation_certificate, magazine_road_test
  source_title text · publisher text
  test_conditions text null                                 -- methodology where available (e.g. test cycle, city/highway mix)
  verified_at date not null · verified_by text not null · review_status 'pending'|'approved'|'rejected'
  notes text
  CHECK (record_type <> 'user_reported' OR source_type = 'user_submission')

fuel_price
  id · region_type ('city'|'district'|'state') · region_code · fuel 'petrol'
  price_inr numeric · effective_date date · source_name · source_url · retrieved_at
  status 'verified' | 'unverified'                           -- only 'verified' reaches the API as a price
  ingest_run_id fk · superseded_by fk null                   -- append-only: rows are never updated in place or deleted (D17, D18)
  review_state 'none'|'under_review'|'confirmed'|'corrected' -- a new row is created when a reviewed price is confirmed; history is never overwritten
price_alert      (id, region_code, fuel, previous_price_id, new_price_id, delta_inr, raised_at,
                  status 'open'|'confirmed'|'corrected', reviewed_by, reviewed_at, notes)
import_quarantine (id, ingest_run_id, pipeline, reason, previous_count, staged_count, delta_pct,
                  staged_location, raised_at, status 'pending'|'released'|'rejected', reviewed_by, reviewed_at, notes)
fuel_station_history (station_id, changed_at, ingest_run_id, field, old_value, new_value)   -- D17: keep before/after

region           (code, name, type, state_code, geom MultiPolygon)
ingest_run       (id, pipeline, source_release, started_at, finished_at, status, counts jsonb, notes)
route_cache      (key_hash, profile, distance_m, duration_s, geom, created_at, expires_at)  -- rounded keys, short TTL
dataset_licence  (dataset, version, licence, attribution_text, obligations, review_status)  -- §8.2 register
```

Stations-along-route query (core):
```sql
WITH r AS (SELECT ST_SetSRID(ST_GeomFromGeoJSON(:route),4326) AS g, :driving_m AS len)
SELECT s.id, s.name, s.brand, s.operating_status,
       ST_LineLocatePoint(r.g, s.geom) * r.len        AS along_route_m,  -- scaled to the router's driving length
       ST_Distance(s.geom::geography, r.g::geography) AS offset_m        -- straight-line, labelled as such
FROM fuel_station s, r
WHERE s.is_active_in_latest AND ST_DWithin(s.geom::geography, r.g::geography, :buffer_m)
ORDER BY along_route_m;
```
Long routes are queried in segments. `:buffer_m` is the user's corridor (default 1000 m, expandable to 3000 m), checked against the configured maximum (D6). The offset is a **geographical distance from the route** and is never called a driving detour. Data volume is about 60k stations plus a few thousand vehicle rows, which is well under 100 MB.

## 5. External service dependencies

Legend: **Dev** = free for development · **Free-R** = free with usage restrictions · **Self** = self-hostable · **Paid@Scale** = likely paid at production scale. Public demo servers are **never** assumed to support production traffic.

| Service | Use | Dev | Free-R | Self | Paid@Scale | Notes |
|---|---|---|---|---|---|---|
| OSM tile server | Map tiles | ✔ | ✔ strict tile policy (verify) | – | – | Development only. Attribution required. |
| Protomaps PMTiles (India) on object storage | Map tiles | ✔ | ✔ | ✔ | storage/egress (verify) | Production candidate. |
| Keyed tile services (MapTiler, Stadia, …) | Map tiles | ✔ | ✔ capped free keys (verify) | – | ✔ | Check commercial terms. |
| Photon public | Geocoding | ✔ | ✔ fair use, no SLA (verify) | ✔ | – | Self-host resources are benchmarked in §9.1. |
| Nominatim public | Reverse geocoding fallback | ✔ | ✔ 1 req/s, no autocomplete (verify) | ✔ (heavy) | – | Never for keystroke search. |
| Valhalla | Routing (candidate) | ✔ self-run | public demo instances fair use only (verify) | ✔ | hosted variants paid | Profiles `auto`, `motorcycle`, `motor_scooter`. **Motorcycle costing is documented as beta.** §5.2 evaluation. |
| OSRM demo / FOSSGIS | Routing (dev only) | ✔ | ✔ fair use, car profile (verify) | ✔ | – | Development and comparison baseline only. |
| Overpass API | – | – | – | – | – | **Not used** (prototype only). |
| Geofabrik downloads | OSM India extract | ✔ | ✔ fair use | mirror | – | ODbL data (§8.2). |
| Overture Maps | Stations | ✔ | ✔ open data | processed locally | – | Licence per theme and per upstream source (verify per release). |
| Fuel price source | Prices | ? | ? | – | ? | **D16 OPEN.** |
| Mileage sources | Cited figures | ✔ (manual) | depends on publisher terms | – | – | Facts entered by hand with citations; no bulk copying of publisher content (§8.3). |
| GitHub / Actions | Code, CI, schedules | ✔ | ✔ free quota (verify) | self-hosted runners | ✔ beyond the quota | Public-repo schedules pause after 60 days of inactivity (verify). |
| API / DB / web hosting | Runtime | ✔ local | Render / Cloud Run / Neon / Supabase / Cloudflare Pages free tiers (verify) | ✔ VM | ✔ | **D8 OPEN**, after the benchmarks in §9.1. |
| Google Play Console | Distribution | – | – | – | one-time registration fee (about USD 25, verify) | The only known unavoidable cost. |
| Capacitor | Android shell | ✔ OSS | – | – | – | |

### 5.2 Valhalla evaluation plan (D7)
Goal: decide whether Valhalla is fit for production for India. Nothing is committed until this passes.

1. **Build:** Valhalla tiles from the Geofabrik India extract on a local machine or a temporary VM. Record peak RAM, disk, build time and tile size (this feeds §9.1).
2. **Profiles:** `auto` (cars), `motorcycle` (motorcycles, **beta per Valhalla docs**) and `motor_scooter` (scooters). Compare with OSRM `car` as a baseline.
3. **Test route set** (`data/reference/test_routes.csv`, about 40 origin–destination pairs):
   - city centres: Hyderabad, Bengaluru, Delhi, Mumbai, Chennai, Kolkata
   - national highways, ghat and hill roads (Western Ghats, North-East), rural roads
   - **access restrictions:** expressways where two-wheelers are reported to be banned, to be confirmed for each case (for example the Mumbai–Pune Expressway and the Bengaluru–Mysuru Expressway main carriageway, verify current status), one-ways, toll roads, ferries
4. **Metrics for each pair and profile:** route found (yes/no), driving distance and duration, whether restricted roads are avoided for bike profiles, a manual quality review against official or local knowledge, p50/p95 response time, and error rate.
5. **OSM data quality check:** count of roads with `motorroad`, `motorcycle=*` and `access=*` tags along the test routes. Missing tags mean Valhalla cannot know about a ban.
6. **Exit criteria (to be agreed):** for example at least 95% of routes found, zero bike routes through confirmed two-wheeler bans, p95 under 1.5 s on the target hardware. If these fail, the options are `auto` for all vehicles with a visible "route not checked for two-wheeler restrictions" warning, or another engine.

## 6. Data ingestion architecture

Pipelines are Python + DuckDB, run by GitHub Actions (manual and scheduled), and are idempotent. Each run logs an `ingest_run` row.

```
Extract → Stage (parquet) → Normalise → Validate → De-duplicate → Load (PostGIS upsert) → Report
```

**A. Fuel stations (weekly)**
1. **Overture:** India bounding box, `country = 'IN'`, gas-station category. Keep id, names, brand, confidence, operating_status, **all upstream sources and licences**, and the release id.
2. **OSM:** Geofabrik `india-latest.osm.pbf` filtered with `osmium tags-filter` for `amenity=fuel`, then nodes and way centroids to parquet. Keep OSM id, version and timestamp.
3. **Normalise brands** with an alias table. Never fill in missing names; never infer opening status.
4. **Validate:** inside India's boundary, not null. If the total count changes by more than **15%** from the last published load, the run is **quarantined** (§6D) rather than loaded.
5. **De-duplicate:** candidates within 80 m, merged on brand/name rules. Every source row stays in `fuel_station_source`. Set `contains_odbl_data`.
6. **Load:** upsert. Field changes go to `fuel_station_history`. Stations missing from the latest release are flagged (`is_active_in_latest = false`), **never deleted** automatically.

**B. Vehicle catalogue and mileage (manual, reviewed)**
- Source of truth: `data/vehicles/variants.csv` and `data/vehicles/mileage.csv`, changed only through pull requests.
- **Target for v1 (D3):** about 50 petrol motorcycle and scooter models and about 50 petrol car models, at exact variant level.
- Every `mileage.csv` row must have: model, **exact variant**, `record_type`, `kmpl`, `source_url`, `source_type`, `test_conditions` (or "not stated"), `verified_at` and `verified_by`. CI rejects any row without these fields. Missing values stay missing.
- `official_claimed` and `independent_test` records are entered by people from cited public sources. `user_reported` records are **not collected in v1** (D13). The record type stays in the schema for possible later use, which would need a new decision with consent and moderation.
- The catalogue covers all three categories (Motorcycle, Scooter, Car, D15). The split of about 50 two-wheeler models between motorcycles and scooters is set at M3.

**C. Fuel prices (daily, only once D16 approves a source)**
- Until D16 closes, **no price pipeline runs**. The app uses user-entered prices or shows expenditure as "unavailable".
- Once approved: about 06:15 IST fetch, store the raw response, parse, validate (range, effective date equals the IST date). Each price is **appended**, never overwritten.
- Status `verified` only when the source is the approved one. All other prices are `unverified` and are never served as a price.
- A change of more than **₹5/litre** from the previous verified value raises a **verification alert** (§6D). The new value is kept and is not rejected automatically.
- If a run fails, the API returns the last verified price **with its effective date**. Past the staleness window the state is `unavailable`, but the last-known price is offered as an explicit user choice with a warning (D18). **No placeholder values are ever loaded.**

**D. Anomaly handling (D17)**
| Trigger | Action | What is preserved | Who resolves |
|---|---|---|---|
| Station count changes by more than 15% vs the last published load | **Import quarantine:** staged data kept, the live table untouched, `import_quarantine` row created, maintainers notified (GitHub issue) | Staged rows, previous counts, source release, run logs, timestamps | A maintainer reviews, then **releases** (load proceeds) or **rejects** (staged data archived, not deleted) |
| Price change of more than ₹5/litre vs the previous verified price | **Verification alert:** `price_alert` row plus a notification. The region's `price_state` becomes `under_review` (D18): the previous verified price is shown with its date and a "New price under review" warning, and it is not used for cost unless the user chooses it | Previous value and its full history, the new value, source URL, retrieved and effective timestamps | A maintainer marks it **confirmed** (a new verified price row is written; earlier rows are unchanged) or **corrected** (the corrected value becomes a new row, and the alerted value is kept with status `corrected`) |
| Individual record fails validation (outside India, bad coordinate, bad price format) | Row skipped and logged in the run report | The raw row in staging | Pipeline owner |

Rules: no automatic deletion of valid records. No automatic rejection of legitimate price changes. Every decision is recorded with reviewer and time.

## 7. Android deployment architecture

- **Capacitor** (current stable major, verify) wraps the static export (`webDir: out`). `androidScheme: 'https'`, so the WebView origin is `https://localhost`, which is added to the API CORS allow-list.
- **Plugins:** `@capacitor/geolocation`, `@capacitor/preferences`, `@capacitor/network`, `@capacitor/app`, `@capacitor/app-launcher` (navigation intents to a station), splash and status bar. No background location in v1. A native plugin is written only when the Capacitor plugin set cannot do a job.
- **Build:** Android Studio and Gradle, release AAB with Play App Signing, keystore kept outside the repo. Optional CI builds of debug APKs.
- **Configuration:** `NEXT_PUBLIC_API_BASE` set at build time, so the app depends only on the separately deployed API (A4).
- **Play requirements:** privacy policy URL, Data Safety form (location used for routing and geocoding and shared with the chosen providers; not stored by us), target the required API level (verify), closed testing rules for new accounts (verify), and a name and trademark check for "FuelTrip".

## 8. Security, privacy and licensing

### 8.1 Security and privacy
- **Personal data:** location (start, destination, live position) and IP address. No accounts (A7). Age, own mileage and own price are sent only as calculation inputs and are not stored on the server.
- **Minimisation:** no raw trip coordinates are stored. Route-cache keys use rounded, hashed coordinates with a short TTL. Logs contain no coordinates. Rate-limit keys use hashed IPs with a rotating salt.
- **Third-party disclosure:** the geocoding, routing and tile providers receive coordinates or the map area viewed. The privacy policy names them. Self-hosting reduces this.
- **India DPDP Act 2023:** notice and consent before requesting location, plus a purpose statement. **Legal review before launch.** I can describe the requirements but cannot give legal advice.
- **Hardening:** Pydantic validation (coordinates inside India's bounding box, length limits), per-IP rate limits, size limits, timeouts, CORS allow-list, HTTPS only, secrets in environment variables, dependency scanning, no stack traces in responses. Abuse controls for a no-login app: burst limits now, with Turnstile or Play Integrity as later options.

### 8.2 OpenStreetMap ODbL obligations and dataset provenance (A2)
**Flag: a licensing review by qualified counsel is required before any commercial launch.** The summary below is for planning only and is not legal advice. (verify all)

| Dataset | Licence | Obligations we plan for | Where provenance is kept |
|---|---|---|---|
| OpenStreetMap (Geofabrik extract) | ODbL 1.0 | **Attribution:** "© OpenStreetMap contributors" with a link to the copyright page, in the app and on maps. **Share-alike:** if we publicly use a *derivative database* (for example our merged station table containing OSM data), we must offer that database, or a way to recreate it, under ODbL. **Produced works** (maps, lists shown to users) need attribution and notice but are not themselves ODbL. Do not apply technical restrictions that block those rights. | `fuel_station_source` (source = osm, OSM id, version), `fuel_station.contains_odbl_data`, `dataset_licence` |
| Overture Maps places | CDLA-Permissive-2.0 for the theme (verify). Individual records may come from upstream sources with their own terms, including OSM. | Attribution. Records that derive from OSM are handled as ODbL. | `upstream_datasets`, `licence` on each source row |
| Valhalla tiles / routes | Built from OSM, so ODbL considerations apply to the routing data | Attribution in the app | `dataset_licence` |
| Map tiles | Depends on the provider | The provider's attribution string in Leaflet | Tile adapter configuration |
| Mileage records | Factual figures from cited publishers | Cite the source; do not copy large parts of publisher content | `mileage_record.source_url`, `publisher` |
| Fuel prices | Depends on the D16 source | Its terms of use | `fuel_price.source_url` |

Design measures: keep OSM-derived and non-OSM rows distinguishable, so the share-alike scope can be identified. Publish a "Data sources and licences" screen generated from `dataset_licence`. Store every dataset version per ingest run, so any derivative database can be reproduced.

**Repository visibility (D10):** the GitHub repository stays **private** during development. Before any public release of the repository, review: (1) licences of all bundled data and code, (2) secrets and credentials, including git history, scanned with a tool such as gitleaks, (3) data files that must not be republished, and (4) ODbL notices. Note that ODbL share-alike depends on *public use of a derivative database*, not on repository visibility, so a private repository does not remove those obligations once the app is public.

### 8.3 Content and terms
No scraping of sites whose terms forbid it (oil-company locators, price aggregators, motoring publications). Use only sources with a clear licence or permission.

### 8.4 Operational monitoring without analytics (D12)
- **No third-party analytics** in v1. No behavioural tracking, advertising IDs or session replay. No analytics SDK in the web bundle or the APK.
- **Allowed:** monitoring of errors, performance and availability.
  - Server: structured logs, request counts, latency percentiles, error rates and upstream provider health, kept as **aggregates**.
  - Uptime checks on `/healthz`.
  - Client crash or error reports, only if the tool supports scrubbing and is reviewed against the rules below. Tool choice is part of D8.
- **Never logged or sent:** precise coordinates, place search text, route geometry, start/destination pairs, user mileage, user price, or anything that lets trips be linked to a person or device over time.
- **Allowed fields:** endpoint, status code, latency, provider name, coarse error class, app version, OS version, and at most a coarse region (state) if needed for capacity planning.
- **Enforcement:** a logging filter strips `lat`, `lon`, `q`, `route` and similar keys. Tests assert that sample requests leave no coordinates in logs. Log retention is short (proposal: 14 days).

## 9. Free infrastructure strategy

**Phase 1 (development):** Docker Compose locally (PostGIS, API, Valhalla and Photon for India, if the machine allows). Public servers only at low, identified volume for comparison.

**Phase 2 (closed beta):** a static web host, a free API host (cold starts accepted), a free PostGIS tier. Routing and geocoding are decided by the §9.1 results. Public demo servers are not relied on for beta traffic.

**Phase 3 (launch):** a self-hosted or paid routing and geocoding stack sized from §9.1. **Oracle Always Free is not assumed (A1).** It is one candidate to benchmark, alongside other VMs. If no free option meets the measured needs, routing and geocoding become the first paid line item, and that decision comes back to you.

### 9.1 Resource benchmark plan (A1)
| Component | Measure | Method |
|---|---|---|
| Valhalla India (`auto` + `motorcycle` + `motor_scooter`) | Tile build peak RAM, build time, disk; runtime RAM; p50/p95 latency at 1, 5 and 20 requests/s | Build from the Geofabrik India extract; replay the test route set with a load tool (k6/Locust) |
| Photon India | Index size, import time and RAM, runtime RAM, autocomplete p95 | Country extract or a self-built index; replay about 200 common Indian place queries |
| PostgreSQL/PostGIS | Stations query p95 for 150 km, 600 km and 1,500 km routes at **1 km and 3 km corridors**; DB size; RAM; connections under load | Real station table; EXPLAIN ANALYZE; load test |
| FastAPI | Cold start per candidate host; RAM per worker; p95 latency for the full estimate + stations flow; maximum sustainable concurrent requests before p95 exceeds target | k6/Locust at 1, 10, 50 and 100 concurrent users |
| Bandwidth | Bytes per trip (API response, route geometry, station list, map tiles per session); monthly egress at 1k, 10k and 100k trips | Measure real sessions; compare with free-tier egress limits |
| Whole stack on a candidate VM (for example Oracle Always Free ARM, among others) | Does everything fit with headroom (CPU, RAM, disk, bandwidth) under concurrent load? | Run all components together for 24 h at target load |

**Free-tier policy verification:** for each candidate host, record the current published limits (compute, RAM, storage, egress, sleep/cold-start rules, commercial-use terms, account requirements), with a link and date checked.

The output is a sizing table plus a policy table, then a hosting recommendation. **D8 closes only on that evidence.**

## 10. Development milestones (exit criteria, no dates)

| # | Milestone | Exit criteria |
|---|---|---|
| M0 | Approval and set-up | v0.4 approved (done); local Docker stack running; **private** git repo; prototype moved unmodified to `legacy/bunkly/`; monorepo skeleton; CI (lint, tests, static-export check, i18n key check, secret scan); licence register started |
| M1 | Evaluations | Valhalla evaluation (§5.2) and resource and free-tier benchmarks (§9.1) reported; **D7 confirmed; D8 closed with evidence** |
| M2 | Data foundations | PostGIS schema and Alembic baseline; station pipeline with provenance, history and **quarantine**; ingest report |
| M3 | Vehicle catalogue | CSV schema, CI checks and review process; about 50 two-wheeler (motorcycle + scooter) and about 50 car petrol models; every figure cited with its record type |
| M4 | Core API | Adapters with contract tests; geocode, route (profile by category), estimate (mileage priority, reserve, price states), stations (1–3 km corridor); monitoring without personal data |
| M5 | Web app (English + Hindi) | Full journey for motorcycle, scooter and car; static-export CI check; Hindi reviewed by a native speaker; honest copy for status, prices, mileage and distance-from-route |
| M6 | Prices | **If D16 is closed:** source integrated with validation and alerts. **If still open:** launch with user-entered price or "expenditure unavailable" |
| M7 | Android | Capacitor build, geolocation, navigation intent, closed testing track |
| M8 | Hardening and launch | Trademark and domain checks done (D10); licensing review completed; privacy policy; Data Safety; production hosting per D8; production release |

## 11. Technical risks

| ID | Risk | Mitigation |
|---|---|---|
| R1 | Public routing, geocoding and tile servers throttle or ban us | Adapters, caching, self-hosting based on benchmarks |
| R2 | Sourced mileage is missing for many variants | Cited curated set; user mileage; show "unavailable" rather than a guess |
| R3 | No verified free price source | Price states per D4; "expenditure unavailable" |
| R4 | Valhalla motorcycle/scooter costing is beta; OSM access tags may be missing in India | §5.2 evaluation for each category (motorcycle and scooter tested separately); warning text; fallback plan |
| R5 | Free infrastructure cannot run the India routing and geocoding stack | §9.1 benchmarks; paid fallback goes back to you |
| R6 | Users may read the straight-line offset as the driving distance to the pump (for example across a divider, river or highway without a U-turn) | Label it as "km from route (straight-line)" everywhere and never use "detour". Routed detour would need a separate decision |
| R7 | Station data incomplete (about 60k vs an estimated 100k nationwide) and may be stale or closed | Coverage notice; never claim "no pumps exist"; status unknown; option to widen the corridor to 3 km |
| R8 | ODbL share-alike scope for the merged station database | §8.2 measures; legal review before commercial launch |
| R9 | Free tiers change; cold starts | Provider-neutral design; health checks |
| R10 | Static export limits on Next.js | §2.1 rules and CI check |
| R11 | Play Console new-account testing requirements | Recruit testers early |
| R12 | DPDP Act compliance | Consent flow; legal review |
| R13 | Publisher or operator terms of use for mileage and prices | Manual citation; no scraping without permission |
| R14 | Geocoding quality for Indian place names | Confirm on the map; allow a dropped pin |
| R15 | Very long routes are slow | Segmented queries; simplified display geometry |
| R16 | Users may read the optional reserve as predicted consumption | Separate line and explicit label (D5) |
| R17 | A 3 km corridor gives slower queries and crowded lists in cities | Benchmark at 3 km (§9.1); cluster markers; cap results per segment with "show more" |
| R18 | Hindi translation quality, and longer strings breaking layouts | Native-speaker review; flexible layouts; pseudo-localisation test |
| R19 | Quarantines delay station freshness and depend on a maintainer being available | Notification through GitHub issues; the previous published data keeps serving; documented review steps |
| R20 | Unconfirmed price alerts could leave the displayed price out of date | Effective date always shown; alert review target time; D18 decides display during review |
| R21 | The FuelTrip name or domain may be taken or conflict with a trademark | Checks before public branding (D10); keep the name in configuration and catalogues so renaming is cheap |
| R22 | Private-repository CI minutes may not cover weekly OSM and Overture processing (verify quotas) | Measure pipeline minutes at M2; run heavy jobs on a benchmark VM or locally if needed |
| R23 | **No verified price source is found (D16 stays open)** | The product still works: user-entered price or "expenditure unavailable"; keep looking for official sources |
| R24 | **Benchmarks show the free tier cannot host routing and geocoding (D8)** | Comes back to you as a cost decision before launch; public demo servers are not used as the fallback in production |
| R25 | A mileage figure is shown for the wrong variant, or with an expired source | Exact-variant key; review status; re-verification date; mileage shown with its source |
| R26 | **Docker is not installed locally**, and 15.7 GB RAM may not fit an India Valhalla build plus Photon at the same time | Owner installs Docker Desktop + WSL 2 at M0. M1 runs components one at a time, then measures peak usage; a regional extract (for example South India) is the fallback for evaluation only |
| R27 | M3 needs people to research and review about 100 models' official figures from primary sources | Start M3 early in parallel; CSV template and review checklist; each row records `verified_by` |

## 12. Additional architectural decisions (from review)

| ID | Decision | Where applied |
|---|---|---|
| A1 | Do not assume Oracle Always Free can run the India routing and geocoding stack; benchmark first | §9, §9.1, D8 |
| A2 | Document ODbL obligations and dataset provenance; flag licensing review before commercial launch | §8.2, schema provenance fields |
| A3 | Keep the static Next.js export compatible with Capacitor; document unsupported features | §2, §2.1 |
| A4 | Backend independently deployable; frontend has no local server-side Next.js dependency | §1, §3, §7 |
| A5 | Preserve the prototype as a reference; do not delete it | §0, M0 |
| A6 | Every external provider replaceable through an adapter | §3.2 |
| A7 | Keep no-login | §1, §8.1 |
| A8 | Keep both bikes and cars in the first product | §2, §6B |
| A9 | No implementation until the D decisions are explicitly resolved | Header, M0, §14 gate (D8 and D16 stay open on evidence; proposed gate needs your approval) |

## 13. Decision register

Status key: **APPROVED** = accepted as proposed · **MODIFIED** = accepted with your changes · **OPEN** = not yet decided.
D8 and D16 stay **OPEN by design** until evidence exists. §14 shows which work each one blocks. **Totals: APPROVED 5 · MODIFIED 11 · OPEN 2 (D8, D16).**

| ID | Decision | Status | Resolution |
|---|---|---|---|
| D1 | Frontend framework under Capacitor | **APPROVED** | Next.js static export (A3, A4) |
| D2 | Vehicle age | **MODIFIED** | Input kept; never adjusts mileage; shown as context with a maintenance and conditions note. Age-based variant suggestion not approved |
| D3 | Mileage data and scope | **MODIFIED** | About 50 two-wheeler + about 50 car petrol models; exact variant, source URL, source type, test conditions, verification date; official / independent / user figures kept separate; nothing invented |
| D4 | Petrol prices | **MODIFIED** | Verified price with source and date → otherwise optional user price (labelled) → otherwise "expenditure unavailable"; no placeholders; unverified never called live |
| D5 | Fuel reserve | **MODIFIED** | Base estimate plus optional 0/10/20% reserve, calculated and shown separately; mileage never modified |
| D6 | Station corridor | **MODIFIED** | Default 1 km on either side; user can widen to 3 km; labelled "distance from route (straight-line)"; never called a driving detour; radius configurable |
| D7 | Routing engine | **MODIFIED** | Investigate Valhalla `auto` / `motorcycle` (beta) / `motor_scooter`; commit only after §5.2 |
| D8 | Hosting | **OPEN (evidence)** | Benchmark FastAPI, PostGIS, Valhalla, Photon (RAM, disk, bandwidth, concurrency) and verify free-tier policies (§9.1). Decide on measured needs. Oracle not assumed |
| D9 | Languages | **MODIFIED** | English and Hindi in v1; ICU i18n architecture so Telugu, Tamil, Kannada and others are added as catalogues only (§2.2) |
| D10 | Name and repository | **MODIFIED** | "FuelTrip" is the working name; trademark and domain checks before public branding; private GitHub repo during development; licence, secret and content review before any public release |
| D11 | Fuel types | **APPROVED** | Petrol only in v1 (brief §4) |
| D12 | Analytics | **APPROVED** | No third-party analytics; privacy-safe monitoring of errors, performance and availability only; never log precise locations or trip histories (§8.4) |
| D13 | User mileage | **APPROVED** | Stored on the device only; not uploaded or collected in v1 |
| D14 | Mileage priority | **MODIFIED** | 1) user mileage → 2) official claimed → 3) independent test shown separately for comparison → 4) "mileage unavailable"; full provenance kept |
| D15 | Vehicle categories | **APPROVED** | Motorcycle / Scooter / Car, each with its own catalogue and routing profile |
| D16 | Price source | **OPEN (evidence)** | No unverified provider approved. Keep investigating official and commercially usable sources. Until then: user price or "unavailable"; never placeholders |
| D17 | Anomaly detection | **MODIFIED** | More than 15% station count change → import quarantine and manual review. More than ₹5/litre price change → verification alert. No automatic deletion or rejection. Previous and new values, sources and timestamps kept (§6D) |
| D18 | Price during verification | **MODIFIED** | Keep the previous verified price and its full history. During an alert, show the previous value with its effective date and a "New price under review" warning, never called today's or current. Do not use it for cost automatically. The user may explicitly choose the last-known price (with a warning) or enter their own; otherwise "expenditure unavailable". A confirmed new price is written as a new entry; nothing is overwritten (§3.3, §6D) |

## 14. Implementation dependencies

| Work item | Depends on | Blocked by an OPEN decision? |
|---|---|---|
| M0 repo set-up, CI, legacy move | Approval of v0.3 | No |
| M1 Valhalla evaluation and benchmarks | Local machine or temporary VM; India extract | No. It **produces** the evidence for D7 and D8 |
| M2 station pipeline, PostGIS schema | D17 rules (approved) | No. Runs locally or on a temporary DB until D8 |
| M3 vehicle catalogue | D3, D14, D15 (approved) | No. Needs people for research and review |
| M4 API | D4–D7, D12–D15 | Partly: the routing adapter defaults to the dev provider until D7 is confirmed. Hosting is not needed |
| M5 web app (English + Hindi) | D6, D9, D12, D13 | No. Needs a native Hindi reviewer |
| M6 verified prices | **D16** (D18 approved) | **Yes.** Without D16 the app ships with user price or "unavailable". The D18 states are built and tested in M4/M5 with test fixtures only, never with real unverified prices |
| M7 Android build and closed testing | D10 (working name), a reachable API | Needs a **deployed API**, so it is partly blocked by **D8**. A temporary development deployment can be used for internal testing only |
| M8 production launch | **D8**, trademark checks, licensing review, privacy review | **Yes** |

**Gate (approved in v0.4):** M0–M5 proceed on local Docker infrastructure while D8 and D16 gather evidence. Production hosting, verified prices, public deployment and Play production submission stay blocked until D8 and D16 close and are separately authorised.

**Local prerequisite found (R26):** Docker is not installed on the development machine (checked 2026-12-15: no `docker` command, no Docker Desktop). M0 cannot complete the local stack until Docker Desktop with WSL 2 (or an equivalent container runtime) is installed by the machine owner. Machine: 15.7 GB RAM, 12 logical CPUs, about 175 GB free on D:. This may be too little for an India-wide Valhalla tile build together with Photon; M1 measures it.

## 15. Acceptance criteria (release v1)

**Trip estimate**
- AC1: the driving distance always comes from the routing provider for the selected category (car→`auto`, motorcycle→`motorcycle`, scooter→`motor_scooter`, subject to §5.2). A missing route gives an error, never a straight line.
- AC2: base mileage follows D14 exactly. Each displayed figure shows its record type, source, source type, test conditions (or "not stated") and verification date.
- AC3: with no user mileage and no approved official figure, the app shows "mileage unavailable" and no litres or cost.
- AC4: reserve 0/10/20% appears as a separate line plus a total. It never changes the mileage shown.
- AC5: vehicle age is collected and shown as context. Changing age **never changes any number**.

**Prices**
- AC6: a verified price shows its source and effective date. "Live" or "today's" appears only when the effective date is today (IST).
- AC7: with no verified price, the user can enter a price, and the cost is labelled "based on the price you entered".
- AC8: with neither, litres are shown and expenditure reads "unavailable". No default or placeholder price exists anywhere in code or data (enforced by a test and a code search in CI).
- AC6a: while a price alert is open, the previous verified price is shown with its effective date and a "New price under review" warning. It is never labelled today's or current.
- AC6b: while a price alert is open, no cost is calculated unless the user explicitly chooses "use last-known price" (a warning is shown) or enters their own price.
- AC6c: confirming or correcting an alert writes a **new** price row. Earlier rows and the alerted value stay unchanged and queryable.
- AC6d: past the staleness window, the last-known price is offered only as an explicit user choice with its date.
- AC6e: every `price_state` (`verified`, `under_review`, `user_entered`, `last_known_by_choice`, `unavailable`) has automated tests using **fixture data marked as test-only**, never real unverified prices.

**Stations**
- AC9: the default corridor is 1 km and can be widened to 3 km. The maximum is configuration, not code.
- AC10: every station shows distance along the route from the start, plus "X km from route (straight-line)". The words "detour" and "driving distance" never describe the offset (copy review and a string test).
- AC11: every station shows "status unknown, confirm before relying on it" unless a source gives a status.
- AC12: the data-sources screen lists every dataset, version, licence and attribution, including the OSM ODbL notice.

**Data pipelines**
- AC13: a station import whose count changes by more than 15% goes to quarantine, the live table is unchanged, and an issue is created.
- AC14: a verified price change of more than ₹5/litre raises an alert and keeps the previous and new values, sources and timestamps. Nothing is deleted or rejected automatically.
- AC15: every mileage row without the required provenance fields fails CI.

**Platform, privacy and quality**
- AC16: the web build runs as a static export with no Next.js server features. The same bundle runs in Capacitor on Android.
- AC17: the backend deploys and runs on its own, and the frontend depends only on `NEXT_PUBLIC_API_BASE`.
- AC18: each provider can be swapped by configuration plus one adapter module, with contract tests passing for each adapter.
- AC19: no login anywhere. User mileage, own price and preferences stay on the device and are not stored or logged on the server.
- AC20: no third-party analytics SDK in the web bundle or APK. Logs contain no coordinates, search text, route geometry or trip history (automated log test).
- AC21: the full journey works in English and Hindi, with no missing keys. Hindi is reviewed by a native speaker.
- AC22: the repository stays private. The secret scan is clean before any visibility change.

**Staged-development restrictions (v0.4 authorisation)**
- AC23: all M0–M5 services run on local Docker. No production hosting is provisioned or assumed.
- AC24: no mileage figure or petrol price is added without provenance. Test fixtures live under `tests/fixtures/`, carry `"fixture": true`, and cannot be loaded into a non-test database (loader guard plus CI check).
- AC25: no station is shown or stored as verified-operational. `operating_status` stays `unknown` unless a source states otherwise, and the UI never says "open".
- AC26: no public deployment and no Google Play production submission during M0–M5.
- AC27: `legacy/bunkly/` matches the prototype as it was (checksum manifest recorded at M0).

## 16. Staged development authorisation (recorded)

| Item | Record |
|---|---|
| Date | 2026-12-15 |
| Authorised by | Product owner (project reviewer) |
| Basis | Architecture Proposal v0.3, with the final D18 modification applied in v0.4 |
| Authorised scope | **M0** repository and project set-up · **M1** technical evaluations and benchmarks · **M2** data pipelines and database foundation · **M3** vehicle catalogue and mileage references · **M4** FastAPI backend and calculation engine · **M5** Next.js web app in English and Hindi |
| Conditions | Local Docker infrastructure only. No assumption of free production hosting until D8 is resolved. No invented mileage or prices. No unverified pump records presented as verified operational stations. No public production deployment. No Google Play production submission. Preserve the prototype under `legacy/bunkly/`. D8 and D16 stay OPEN until evidence exists |
| Not authorised | M6 verified prices integration with a real source (needs D16), M7 Android distribution beyond local builds, M8 launch, any paid service |
| Process | The exact execution plan was shown before any code ([`M0-M5-Execution-Plan.md`](M0-M5-Execution-Plan.md)). Implementation proceeds one milestone at a time, with a review at each milestone's exit criteria |
