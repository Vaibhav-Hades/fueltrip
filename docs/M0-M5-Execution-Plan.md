# FuelTrip: M0–M5 Execution Plan (for go-ahead)

Companion to [Architecture Proposal v0.4](FuelTrip-Architecture-Proposal.md). Authorised scope: M0–M5 on local infrastructure only (§16 of the proposal).
Status: **plan only. No implementation code has been written.**

Items marked **(verify)** are tool, image or version details from background knowledge. Each is confirmed at the start of the task that uses it.

---

## 1. Prerequisites and owner actions

| # | Item | Status (checked 2026-12-15) | Needed for | Who |
|---|---|---|---|---|
| P1 | Git | ✔ 2.55 | M0 | – |
| P2 | Node.js and pnpm | ✔ Node 24.18, pnpm 11.15 | M0, M5 | – |
| P3 | Python | ✔ 3.13.15 (the containers will pin 3.12, verify) | M0–M4 | – |
| P4 | Java | ✔ 21 (Photon runs on the JVM) | M1 | – |
| P5 | GitHub CLI | ✔ 2.104 | M0 (private remote) | – |
| P6 | **Docker Desktop + WSL 2** (or an equivalent runtime) | ✘ **not installed** | M0 exit, M1–M4 | **You.** It needs administrator rights and acceptance of Docker's licence terms (Docker Desktop is free only for some kinds of use, verify for your situation) |
| P7 | Python tool `uv` (lock files, fast installs) | ✘ not installed | M0 | Me, via `pip install uv`, if you agree. Otherwise `pip` + `venv` |
| P8 | `osmium-tool` | ✘ not installed | M2 | Runs inside a Docker container. No local install |
| P9 | **Private GitHub repository** | not created | M0 (remote and CI) | Me, using `gh repo create --private`, **only after your explicit yes**. Your `gh` login is used |
| P10 | Native Hindi reviewer | – | M5 exit | You |
| P11 | People to research and verify mileage figures | – | M3 | You or your team (I can prepare drafts with citations, but a person must verify them) |

Machine: 15.7 GB RAM, 12 logical CPUs, about 175 GB free on D:. This is enough for PostGIS, the API and the web app. India-wide Valhalla and Photon are measured in M1 and may need to run one at a time.

## 2. Repository structure (exact)

The **existing project folder becomes the repository root**. The prototype moves, unchanged, to `legacy/bunkly/`. The architecture docs stay in `docs/`.

```
D:\Petrol Requirement Project\              ← git repo root (private remote: fueltrip)
├─ .gitattributes                            LF line endings; binary/large-file rules
├─ .gitignore                                node_modules, .venv, .next, out, *.pbf, data caches, .env
├─ .editorconfig
├─ README.md                                 what FuelTrip is, how to run it locally, data rules
├─ CONTRIBUTING.md                           no-invention data rules, provenance checklist, review flow
├─ .github/
│  ├─ workflows/ci.yml                       lint + test + build (web, api, pipelines) + checks
│  ├─ workflows/secret-scan.yml              gitleaks on push and PR
│  └─ PULL_REQUEST_TEMPLATE.md               includes the data-provenance checklist
├─ apps/
│  └─ web/                                   Next.js App Router, TS, Tailwind, Leaflet (M5)
│     ├─ next.config.ts                      output:'export', trailingSlash, images.unoptimized
│     ├─ src/app/                            layout, page (planner), about, privacy, data-sources
│     ├─ src/features/                       trip-planner, vehicle-picker, route-map, station-list, fuel-summary
│     ├─ src/lib/{api,platform,providers,format}/
│     ├─ messages/{en,hi}.json               i18n catalogues
│     ├─ tests/                              unit (Vitest) + e2e (Playwright)
│     └─ package.json
├─ services/
│  └─ api/                                   FastAPI (M4)
│     ├─ app/{main.py,api/v1,schemas,models,services,providers,core}/
│     ├─ alembic/ + alembic.ini
│     ├─ tests/{unit,contract,integration,fixtures}/
│     ├─ Dockerfile
│     └─ pyproject.toml (+ uv.lock)
├─ pipelines/                                Python + DuckDB (M2, M3)
│  ├─ fueltrip_pipelines/{sources,transform,load,cli.py}
│  ├─ tests/{unit,fixtures}/
│  ├─ Dockerfile                             includes osmium-tool
│  └─ pyproject.toml (+ uv.lock)
├─ data/
│  ├─ vehicles/{makes,models,variants,mileage}.csv + SCHEMA.md      (M3; real, cited data only)
│  └─ reference/{brand_aliases.csv,test_routes.csv,regions/}        (M1, M2)
├─ benchmarks/                               M1 scripts, k6/Locust files, results/*.md
├─ infra/
│  ├─ docker-compose.yml                     postgis, api, pipelines (profile), valhalla + photon (profile "geo")
│  ├─ .env.example                           no secrets, safe defaults
│  └─ volumes/  (git-ignored)                database data, OSM extracts, routing tiles
├─ docs/
│  ├─ FuelTrip-Architecture-Proposal.md
│  ├─ M0-M5-Execution-Plan.md
│  ├─ adr/0001-monorepo-and-static-export.md … (one per major decision)
│  ├─ licences.md                            dataset licence and provenance register
│  └─ runbooks/{import-quarantine,price-alert}.md
└─ legacy/
   └─ bunkly/                                prototype, byte-for-byte; CHECKSUMS.sha256 alongside
```

Tooling choices:
- **Workspaces:** pnpm for the web app; `uv` (or pip/venv) per Python project.
- **Python quality:** ruff (lint and format), mypy (strict on `app/` and `fueltrip_pipelines/`), pytest with coverage.
- **TypeScript quality:** ESLint, Prettier, `tsc --noEmit`, Vitest, Playwright.
- **API contract:** FastAPI writes `openapi.json`, and `openapi-typescript` generates `apps/web/src/lib/api/schema.d.ts`. CI fails if the generated file is out of date.

## 3. First milestone: M0, repository and project set-up (detailed)

Each task is one commit (or a small group). I stop for your review at the end of M0.

| Task | What happens | Done when |
|---|---|---|
| T0.1 | `git init` at the project root; add `.gitattributes`, `.gitignore`, `.editorconfig` | `git status` is clean after the first commit |
| T0.3 | Root `README.md`, `CONTRIBUTING.md` (data rules: no invented mileage or prices, provenance fields, fixtures only in tests), PR template with a provenance checklist | Files exist and are reviewed |
| T0.4 | `docs/licences.md` (OSM ODbL, Overture, Valhalla data, tiles; marked "review before commercial launch"), plus ADR-0001 (monorepo and static export) and ADR-0002 (provider adapters) | Files exist |
| T0.5 | **API skeleton:** `services/api` with FastAPI, a `pydantic-settings` config, `/healthz`, a privacy log filter stub, ruff/mypy/pytest set up, a Dockerfile, and an empty Alembic baseline (no tables yet; tables come in M2) | `pytest` passes; `ruff` and `mypy` are clean; the image builds |
| T0.6 | **Pipelines skeleton:** `pipelines/` package with a CLI entry (`fueltrip-pipelines --help`), ruff/mypy/pytest, and a fixture guard (`"fixture": true` data refuses to load into a non-test database) with a test | Tests pass, including the fixture-guard test |
| T0.7 | **Web skeleton:** `apps/web` Next.js (TS, Tailwind, App Router) with `output:'export'`, `trailingSlash:true` and `images.unoptimized`; one placeholder page whose text comes from `messages/en.json` and `messages/hi.json` and has a language switch. No product data. | `pnpm build` creates `out/`; Vitest passes; the page shows both languages |
| T0.8 | **Local infrastructure:** `infra/docker-compose.yml` with PostGIS (pinned image tag, verify) and the API. Profiles `pipelines` and `geo` (Valhalla, Photon) are defined but not started. `.env.example` | **Needs P6 (Docker).** `docker compose up` gives a healthy PostGIS (with the `postgis` extension enabled) and API `/healthz` returning 200 |
| T0.9 | **CI** (`.github/workflows/ci.yml`): API, pipelines and web jobs (lint, type-check, test, build); static-export check; i18n missing-key check; **"no placeholder price" check** (a search for price literals outside `tests/fixtures`); OpenAPI type-drift check (activated in M4); gitleaks secret scan | CI is green locally (with `act`, or by running the steps directly) and on GitHub once the remote exists |
| T0.10 | **Private GitHub remote:** only after your explicit yes (P9). `gh repo create fueltrip --private`, then push `main`. Set up branch protection if your plan includes it for private repos (verify) | The remote exists, is private, and CI runs |

**M0 exit criteria:**
- All of T0.1–T0.9 are done, plus T0.10 if approved.
- AC27 (prototype checksums) passes.
- The local stack is healthy.
- CI is green.
- No product data is committed (no vehicles, prices or stations yet).

**M0 will not contain:** any mileage figure, any price, any station record, any production hosting configuration, or any Play Store configuration.

## 4. M1–M5 plan

### M1: technical evaluations and benchmarks (produces evidence for D7 and D8)
| Task | Content |
|---|---|
| T1.1 | Download the Geofabrik India extract into `infra/volumes/osm/` and record its size, date and checksum |
| T1.2 | Build Valhalla tiles (Docker image, verify name and tag). Record peak RAM, build time and disk use. If 15.7 GB is not enough, retry with a regional extract and document that |
| T1.3 | Write `data/reference/test_routes.csv` (about 40 pairs: cities, highways, ghats, North-East, expressways reported to ban two-wheelers, each restriction to be confirmed from an official notice before it is used as a pass/fail case) |
| T1.4 | Run `auto` / `motorcycle` / `motor_scooter`, plus OSRM `car` as a baseline. Record found rate, distance, duration, restriction avoidance and latency. Do a manual quality review |
| T1.5 | Photon India: find out whether a country-level index is available (verify) or must be built. Measure index size, RAM and query latency for about 200 Indian place queries |
| T1.6 | Load tests for PostGIS (corridor queries at 1 and 3 km on a temporary station table built from open data) and an API stub, at 1, 10, 50 and 100 concurrent users. Measure bytes per trip |
| T1.7 | **Free-tier policy table:** current published limits for each candidate host, with link and date checked |
| T1.8 | `benchmarks/results/M1-report.md` with a recommendation for D7, and **evidence only** for D8 (you decide D8) |

**Exit:** the report is reviewed. D7 is confirmed or changed. D8 has its evidence but stays OPEN until you decide.

### M2: data pipelines and database foundation
| Task | Content |
|---|---|
| T2.1 | Alembic migration 0001: `region`, `ingest_run`, `import_quarantine`, `dataset_licence`, `fuel_station`, `fuel_station_source`, `fuel_station_history`, with GIST indexes |
| T2.2 | `OvertureSource`: DuckDB extract for India gas stations with **full provenance** (id, upstream sources, licences, confidence, operating_status, release). Missing names are left empty |
| T2.3 | `GeofabrikOsmSource`: `osmium tags-filter amenity=fuel`, then nodes and way centroids with id, version and timestamp |
| T2.4 | Normalise (brand aliases), validate (India boundary), de-duplicate (80 m plus brand rules), set `contains_odbl_data` |
| T2.5 | Loader with **15% quarantine** (AC13), history rows, no automatic deletion; quarantine runbook |
| T2.6 | Migrations 0002 for prices: append-only `fuel_price` with `review_state`, and `price_alert` (D17/D18). **No price data is loaded.** The ₹5 alert logic is tested with fixtures only (AC6e) |
| T2.7 | Region boundaries for the price lookup (an openly licensed source, recorded in the licence register) |
| T2.8 | GitHub Actions workflow for a manual or weekly station refresh (local run first; runner minutes measured, R22) |

**Exit:** the local DB holds stations with provenance. A deliberately large count change triggers quarantine in a test. Pipeline tests pass.

### M3: vehicle catalogue and mileage references
| Task | Content |
|---|---|
| T3.1 | Migration 0003: `vehicle_make`, `vehicle_model` (category motorcycle/scooter/car), `vehicle_variant`, `mileage_record` (record_type, source_url, source_type, test_conditions, verified_at, verified_by, review_status) |
| T3.2 | `data/vehicles/SCHEMA.md` and CSV templates. A CI validator rejects rows with missing provenance (AC15) |
| T3.3 | A shortlist of about 50 two-wheeler and about 50 car petrol models for your approval (selection basis to agree, for example best-selling models in public sales reports) |
| T3.4 | Data entry from **primary sources only**: manufacturer specifications, brochures, homologation documents. Independent tests are added as separate records. **Gaps stay empty.** Each row is verified by a named person |
| T3.5 | `CuratedCsvSource` loader plus tests; report of variants without any approved official figure (these show "mileage unavailable") |

**Exit:** the catalogue loads. Every mileage row passes provenance validation. The coverage report is reviewed. *Speed depends on P11.*

### M4: FastAPI backend and calculation engine
| Task | Content |
|---|---|
| T4.1 | Provider adapter base (timeouts, retries, circuit breaker, cache) plus `ValhallaProvider` (or `OsrmProvider` for dev), `PhotonProvider`, `NominatimProvider`, with contract tests on recorded fixtures (AC18) |
| T4.2 | Endpoints: geocode search/reverse, vehicles (makes/models/variants/mileage), `trips/estimate`, `trips/stations` (`corridor_m` 1000–3000 from configuration), `fuel-prices` (the five `price_state`s), `meta/data-sources`, health |
| T4.3 | Calculation engine: driving distance only from the router (AC1); mileage priority D14 (AC2, AC3); reserve on a separate line (AC4); age as context only (AC5); price states including D18 (AC6–AC8, AC6a–e) |
| T4.4 | Privacy: log filter that removes coordinates and search text, with an automated log test (AC20); rate limits; CORS (web dev origin plus `https://localhost`) |
| T4.5 | OpenAPI export plus TypeScript type generation; CI drift check |
| T4.6 | Integration tests against the local Docker stack |

**Exit:** all API acceptance criteria tests pass locally, and the OpenAPI schema is frozen as v1-beta.

### M5: Next.js web app in English and Hindi
| Task | Content |
|---|---|
| T5.1 | Design tokens (from the prototype's look) plus Tailwind components; Noto Sans and Noto Sans Devanagari bundled |
| T5.2 | Planner flow: start (geolocation with a consent notice), destination autocomplete with map confirmation, Motorcycle/Scooter/Car → make → model → variant → age → own mileage → reserve → own price (when needed) |
| T5.3 | Results: base litres, reserve line, total; mileage basis with provenance; independent-test comparison line; all price states (including "New price under review" and the explicit last-known choice) |
| T5.4 | Map and station list: 1 km default, 3 km toggle, "X km from route (straight-line)", "Y km along route", "status unknown", clustering |
| T5.5 | Data-sources and licences screen (AC12); privacy page draft (for legal review later) |
| T5.6 | i18n: full `en` and `hi` catalogues, missing-key CI check, pseudo-locale test, Indian number formatting |
| T5.7 | On-device storage for preferences, own mileage and own price (AC19); no analytics SDK (AC20) |
| T5.8 | Playwright end-to-end tests of the journey in both languages against the local stack; static-export check (AC16); a Capacitor sync smoke test (local Android build only, **no Play submission**) |

**Exit:** the web acceptance criteria pass locally, and Hindi is reviewed by a native speaker (P10).

## 5. How the work proceeds
- One milestone at a time, in order. M3 data research can run alongside M1/M2, because it is people's work.
- Small commits on feature branches, merged to `main` after CI passes. At each milestone's exit I report what passed, what failed and what is unverified, and wait for your review before starting the next milestone.
- I will **not**: install software that needs administrator rights or licence acceptance, create the GitHub repository without your yes, deploy anything publicly, submit to Google Play, use paid services, or add any mileage figure or price without provenance.
- Anything I cannot verify is reported as unverified, not presented as done.

## 6. Ready to start: what happens first
1. **Your actions:** install Docker Desktop with WSL 2 (P6). Say whether I may install `uv` (P7) and create the private GitHub repository (P9).
2. **My first steps** after your go-ahead: T0.1 → T0.2 (prototype preserved with checksums) → T0.3–T0.7, which don't need Docker. T0.8 waits for Docker.
