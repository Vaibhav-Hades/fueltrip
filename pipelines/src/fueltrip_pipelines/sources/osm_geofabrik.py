"""OpenStreetMap fuel stations from a Geofabrik .osm.pbf extract (repeatable; no Overpass)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import osmium

from fueltrip_pipelines.common import PumpRecord

KEEP_TAGS = ("name", "name:en", "name:hi", "brand", "brand:wikidata", "operator", "fuel:petrol", "fuel:octane_91",
             "opening_hours", "addr:full", "addr:street", "addr:city", "addr:district", "addr:state", "addr:postcode",
             "disused:amenity", "lifecycle")


def _address(tags: dict[str, str]) -> str | None:
    if tags.get("addr:full"):
        return tags["addr:full"]
    parts = [tags.get(k) for k in ("addr:street", "addr:city", "addr:district", "addr:state", "addr:postcode")]
    parts = [p for p in parts if p]
    return ", ".join(parts) or None


def _record(kind: str, osm_id: int, lat: float, lon: float, tags: dict[str, str]) -> PumpRecord:
    name = tags.get("name") or tags.get("name:en") or None
    return PumpRecord(
        source_record_id=f"{kind}{osm_id}", lat=lat, lon=lon, name=name,
        brand_raw=tags.get("brand") or tags.get("operator") or None, address=_address(tags),
        source_operating_status=None, contains_odbl_data=True,
        raw={k: v for k, v in tags.items() if k in KEEP_TAGS},
    )


def read_fuel_stations(pbf: Path) -> Iterator[PumpRecord]:
    """Yields amenity=fuel nodes, and ways (closed areas) as the centroid of their nodes."""
    fp = (osmium.FileProcessor(str(pbf), osmium.osm.NODE | osmium.osm.WAY)
          .with_locations()
          .with_filter(osmium.filter.TagFilter(("amenity", "fuel"))))
    for obj in fp:
        tags = {t.k: t.v for t in obj.tags}
        if obj.is_node():
            if obj.location.valid():
                yield _record("n", obj.id, obj.location.lat, obj.location.lon, tags)
        elif obj.is_way():
            pts = [(n.lat, n.lon) for n in obj.nodes if n.location.valid()]
            if pts:
                lat = sum(p[0] for p in pts) / len(pts)
                lon = sum(p[1] for p in pts) / len(pts)
                yield _record("w", obj.id, lat, lon, tags)
