# Petrol pump data-source evaluation (2026-12-15)

| Candidate | Finding | Decision |
|---|---|---|
| **OpenStreetMap (Geofabrik extracts)** | Repeatable downloads with published MD5; ODbL. South India extract (2026-12-15, 562 MB): **10,539** `amenity=fuel` objects, 775 near-duplicates (node+area, ≤80 m, compatible brand) merged → **9,764** listings imported in 54 s. Coverage is known to be partial versus official outlet counts. | **Used** (primary). |
| **Overture Maps Places** (`gas_station`) | Pipeline implemented (DuckDB over the public S3 release, provenance kept incl. upstream datasets). An earlier prototype run found ~50.6k India records at confidence ≥ 0.4. Licence per release must be confirmed. | **Implemented, optional**; enable after licence confirmation. |
| **"India Fuel Stations" dataset** | Web search found no dataset with this name and a clear licence. Related finds: an HPCL outlet GeoJSON on GitHub derived from HPCL's route-finder (licence = HPCL site terms), an IOCL scraper repository (scraping blocked outside India; terms unclear). | **Not used**: no clear licence / scraping terms. |
| **"ForceGT India Fuel Pumps" dataset** | No public source or licence could be found under this name. | **Not used**: cannot verify provenance or licence. Provide the source link to re-evaluate. |
| Commercial datasets (ScrapeHero, poidata, etc.) | Paid; derived from scraping brand locators. | **Not used** (no paid services authorised; terms unverified). |
| Oil-company locators (IOCL/BPCL/HPCL) | No public API; terms of use do not grant reuse. | **Not used** (no scraping in violation of terms). |

Sources consulted: OSM wiki *HP fuel station import*; DataMeet thread *IOCL fuel stations and fuel prices*;
ScrapeHero and poidata listings; Geofabrik India download page.
