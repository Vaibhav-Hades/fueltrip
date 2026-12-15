# Bunkly

No-login web app for India: enter start, destination, and bike/car. It shows litres and cost, then the petrol bunks along the route with their distance from the start.

## Run
```
python -m http.server 5178
```
Open http://localhost:5178. It is static (HTML/CSS/JS), with no build step and no API keys.

## Data sources (all free, each with fallbacks)
- Places: Photon, then Nominatim
- Route: OSRM, then routing.openstreetmap.de
- Pumps: pre-built tiles in `data/pumps/` (about 19.5k OpenStreetMap pumps for India, rebuilt weekly by `scripts/build-pumps.mjs`). Instant and independent of public servers. If the tiles fail to load, the app falls back to live Overpass mirrors (raced in parallel), then Photon.
- Sources merged by `build-pumps.mjs`: OpenStreetMap (about 19.5k) plus Overture Maps gas stations (about 50k, fetched by `scripts/fetch-overture.py`, confidence >= 0.4). Duplicates within 80 m are dropped, giving about 59.9k pumps. India has roughly 100k, so coverage is still partial.
- To add a source (Ola Maps, Google Places, a licensed dataset), write its rows as `{rows:[[lat,lon,name,brand,0],...]}` into `scripts/extra/<name>.json` and rerun the build.
- Public Overpass servers are unreliable and ban heavy users. For production, host your own Overpass or use Ola Maps or Google Places for pumps (add them in `fetchPumps()` in app.js).

## Fuel formula
real km/l = claimed km/l x 0.88 (vehicle age is not used); litres = route km / real km/l.
Vehicle mileages in `vehicles.js` are rounded typical values. Please review them.

## Android (Play Store) plan
1. `npm init -y; npm i @capacitor/core @capacitor/cli @capacitor/android`
2. Move these files into `www/`, then run `npx cap init Bunkly com.yourname.bunkly --web-dir www`
3. `npx cap add android; npx cap sync; npx cap open android`, then build the AAB in Android Studio.
4. Add `@capacitor/geolocation`, Play Store listing assets, and a privacy policy page.
5. Bundle Leaflet locally (it currently loads from unpkg) and add a service worker for offline use.
