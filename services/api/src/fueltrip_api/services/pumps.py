"""Near-route petrol pump discovery with PostGIS.

The corridor test uses geography distance from each pump to the route line. That figure is a
GEOGRAPHICAL (straight-line) distance from the route, not a driving detour, and is labelled as such.
The route is split with ST_Subdivide so the spatial index stays selective on long routes.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from fueltrip_api.providers.routing import Route

NEAR_ROUTE_SQL = text("""
WITH r AS (
  SELECT ST_SetSRID(ST_GeomFromGeoJSON(:geojson), 4326) AS g
), pieces AS (
  SELECT ST_Subdivide(ST_Segmentize(g::geography, 2000)::geometry, 24) AS piece FROM r
), hits AS (
  SELECT DISTINCT p.id
  FROM fuel_pumps p, pieces
  WHERE p.is_active_in_latest
    AND (:allow_fixtures OR NOT p.is_test_fixture)
    AND ST_DWithin(p.location, pieces.piece::geography, :corridor_m)
)
SELECT p.id, p.name, p.brand_raw, b.code AS brand_code, b.display_name AS brand_name,
       ST_Y(p.location::geometry) AS lat, ST_X(p.location::geometry) AS lon,
       p.address, p.verification_status, p.source_operating_status, p.last_seen_at, p.last_verified_at,
       p.first_imported_at, p.is_test_fixture,
       s.code AS source_code, s.name AS source_name, s.licence AS source_licence, p.source_record_id,
       ST_Distance(p.location, r.g::geography) AS distance_from_route_m,
       ST_LineLocatePoint(r.g, p.location::geometry) AS fraction
FROM hits h
JOIN fuel_pumps p ON p.id = h.id
JOIN data_sources s ON s.id = p.data_source_id
LEFT JOIN fuel_brands b ON b.id = p.fuel_brand_id
CROSS JOIN r
ORDER BY fraction
LIMIT :limit
""")


@dataclass
class NearRoutePump:
    id: str
    name: str | None
    brand_code: str | None
    brand_name: str | None
    brand_raw: str | None
    lat: float
    lon: float
    address: str | None
    verification_status: str
    source_operating_status: str | None
    last_seen_at: datetime | None
    last_verified_at: datetime | None
    first_imported_at: datetime
    is_test_fixture: bool
    source_code: str
    source_name: str
    source_licence: str | None
    source_record_id: str
    distance_from_route_m: float
    distance_along_route_m: float


def near_route(db: Session, route: Route, corridor_m: int, allow_fixtures: bool,
               limit: int = 500) -> list[NearRoutePump]:
    geojson = json.dumps({"type": "LineString", "coordinates": route.coordinates})
    rows = db.execute(NEAR_ROUTE_SQL, {"geojson": geojson, "corridor_m": corridor_m,
                                       "allow_fixtures": allow_fixtures, "limit": limit}).mappings()
    out: list[NearRoutePump] = []
    for row in rows:
        d = dict(row)
        fraction = float(d.pop("fraction") or 0.0)
        out.append(NearRoutePump(id=str(d.pop("id")), distance_along_route_m=fraction * route.distance_m,
                                 **{k: (float(v) if k in ("lat", "lon", "distance_from_route_m") else v)
                                    for k, v in d.items()}))
    return out
