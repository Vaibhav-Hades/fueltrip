// Builds static petrol-pump tiles for all of India from OpenStreetMap.
//   node scripts/build-pumps.mjs            (downloads from Overpass, needs a proper User-Agent)
//   node scripts/build-pumps.mjs raw.json   (uses an already-downloaded Overpass JSON)
// Output: data/pumps/<lat>_<lon>.json (1 degree tiles) + data/pumps/index.json
// Tile row format: [lat, lon, name, brand, flags]  (flags: 1 = open 24 hours)
import { readFile, writeFile, mkdir, rm } from "node:fs/promises";

const OUT = new URL("../data/pumps/", import.meta.url);
const Q = '[out:json][timeout:250];area["ISO3166-1"="IN"][admin_level=2]->.a;(node["amenity"="fuel"](area.a);way["amenity"="fuel"](area.a););out center tags qt;';
const MIRRORS = ["https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter", "https://overpass.kumi.systems/api/interpreter"];

let data;
if (process.argv[2]) data = JSON.parse(await readFile(process.argv[2], "utf8"));
else {
  for (const m of MIRRORS) {
    try {
      const r = await fetch(m, { method: "POST", headers: { "User-Agent": "BunklyDataBuild/0.1 (petrol pump tiles)", "Content-Type": "application/x-www-form-urlencoded" }, body: "data=" + encodeURIComponent(Q) });
      if (r.ok) { data = await r.json(); if (data.elements) break; }
    } catch (e) { console.error(m, e.message); }
  }
}
if (!data || !data.elements || data.elements.length < 5000) { console.error("Download failed or too small; keeping old tiles."); process.exit(1); }

// 1) OpenStreetMap rows
const rows = [];
for (const e of data.elements) {
  const lat = e.lat ?? e.center?.lat, lon = e.lon ?? e.center?.lon;
  if (lat == null) continue;
  const t = e.tags || {};
  const name = t.name || t.brand || t.operator || "Petrol pump";
  const brand = t.brand || t.operator || "";
  rows.push([+lat.toFixed(5), +lon.toFixed(5), name, brand === name ? "" : brand, t.opening_hours === "24/7" ? 1 : 0]);
}
const osmCount = rows.length;

// 2) Extra sources (scripts/extra/*.json, each {rows:[[lat,lon,name,brand,flag],...]}), e.g. from fetch-overture.py
// A row is skipped if an existing pump is within ~80 m (same station already listed).
const CELL = 0.001; // ~110 m grid for duplicate checks
const grid = new Map();
const gk = (la, lo) => Math.floor(la / CELL) + "," + Math.floor(lo / CELL);
const add = (r) => { const k = gk(r[0], r[1]); (grid.get(k) || grid.set(k, []).get(k)).push(r); };
const near = (r) => {
  const ci = Math.floor(r[0] / CELL), cj = Math.floor(r[1] / CELL), kx = Math.cos(r[0] * Math.PI / 180);
  for (let i = ci - 1; i <= ci + 1; i++) for (let j = cj - 1; j <= cj + 1; j++)
    for (const q of grid.get(i + "," + j) || []) {
      const dy = (q[0] - r[0]) * 111000, dx = (q[1] - r[1]) * 111000 * kx;
      if (dy * dy + dx * dx < 6400) return true;
    }
  return false;
};
rows.forEach(add);
const added = {};
import { readdir } from "node:fs/promises";
const EXTRA = new URL("./extra/", import.meta.url);
let files = [];
try { files = (await readdir(EXTRA)).filter((f) => f.endsWith(".json")); } catch (e) { /* none */ }
for (const f of files) {
  const j = JSON.parse(await readFile(new URL(f, EXTRA), "utf8"));
  let n = 0;
  for (const r of j.rows) { if (!near(r)) { rows.push(r); add(r); n++; } }
  added[f] = n;
}

const tiles = new Map();
for (const r of rows) {
  const key = Math.floor(r[0]) + "_" + Math.floor(r[1]);
  if (!tiles.has(key)) tiles.set(key, []);
  tiles.get(key).push(r);
}
console.log("OSM:", osmCount, "added from extras:", JSON.stringify(added));
await rm(OUT, { recursive: true, force: true });
await mkdir(OUT, { recursive: true });
let total = 0;
for (const [k, rows] of tiles) { await writeFile(new URL(k + ".json", OUT), JSON.stringify(rows)); total += rows.length; }
const updated = new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
await writeFile(new URL("index.json", OUT), JSON.stringify({ updated, total, tiles: [...tiles.keys()] }));
console.log(`Wrote ${tiles.size} tiles, ${total} pumps (${updated})`);
