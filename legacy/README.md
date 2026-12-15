# Legacy: Bunkly prototype (frozen)

`legacy/bunkly/` is the original static prototype, preserved byte-for-byte.
`bunkly.CHECKSUMS.sha256` lists SHA-256 checksums of its 342 files recorded before and verified after the move
(verify with `cd legacy/bunkly && sha256sum -c ../bunkly.CHECKSUMS.sha256`).

**Do not reuse its data:** `vehicles.js` mileage figures and `prices.json` prices are unsourced placeholders.
Its ideas reused in FuelTrip: the one-task home screen, the route-projection approach for "distance along route",
the routing/geocoding fallback pattern and the visual palette direction.
