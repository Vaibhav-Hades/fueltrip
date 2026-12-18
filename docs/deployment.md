# Deploying FuelTrip (beta): Vercel + Render + Neon

Three free services, each with one job:

| Part | Service | What it hosts |
|---|---|---|
| Website | **Vercel** | the static Next.js export in `apps/web` |
| API | **Render** (free web service) | FastAPI in `services/api` (`render.yaml`) |
| Database | **Neon** (free) | PostgreSQL + PostGIS with the pump data |

Routing and place search use public community servers (see "Limits"), so this is a **beta**, not a production
launch (decision D8 remains open for real traffic).

## Order of work

### 1. Neon (database)
1. Create a Neon project. Pick an AWS region close to India (for example Singapore; confirm the region list on the
   project screen). PostGIS is created by our migration.
2. Copy the **direct (non-pooled) connection string**.
3. In **your own terminal** (never paste the string into chat or commit it), from the repo root:
   ```powershell
   $env:NEON_DATABASE_URL = "postgresql://USER:PASSWORD@HOST/DB?sslmode=require"
   bash scripts/local-db.sh start
   bash scripts/deploy-data.sh
   ```
   This creates the schema (Alembic), copies the real pump data from your local database and prints the pump count and
   database size. It refuses to run against a database that already holds pumps, and refuses if any test fixture is
   present locally.

### 2. Render (API)
1. Render dashboard → **New → Blueprint** → connect the GitHub repo `Vaibhav-Hades/fueltrip`. Render reads `render.yaml`.
2. When asked, set the two secrets:
   - `FUELTRIP_DATABASE_URL` = the Neon connection string (Render stores it as a secret).
   - `FUELTRIP_CORS_ORIGINS` = your Vercel site URL, for example `https://fueltrip.vercel.app` (no trailing slash).
     Set it after step 3 if you do not know the URL yet, then redeploy.
3. Deploy. Check `https://<service>.onrender.com/api/v1/health`: expect `"environment":"production"`, `"database":"ok"`,
   `"test_fixtures_enabled":false`.
4. If the build fails on the Python version, change `PYTHON_VERSION` in `render.yaml` to a version Render lists.

### 3. Vercel (website)
1. Vercel → **Add New → Project** → import the GitHub repo.
2. **Root Directory: `apps/web`**. Framework: Next.js (detected). Output is a static export.
3. Environment variables (Production):
   - `NEXT_PUBLIC_API_BASE` = `https://<service>.onrender.com` (no trailing slash)
   - optional `NEXT_PUBLIC_TILE_URL` / `NEXT_PUBLIC_TILE_ATTRIBUTION` (see "Map tiles" below)
4. Deploy. Then put the final Vercel URL into Render's `FUELTRIP_CORS_ORIGINS` and redeploy the API.

### 4. Smoke test
Open the site → search a start and destination → enter your own mileage → calculate. You should see a road
distance, fuel quantity, "Expenditure unavailable" (no verified price yet) and pumps on the map.
The **first request after idle takes about a minute** (Render free instances sleep; Neon also scales to zero).

## Limits and terms (checked 2026-12-18; free tiers change, re-verify)

| Service | Limit that matters | Source |
|---|---|---|
| Vercel Hobby | **Non-commercial personal use only.** Commercial use needs Pro. | vercel.com/docs/limits/fair-use-guidelines |
| Render free web service | Sleeps after 15 min idle (about 1 min wake-up), 750 instance hours/month, ephemeral disk | render.com/docs/free |
| Neon free | About 1 GB storage per project, 100 CU-hours/month, scales to zero after 5 min, compute suspended at the limit (verify the current numbers) | neon.com docs/FAQ |
| Public Valhalla (`valhalla1.openstreetmap.de`) | About 1 request/second, volunteer-run, no availability guarantee, for light/dev use | FOSSGIS terms |
| Photon / Nominatim public | Fair use, no SLA; not for production volume | provider policies |
| OSM tile server | Heavy use is not allowed by the tile usage policy; attribution required | operations.osmfoundation.org/policies/tiles |

What this means:
- A free **beta** for friends and testers is fine. Launching to the public needs your own routing/geocoding/tile
  hosting, which is the open decision D8.
- The API spaces public Valhalla calls at least 1.1 s apart and falls back to OSRM (car profile only; two-wheeler
  restrictions are then not checked, and the app says so).
- If FuelTrip ever earns money, move the website off Vercel Hobby first.

## Map tiles
The default `tile.openstreetmap.org` is acceptable for a small beta only. Before wider use set
`NEXT_PUBLIC_TILE_URL` to a provider whose terms allow your use (for example one with a free key) and its
attribution in `NEXT_PUBLIC_TILE_ATTRIBUTION`.

## Updating
- Code: push to `main`; Vercel and Render redeploy automatically.
- Pump data: re-run the pipelines locally, then repeat `scripts/deploy-data.sh` against a fresh Neon branch/database
  and switch `FUELTRIP_DATABASE_URL`.

## Not done / still open
No custom domain, no monitoring or alerting, no verified petrol price source (users enter a price), the vehicle
catalogue is empty until sourced data exists, and the privacy policy is a draft for legal review.
