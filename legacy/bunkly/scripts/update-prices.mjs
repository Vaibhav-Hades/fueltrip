// Daily price updater. Run every morning (see .github/workflows/daily-prices.yml).
//   node scripts/update-prices.mjs
// Set PRICE_SOURCE_URL (and optional PRICE_SOURCE_KEY) to a JSON feed shaped like:
//   [{ "city": "Hyderabad", "petrol": 107.41, "diesel": 95.65 }, ...]
// Edit `parse()` to match whichever provider you choose (official PPAC/oil-company data, or a paid API).
// If the feed fails, prices.json is left untouched, so the app keeps showing the last good prices and its date.
import { readFile, writeFile } from "node:fs/promises";

const FILE = new URL("../prices.json", import.meta.url);
const url = process.env.PRICE_SOURCE_URL;
if (!url) { console.error("PRICE_SOURCE_URL not set. Nothing updated."); process.exit(1); }

const parse = (j) => (Array.isArray(j) ? j : j.data || []);
const res = await fetch(url, { headers: process.env.PRICE_SOURCE_KEY ? { Authorization: `Bearer ${process.env.PRICE_SOURCE_KEY}` } : {} });
if (!res.ok) { console.error("Source returned", res.status); process.exit(1); }
const feed = parse(await res.json());

const data = JSON.parse(await readFile(FILE, "utf8"));
let n = 0;
for (const c of data.cities) {
  const f = feed.find((x) => String(x.city).toLowerCase() === c.name.toLowerCase());
  if (f && +f.petrol > 50 && +f.diesel > 50) { c.petrol = +f.petrol; c.diesel = +f.diesel; n++; }
}
if (!n) { console.error("No cities matched. Nothing updated."); process.exit(1); }
data.updated = new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
data.source = "feed";
delete data.note;
await writeFile(FILE, JSON.stringify(data, null, 2) + "\n");
console.log(`Updated ${n} cities for ${data.updated}`);
