# Vehicle catalogue (real data only)

These CSVs are the **production** source for the vehicle catalogue. They must contain only real,
sourced data. Test fixtures live in `services/api/tests/fixtures/vehicles/` and are rejected here.

| File | Columns |
|---|---|
| `brands.csv` | `name, slug` |
| `models.csv` | `brand_slug, name, slug, category` (`motorcycle` \| `scooter` \| `car`) |
| `variants.csv` | `brand_slug, model_slug, name, slug, engine_cc, fuel_type (petrol), transmission, model_year_from, model_year_to, model_year_verified (true/false), spec_source_url` |
| `mileage.csv` | `brand_slug, model_slug, variant_slug, kmpl, category, source_url, source_organization, source_type, test_methodology, verified_on (YYYY-MM-DD), reviewer, review_status (pending\|approved\|rejected), notes` |

Rules (enforced by `fueltrip-pipelines validate-vehicles` and CI):
- `category` is one of `official_claimed`, `independent_test`, `user_reported`. Never mix them.
- `source_url`, `source_organization` and `source_type` are required on every mileage row.
- `approved` rows need `reviewer` (a named person) and `verified_on`. Only approved rows are served.
- Leave a value empty if the source does not state it. **Never estimate or copy a figure from memory.**
- Engine capacity and model years must come from a cited spec (`spec_source_url`); otherwise leave empty
  and keep `model_year_verified=false`.

Workflow: research → add row as `pending` with citation → second person checks the source → set
`approved` with `reviewer` and `verified_on` → PR → CI validation → `fueltrip-pipelines load-vehicles`.
The worklist of target models is in `catalogue_targets.csv`.
