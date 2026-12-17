# Legacy: Bunkly prototype (frozen)

`legacy/bunkly/` is the original static prototype, preserved byte-for-byte.
`bunkly.CHECKSUMS.sha256` lists SHA-256 checksums of its 342 files recorded before and verified after the move
(verify with `cd legacy/bunkly && sha256sum -c ../bunkly.CHECKSUMS.sha256`).

**Do not reuse its data:** `vehicles.js` mileage figures and `prices.json` prices are unsourced placeholders.
Its ideas reused in FuelTrip: the one-task home screen, the route-projection approach for "distance along route",
the routing/geocoding fallback pattern and the visual palette direction.

## Data licence notice

`legacy/bunkly/data/pumps/*.json` and `legacy/bunkly/scripts/extra/overture.json` are derived from
OpenStreetMap (© OpenStreetMap contributors, https://www.openstreetmap.org/copyright) and Overture Maps
Foundation places data. As a database derived from OpenStreetMap, these files are made available under the
Open Database License (ODbL) 1.0: https://opendatacommons.org/licenses/odbl/1-0/.
