"use strict";
/* Bunkly – petrol needed + petrol bunks along the route (India).
   No login, no API keys. Free open services, each with fallbacks:
   - Geocoding: Photon (komoot) -> Nominatim
   - Routing:   OSRM demo -> routing.openstreetmap.de
   - Pumps:     OpenStreetMap via several Overpass mirrors
   (Optional paid/other sources can be added in fetchPumps() later.) */

const $ = (s) => document.querySelector(s);
const REAL_WORLD = 0.88;        // claimed mileage -> real-world
const MAX_OFFSET_M = 1500;      // pumps within 1.5 km of the road
const OVERPASS = [
  "https://overpass.openstreetmap.fr/api/interpreter",
  "https://overpass-api.de/api/interpreter",
  "https://lz4.overpass-api.de/api/interpreter",
  "https://overpass.private.coffee/api/interpreter",
  "https://overpass.kumi.systems/api/interpreter",
];
const ROUTERS = [
  "https://router.project-osrm.org/route/v1/driving/",
  "https://routing.openstreetmap.de/routed-car/route/v1/driving/",
];

const state = { from: null, to: null, map: null, layer: null };

/* ---------- helpers ---------- */
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const km1 = (m) => (m / 1000).toFixed(m < 10000 ? 1 : 0);
function fmtTime(sec) {
  const m = Math.round(sec / 60), h = Math.floor(m / 60);
  return h ? `${h} h ${m % 60} min` : `${m} min`;
}
function hav(a, b) { // a,b = [lat,lon]; metres
  const R = 6371000, r = Math.PI / 180;
  const dLat = (b[0] - a[0]) * r, dLon = (b[1] - a[1]) * r;
  const x = Math.sin(dLat / 2) ** 2 + Math.cos(a[0] * r) * Math.cos(b[0] * r) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(x));
}
async function fetchJSON(url, opts = {}, timeout = 15000) {
  const c = new AbortController();
  const t = setTimeout(() => c.abort(), timeout);
  try {
    const r = await fetch(url, { ...opts, signal: c.signal });
    if (!r.ok) throw new Error("HTTP " + r.status);
    return await r.json();
  } finally { clearTimeout(t); }
}
const debounce = (fn, ms) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };

/* ---------- geocoding ---------- */
async function searchPlaces(q) {
  try {
    const j = await fetchJSON(`https://photon.komoot.io/api/?q=${encodeURIComponent(q)}&limit=8&bbox=68,6,98,36.5`);
    const out = j.features.filter((f) => !f.properties.countrycode || f.properties.countrycode === "IN").map((f) => {
      const p = f.properties;
      const sub = [p.district || p.city, p.state].filter((x, i, a) => x && a.indexOf(x) === i && x !== p.name).join(", ");
      return { name: p.name || p.street || "Place", sub, lat: f.geometry.coordinates[1], lon: f.geometry.coordinates[0] };
    });
    if (out.length) return out;
  } catch (e) { /* fall through */ }
  const j = await fetchJSON(`https://nominatim.openstreetmap.org/search?format=jsonv2&countrycodes=in&limit=6&q=${encodeURIComponent(q)}`);
  return j.map((x) => {
    const parts = x.display_name.split(", ");
    return { name: parts[0], sub: parts.slice(1, 4).join(", "), lat: +x.lat, lon: +x.lon };
  });
}
async function reverse(lat, lon) {
  try {
    const j = await fetchJSON(`https://nominatim.openstreetmap.org/reverse?format=jsonv2&zoom=14&lat=${lat}&lon=${lon}`);
    const a = j.address || {};
    return a.suburb || a.village || a.town || a.city || a.county || (j.display_name || "").split(",")[0] || "My location";
  } catch (e) {
    try {
      const j = await fetchJSON(`https://photon.komoot.io/reverse?lat=${lat}&lon=${lon}`);
      return j.features[0].properties.name || "My location";
    } catch (e2) { return "My location"; }
  }
}

function autocomplete(input, list, onPick, onType) {
  const run = debounce(async () => {
    const q = input.value.trim();
    if (q.length < 3) { list.hidden = true; return; }
    try {
      const res = await searchPlaces(q);
      list.innerHTML = "";
      if (!res.length) { list.innerHTML = "<li>No place found. Try another spelling.</li>"; list.hidden = false; return; }
      res.forEach((p) => {
        const li = document.createElement("li");
        li.innerHTML = `${esc(p.name)}<small>${esc(p.sub)}</small>`;
        li.addEventListener("mousedown", (e) => { e.preventDefault(); pick(p); });
        li.addEventListener("touchend", (e) => { e.preventDefault(); pick(p); });
        list.appendChild(li);
      });
      list.hidden = false;
    } catch (e) { list.hidden = true; }
  }, 450);
  function pick(p) {
    input.value = p.sub ? `${p.name}, ${p.sub.split(",")[0]}` : p.name;
    list.hidden = true;
    onPick(p);
  }
  input.addEventListener("input", () => { onType(); run(); });
  input.addEventListener("blur", () => setTimeout(() => (list.hidden = true), 200));
}

/* ---------- location detection ---------- */
function detectLocation(manual) {
  const hint = $("#from-hint");
  if (!navigator.geolocation) { hint.textContent = "Location not available. Please type your starting place."; return; }
  hint.textContent = "Detecting your location…";
  navigator.geolocation.getCurrentPosition(async (pos) => {
    const { latitude: lat, longitude: lon } = pos.coords;
    const name = await reverse(lat, lon);
    state.from = { name, lat, lon };
    $("#from").value = name;
    hint.textContent = "📍 Using your current location";
    updatePill();
  }, () => {
    hint.textContent = manual ? "Could not get location. Allow location access, or type your starting place." : "Allow location to auto-fill, or type your starting place.";
    $("#from").placeholder = "Type your starting place";
  }, { enableHighAccuracy: true, timeout: 12000, maximumAge: 60000 });
}

/* ---------- vehicle & inputs ---------- */
function initVehicles() {
  const dl = $("#vehicle-options");
  dl.innerHTML = VEHICLES.map((v) => `<option value="${esc(v[0])}"></option>`).join("");
  const fill = () => {
    const v = VEHICLES.find((x) => x[0].toLowerCase() === $("#vehicle").value.trim().toLowerCase());
    if (!v) return;
    $("#kmpl").value = v[1];
    $("#fuel").value = v[2] || "petrol";
  };
  $("#vehicle").addEventListener("input", fill);
  $("#vehicle").addEventListener("change", fill);
}

/* ---------- daily fuel prices (maintained by us, never typed by users) ---------- */
let PRICES = null;
async function loadPrices() {
  try { PRICES = await fetchJSON("prices.json?d=" + new Date().toISOString().slice(0, 10), {}, 8000); } catch (e) { PRICES = null; }
  updatePill();
}
function cityFor(p) {
  if (!PRICES || !p) return null;
  let best = null, bd = Infinity;
  PRICES.cities.forEach((c) => { const d = hav([p.lat, p.lon], [c.lat, c.lon]); if (d < bd) { bd = d; best = c; } });
  return best;
}
function fuelPrice(fuel, p) {
  const c = cityFor(p);
  if (c) return { price: c[fuel], city: c.name };
  if (PRICES) { // fall back to national average of listed cities
    const a = PRICES.cities.reduce((s, x) => s + x[fuel], 0) / PRICES.cities.length;
    return { price: a, city: "India average" };
  }
  return { price: fuel === "diesel" ? 92 : 105, city: "typical price" };
}
function updatePill() {
  const pill = $("#price-pill");
  if (!PRICES) { pill.hidden = true; return; }
  const c = cityFor(state.from) || null;
  const pr = c || { name: "India (typical)", petrol: Math.round(PRICES.cities.reduce((s, x) => s + x.petrol, 0) / PRICES.cities.length * 100) / 100, diesel: Math.round(PRICES.cities.reduce((s, x) => s + x.diesel, 0) / PRICES.cities.length * 100) / 100 };
  const d = new Date(PRICES.updated + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short" });
  pill.innerHTML = `⛽ Petrol <b>₹${pr.petrol.toFixed(2)}</b> · Diesel <b>₹${pr.diesel.toFixed(2)}</b> <small>${esc(pr.name)} · ${PRICES.source === "seed" ? "approx." : "updated " + d}</small>`;
  pill.hidden = false;
}

/* ---------- routing ---------- */
async function getRoute(a, b) {
  const path = `${a.lon},${a.lat};${b.lon},${b.lat}?overview=full&geometries=geojson`;
  let err;
  for (const base of ROUTERS) {
    try {
      const j = await fetchJSON(base + path, {}, 25000);
      if (j.code === "Ok" && j.routes[0]) {
        const r = j.routes[0];
        return { dist: r.distance, dur: r.duration, pts: r.geometry.coordinates.map((c) => [c[1], c[0]]) };
      }
      err = new Error("No road route found between these places.");
    } catch (e) { err = e; }
  }
  throw err || new Error("Routing failed");
}

/* ---------- pumps along route ---------- */
const badUntil = {}; // mirror -> time until which we skip it
async function overpass(query) {
  const now = Date.now();
  const list = OVERPASS.filter((u) => (badUntil[u] || 0) < now);
  if (!list.length) throw new Error("overpass");
  // ask all healthy mirrors at once; the first good answer wins
  return Promise.any(list.map(async (url) => {
    try {
      const j = await fetchJSON(url, { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" }, body: "data=" + encodeURIComponent(query) }, 8000);
      if (j && j.elements) return j.elements;
      throw new Error("bad");
    } catch (e) { badUntil[url] = Date.now() + 45000; throw e; }
  }));
}

// Fallback source: Photon search restricted to fuel stations near a point (also OpenStreetMap data, different servers)
async function photonPumps(points) {
  const out = [];
  await Promise.all(points.map(async ([lat, lon]) => {
    try {
      const j = await fetchJSON(`https://photon.komoot.io/api/?q=petrol%20pump&osm_tag=amenity:fuel&lat=${lat}&lon=${lon}&limit=20`, {}, 12000);
      j.features.forEach((f) => {
        const p = f.properties;
        out.push({ type: p.osm_type || "N", id: p.osm_id, lat: f.geometry.coordinates[1], lon: f.geometry.coordinates[0], tags: { name: p.name, brand: p.name } });
      });
    } catch (e) { /* ignore */ }
  }));
  return out;
}

async function loadTiles(pts) {
  try {
    const v = "?d=" + new Date().toISOString().slice(0, 10);
    const index = await fetchJSON("data/pumps/index.json" + v, {}, 8000);
    let a = 90, b = -90, c = 180, d = 0;
    pts.forEach((p) => { a = Math.min(a, p[0]); b = Math.max(b, p[0]); c = Math.min(c, p[1]); d = Math.max(d, p[1]); });
    const need = [];
    for (let la = Math.floor(a - 0.02); la <= Math.floor(b + 0.02); la++)
      for (let lo = Math.floor(c - 0.02); lo <= Math.floor(d + 0.02); lo++)
        if (index.tiles.includes(la + "_" + lo)) need.push(la + "_" + lo);
    const rows = (await Promise.all(need.map((k) => fetchJSON(`data/pumps/${k}.json${v}`, {}, 10000)))).flat();
    return rows.map((r, i) => ({ type: "t", id: i, lat: r[0], lon: r[1], tags: { name: r[2], brand: r[3], opening_hours: r[4] ? "24/7" : "" } }));
  } catch (e) { return null; }
}

async function fetchPumps(route) {
  const { pts } = route;
  // cumulative distance along the route
  const cum = [0];
  for (let i = 1; i < pts.length; i++) cum.push(cum[i - 1] + hav(pts[i - 1], pts[i]));
  const scale = route.dist / cum[cum.length - 1];

  // sample points about every 2 km for the Overpass "around" polyline
  const samples = [pts[0]];
  let next = 2000;
  for (let i = 1; i < pts.length; i++) if (cum[i] >= next) { samples.push(pts[i]); next += 2000; }
  samples.push(pts[pts.length - 1]);

  const all = new Map();
  let failed = 0, idx = 0, fallbackUsed = false;

  // 1) Fast path: pre-built pump tiles shipped with the app (instant, works even when public servers are down)
  const tiled = await loadTiles(pts);
  if (tiled) tiled.forEach((e) => all.set(e.type + e.id, e));

  // 2) Fallback: live Overpass mirrors, then Photon
  const CH = 16, chunks = [];
  if (!tiled) for (let i = 0; i < samples.length - 1; i += CH - 1) chunks.push(samples.slice(i, i + CH));
  const rad = MAX_OFFSET_M;
  if (chunks.length > 40) chunks.length = 40; // very long trips: first ~1200 km
  const queries = chunks.map((c) => {
    const coords = c.map((p) => p[0].toFixed(5) + "," + p[1].toFixed(5)).join(",");
    return `[out:json][timeout:25];(node["amenity"="fuel"](around:${rad},${coords});way["amenity"="fuel"](around:${rad},${coords}););out center tags;`;
  });
  const worker = async () => {
    while (idx < queries.length) {
      const ci = idx++, q = queries[ci];
      $("#p-status").textContent = `Searching for petrol bunks along your route… (part ${ci + 1} of ${queries.length})`;
      let ok = false;
      try { (await overpass(q)).forEach((e) => all.set(e.type + e.id, e)); ok = true; } catch (e) { /* use fallback */ }
      if (!ok) { // second source: Photon, about every 8 km along this stretch
        const c = chunks[ci], pp = c.filter((_, i) => i % 2 === 0);
        fallbackUsed = true;
        const got = await photonPumps(pp);
        got.forEach((e) => all.set(e.type + e.id, e));
        if (!got.length) failed++;
      }
    }
  };
  await Promise.all([worker(), worker()]);
  if (queries.length && failed === queries.length) throw new Error("Could not reach the pump database.");

  // place each pump on the route
  const pumps = [];
  const kx = Math.cos(samples[0][0] * Math.PI / 180);
  all.forEach((e) => {
    const lat = e.lat ?? (e.center && e.center.lat), lon = e.lon ?? (e.center && e.center.lon);
    if (lat == null) return;
    // quick reject: must be within ~3.5 km of a 2-km sample point
    let near = false;
    for (let i = 0; i < samples.length && !near; i++) {
      const dy = (samples[i][0] - lat) * 111, dx = (samples[i][1] - lon) * 111 * kx;
      if (dy * dy + dx * dx < 12.25) near = true;
    }
    if (!near) return;
    let best = Infinity, bi = 0;
    for (let i = 0; i < pts.length; i++) {
      const dy = pts[i][0] - lat, dx = (pts[i][1] - lon) * Math.cos(lat * Math.PI / 180);
      const d = dy * dy + dx * dx;
      if (d < best) { best = d; bi = i; }
    }
    const off = hav(pts[bi], [lat, lon]);
    if (off > MAX_OFFSET_M) return;
    const t = e.tags || {};
    pumps.push({
      lat, lon, off,
      at: cum[bi] * scale,
      name: t.name || t.brand || t.operator || "Petrol pump",
      brand: t.brand || t.operator || "",
      open24: t.opening_hours === "24/7",
    });
  });
  pumps.sort((a, b) => a.at - b.at || a.off - b.off);
  return { pumps, partial: failed > 0 || fallbackUsed };
}

/* ---------- rendering ---------- */
function drawMap(a, b, route, pumps) {
  if (typeof L === "undefined") { $("#map").hidden = true; return; }
  $("#map").hidden = false;
  if (!state.map) {
    state.map = L.map("map", { scrollWheelZoom: false });
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 18, attribution: "© OpenStreetMap" }).addTo(state.map);
  }
  if (state.layer) state.layer.remove();
  state.layer = L.layerGroup().addTo(state.map);
  const line = L.polyline(route.pts, { color: "#16a34a", weight: 5 }).addTo(state.layer);
  L.marker([a.lat, a.lon]).addTo(state.layer).bindPopup("Start: " + esc(a.name));
  L.marker([b.lat, b.lon]).addTo(state.layer).bindPopup("Destination: " + esc(b.name));
  pumps.forEach((p) => L.circleMarker([p.lat, p.lon], { radius: 6, color: "#c2410c", fillColor: "#f97316", fillOpacity: 1, weight: 2 })
    .addTo(state.layer).bindPopup(`<b>${esc(p.name)}</b><br>${km1(p.at)} km from start`));
  state.map.invalidateSize();
  state.map.fitBounds(line.getBounds(), { padding: [20, 20] });
  trackMe();
}

/* live "you are here" dot on the map */
let watchId = null;
function trackMe() {
  if (watchId !== null || !navigator.geolocation || !state.map) return;
  watchId = navigator.geolocation.watchPosition((pos) => {
    const ll = [pos.coords.latitude, pos.coords.longitude];
    if (!state.me) {
      state.me = L.marker(ll, { icon: L.divIcon({ className: "", html: '<div class="you"></div>', iconSize: [20, 20] }), zIndexOffset: 1000 }).addTo(state.map).bindPopup("You are here");
    } else state.me.setLatLng(ll);
    state.myPos = ll;
    updateProgress();
  }, () => {},{ enableHighAccuracy: true, maximumAge: 15000, timeout: 20000 });
}
/* where the person is on the route */
function prepareRoute(route) {
  const cum = [0];
  for (let i = 1; i < route.pts.length; i++) cum.push(cum[i - 1] + hav(route.pts[i - 1], route.pts[i]));
  return { pts: route.pts, cum, scale: route.dist / cum[cum.length - 1], dist: route.dist };
}
function projectOnRoute(R, lat, lon) {
  let best = Infinity, bi = 0;
  const k = Math.cos(lat * Math.PI / 180);
  for (let i = 0; i < R.pts.length; i++) {
    const dy = R.pts[i][0] - lat, dx = (R.pts[i][1] - lon) * k, d = dy * dy + dx * dx;
    if (d < best) { best = d; bi = i; }
  }
  return { at: R.cum[bi] * R.scale, off: hav(R.pts[bi], [lat, lon]) };
}
function updateProgress() {
  const box = $("#live");
  if (!state.R || !state.myPos) { box.hidden = true; return; }
  const me = projectOnRoute(state.R, state.myPos[0], state.myPos[1]);
  const left = Math.max(0, state.R.dist - me.at);
  let html;
  if (me.off > 3000) {
    html = `🧭 You are about <b>${km1(me.off)} km</b> away from this route.`;
  } else {
    const next = (state.pumps || []).find((p) => p.at > me.at + 100);
    html = `📍 You are <b>${km1(me.at)} km</b> into the trip · <b>${km1(left)} km</b> to go.` +
      (state.pumps && state.pumps.length ? (next ? `<br>⛽ Next petrol bunk: <b>${esc(next.name)}</b>, <b>${km1(next.at - me.at)} km</b> ahead.` : `<br>⚠️ No more petrol bunks found ahead. Fill up if you can.`) : "");
    document.querySelectorAll("#p-list li").forEach((li) => li.classList.toggle("passed", +li.dataset.at < me.at - 200));
  }
  box.innerHTML = html;
  box.hidden = false;
}
const BRANDS =[[/indian\s*oil|iocl|\bioc\b/i, "#f97316"], [/hindustan|\bhp\b|hpcl/i, "#2563eb"], [/bharat|bpcl/i, "#eab308"], [/nayara|essar/i, "#dc2626"], [/shell/i, "#facc15"], [/jio|reliance/i, "#16a34a"]];
const brandColor = (s) => { const b = BRANDS.find((x) => x[0].test(s)); return b ? b[1] : "#94a3b8"; };

function renderPumps(pumps, route, partial) {
  const st = $("#p-status"), sum = $("#p-summary"), ul = $("#p-list");
  ul.innerHTML = "";
  if (!pumps.length) {
    st.textContent = "No petrol bunks found in our map data along this route. Carry enough fuel and ask locally.";
    sum.hidden = true; return;
  }
  st.textContent = partial ? "Our main pump database is busy, so this list may be incomplete. Try again in a minute for the full list." : "Distances are measured along your route from the starting point.";
  // longest gap without a pump
  let gap = pumps[0].at, from = 0, gapFrom = 0;
  const marks = [0, ...pumps.map((p) => p.at), route.dist];
  for (let i = 1; i < marks.length; i++) { if (marks[i] - marks[i - 1] > gap) { gap = marks[i] - marks[i - 1]; gapFrom = marks[i - 1]; } }
  sum.hidden = false;
  sum.innerHTML = `<div class="sumbox"><div><b>${pumps.length}</b><span>petrol bunks on the way</span></div>
    <div><b>${km1(pumps[0].at)} km</b><span>first bunk from start</span></div></div>
    ${gap > 40000 && !partial ?`<div class="warn">⚠️ Our map shows no bunk for about <b>${km1(gap)} km</b> (after km ${km1(gapFrom)}). There may be some we don't know about, but fill up before it to be safe.</div>` : ""}`;
  pumps.forEach((p) => {
    const li = document.createElement("li");
    li.dataset.at = p.at;
    const offTxt = p.off < 300 ? "On your route" : `${p.off < 1000 ? Math.round(p.off / 10) * 10 + " m" : km1(p.off) + " km"} off the route`;
    li.innerHTML = `<div class="km">${km1(p.at)}<small>km from start</small></div>
      <div class="info"><b><i class="dot" style="background:${brandColor(p.name + " " + p.brand)}"></i>${esc(p.name)}</b><span>${esc(p.brand && p.brand !== p.name ? p.brand + " · " : "")}${offTxt}${p.open24 ? '<span class="badge">24 hrs</span>' : ""}</span></div>
      <a class="go" title="Navigate" aria-label="Navigate to ${esc(p.name)}" target="_blank" rel="noopener" href="https://www.google.com/maps/dir/?api=1&destination=${p.lat},${p.lon}">🧭</a>`;
    ul.appendChild(li);
  });
}

/* ---------- compare vehicles for the same trip ---------- */
const COMPARE = ["Hero Splendor Plus", "Honda Activa 6G", "Bajaj Pulsar 150", "Royal Enfield Classic 350", "Maruti Alto K10", "Maruti Swift", "Hyundai Creta", "Tata Nexon", "Mahindra Scorpio-N (diesel)", "Toyota Innova Crysta (diesel)", "Toyota Fortuner (diesel)"];
const realKmpl = (kmpl) => kmpl * REAL_WORLD;
function renderCompare(km, startPlace, mine) {
  const rows = COMPARE.map((n) => VEHICLES.find((v) => v[0] === n)).filter(Boolean)
    .map((v) => ({ name: v[0], fuel: v[2] || "petrol", kmpl: v[1], me: v[0] === mine.name }));
  if (!rows.some((r) => r.me)) rows.push({ name: mine.name, fuel: mine.fuel, kmpl: mine.kmpl, me: true });
  rows.forEach((r) => { r.real = realKmpl(r.kmpl); r.litres = km / r.real; r.cost = r.litres * fuelPrice(r.fuel, startPlace).price; });
  rows.sort((x, y) => x.cost - y.cost);
  const max = Math.max(...rows.map((r) => r.cost));
  $("#cmp").innerHTML = rows.map((r) => `<li class="${r.me ? "me" : ""}"><div class="bar" style="width:${(r.cost / max * 100).toFixed(0)}%"></div>
    <div class="r"><div class="n">${esc(r.name)}${r.me ? " (yours)" : ""}<small>${r.real.toFixed(1)} km/l real-world · ${r.fuel}</small></div>
    <div class="v"><b>₹${Math.round(r.cost).toLocaleString("en-IN")}</b><small>${r.litres.toFixed(1)} litres</small></div></div></li>`).join("");
  $("#cmp-note").textContent = "Estimates use typical real-world mileage for each model.";
}

/* ---------- main flow ---------- */
function showError(msg) { const e = $("#error"); e.textContent = msg; e.hidden = !msg; }

async function resolveTyped(input, slot) {
  if (state[slot] && state[slot].label === input.value) return state[slot];
  if (state[slot]) return state[slot];
  const q = input.value.trim();
  if (!q) return null;
  const r = await searchPlaces(q);
  if (!r.length) return null;
  state[slot] = { name: r[0].name, lat: r[0].lat, lon: r[0].lon };
  return state[slot];
}

async function onSubmit(ev) {
  ev.preventDefault();
  showError("");
  const btn = $("#go");
  const vName = $("#vehicle").value.trim();
  const kmpl = parseFloat($("#kmpl").value);
  if (!$("#from").value.trim()) return showError("Please enter your starting point.");
  if (!$("#to").value.trim()) return showError("Please enter where you want to go.");
  if (!vName) return showError("Please choose your bike or car.");
  if (!(kmpl > 0)) { $(".more").open = true; return showError("We don't know this vehicle's mileage. Please enter km per litre below.");}

  btn.disabled = true; btn.innerHTML = '<span class="spin"></span>Calculating…';
  try {
    const a = await resolveTyped($("#from"), "from");
    const b = await resolveTyped($("#to"), "to");
    if (!a) throw new Error("We could not find your starting place. Please pick one from the suggestions.");
    if (!b) throw new Error("We could not find your destination. Please pick one from the suggestions.");
    const route = await getRoute(a, b);
    state.R = prepareRoute(route); state.pumps = [];

    const real = realKmpl(kmpl);
    const km = route.dist / 1000;
    const litres = km / real;
    const fp = fuelPrice($("#fuel").value, a), price = fp.price;
    $("#r-price").textContent = `Today's ${$("#fuel").value} price: ₹${price.toFixed(2)} per litre (${fp.city})`;
    $("#r-from").textContent = a.name; $("#r-to").textContent = b.name;
    $("#r-litres").textContent = litres.toFixed(1);
    $("#r-fuel").textContent = $("#fuel").value;
    $("#r-cost").textContent = "₹" + Math.round(litres * price).toLocaleString("en-IN");
    $("#r-dist").textContent = km.toFixed(km < 100 ? 1 : 0);
    $("#r-time").textContent = fmtTime(route.dur);
    $("#r-rec").textContent = (litres * 1.1).toFixed(1);
    $("#r-note").textContent = `Based on about ${real.toFixed(1)} km per litre for your ${vName}.`;
    $("#result").hidden = false;
    renderCompare(km, a, { name: vName, fuel: $("#fuel").value, kmpl });
    $("#p-status").textContent = "Searching for petrol bunks along your route…";
    $("#p-summary").hidden = true; $("#p-list").innerHTML = "";
    $("#result").scrollIntoView({ behavior: "smooth", block: "start" });
    drawMap(a, b, route, []);
    save();

    try {
      const { pumps, partial } = await fetchPumps(route);
      state.pumps = pumps;
      renderPumps(pumps, route, partial);
      drawMap(a, b, route, pumps);
      updateProgress();
    } catch (e) {
      $("#p-status").textContent = "Could not load petrol bunks right now (check internet and try again). Your fuel estimate above is still valid.";
    }
  } catch (e) {
    const net = e.name === "AbortError" || e.name === "TypeError" || /fetch|HTTP \d+/i.test(e.message || "");
    showError(net ? "Could not connect. Please check your internet and try again." : (e.message || "Something went wrong. Please try again."));
  } finally {
    btn.disabled = false; btn.textContent = "Find how much petrol I need";
  }
}

/* ---------- remember last vehicle ---------- */
function save() {
  try { localStorage.setItem("bunkly", JSON.stringify({ v: $("#vehicle").value, kmpl: $("#kmpl").value, fuel: $("#fuel").value })); } catch (e) {}
}
function load() {
  try {
    const s = JSON.parse(localStorage.getItem("bunkly") || "null");
    if (!s) return;
    $("#vehicle").value = s.v || "";
    $("#kmpl").value = s.kmpl || ""; $("#fuel").value = s.fuel || "petrol";
  } catch (e) {}
}

/* ---------- init ---------- */
initVehicles();
load();
autocomplete($("#from"), $("#from-list"), (p) => { state.from = { name: p.name, lat: p.lat, lon: p.lon }; $("#from-hint").textContent = ""; updatePill(); }, () => { state.from = null; });
autocomplete($("#to"), $("#to-list"), (p) => { state.to = { name: p.name, lat: p.lat, lon: p.lon }; }, () => { state.to = null; });
$("#locate").addEventListener("click", () => detectLocation(true));
$("#form").addEventListener("submit", onSubmit);
loadPrices();
detectLocation(false);
