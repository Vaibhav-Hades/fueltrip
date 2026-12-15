# Dataset licence and provenance register

**Flag: licensing review by qualified counsel is required before any commercial launch.** The notes below are a
planning record, not legal advice. Items marked (verify) were not re-checked against the licensor's current text.

| Dataset | Used for | Licence | Attribution shown | Obligations we plan for | Provenance stored |
|---|---|---|---|---|---|
| OpenStreetMap via Geofabrik extract (`southern-zone-latest.osm.pbf`, md5 verified on download) | Fuel pump listings, routing graph (Valhalla), geocoding (Photon/Nominatim), map tiles (dev) | ODbL 1.0 | "© OpenStreetMap contributors" in map, search dropdown, About page | Attribution; **share-alike for publicly used derivative databases** (our `fuel_pumps` table contains OSM-derived rows: `contains_odbl_data = true`); produced works carry notice | `data_sources` (osm_geofabrik), `data_import_runs` (release date, SHA-256 of extract), `fuel_pumps.source_record_id` (n/w + OSM id), `fuel_pump_source_links` |
| Overture Maps Places | Second fuel-pump source (pipeline implemented; ingest optional) | CDLA-Permissive-2.0 for the theme (verify per release); some records derive from upstream sources incl. OSM | "© Overture Maps Foundation" | Attribution; OSM-derived records treated as ODbL | `raw.datasets`, `raw.release`, `contains_odbl_data` |
| Valhalla routing tiles (built locally from OSM) | Road routing | Built from ODbL data | OSM attribution | As OSM | `infra/volumes/valhalla` (not committed) |
| Photon (komoot public) / Nominatim (OSMF public) | Geocoding (dev) | Services' usage policies (verify); OSM data ODbL | OSM attribution | Fair use only; identify app via User-Agent; **not for production volume** | Not stored (no search text persisted) |
| OSRM demo / OSM tile server | Dev-only fallbacks | Usage policies (verify) | OSM attribution | Development only | — |
| Vehicle mileage | Fuel estimate | Factual figures; publisher terms per source | Source link next to each figure | Cite; do not copy publisher content beyond the figure | `mileage_references.source_url/source_organization/source_type/verified_on/reviewer` |
| Petrol prices | Cost | **No approved source (D16 OPEN)** | — | Source terms must be reviewed before integration | `fuel_prices.source_url`, append-only history |
| Test fixtures | Automated tests only | n/a (generated) | "TEST FIXTURE" badge | Never served unless fixtures enabled (never in production) | `is_test_fixture` on every table |
