# Runbook: fuel-pump import quarantine

Trigger: an import's validated record count differs from the previous successful run of the same source and
scope by more than 15% (decision D17). The live `fuel_pumps` table is untouched; staged rows stay in
`fuel_pump_staging` for review.

1. `uv run fueltrip-pipelines quarantine list` — note id, previous/staged counts, delta.
2. Investigate: compare `data_import_runs.report` of the two runs (validation counts, duplicates), check the
   upstream release (Geofabrik date / Overture release), spot-check staged rows by region.
3. Decide:
   - Legitimate (e.g. scope changed from a region to all India, or upstream mapping drive):
     `uv run fueltrip-pipelines quarantine release <id> --reviewer "Name" --notes "why"`
   - Suspect (truncated download, parser regression): `... quarantine reject <id> --reviewer "Name" --notes "why"`
     (staged rows are kept for audit; nothing is deleted).
4. Records missing from a released run are marked `is_active_in_latest = false` with a `station_history` entry,
   never deleted.
