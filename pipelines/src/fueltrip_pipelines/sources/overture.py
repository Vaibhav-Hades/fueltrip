"""Overture Maps Places (gas stations in India) via DuckDB, with full provenance."""

from __future__ import annotations

import json
import urllib.request
from collections.abc import Iterator

from fueltrip_pipelines.common import PumpRecord

INDIA_BBOX = (68.0, 6.0, 97.5, 37.2)


def latest_release() -> str:
    with urllib.request.urlopen("https://stac.overturemaps.org/catalog.json", timeout=30) as r:  # noqa: S310
        return json.load(r)["latest"]


def read_gas_stations(release: str, bbox: tuple[float, float, float, float] = INDIA_BBOX,
                      min_confidence: float = 0.4) -> Iterator[PumpRecord]:
    import duckdb

    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2';")
    sql = f"""
    SELECT id, bbox.ymin AS lat, bbox.xmin AS lon, names.primary AS name, brand.names.primary AS brand,
           confidence, operating_status,
           list_transform(sources, lambda s: s.dataset) AS datasets,
           list_extract(addresses, 1).freeform AS street, list_extract(addresses, 1).locality AS locality,
           list_extract(addresses, 1).region AS region, list_extract(addresses, 1).postcode AS postcode
    FROM read_parquet('s3://overturemaps-us-west-2/release/{release}/theme=places/type=place/*', hive_partitioning=1)
    WHERE bbox.xmin BETWEEN ? AND ? AND bbox.ymin BETWEEN ? AND ?
      AND (basic_category = 'gas_station' OR taxonomy.primary = 'gas_station'
           OR list_contains(taxonomy.hierarchy, 'gas_station'))
      AND list_extract(addresses, 1).country = 'IN'
      AND confidence >= ?
    """  # noqa: S608 - release id comes from the Overture catalogue, values are bound
    rows = con.execute(sql, [bbox[0], bbox[2], bbox[1], bbox[3], min_confidence]).fetchall()
    for (oid, lat, lon, name, brand, conf, op_status, datasets, street, locality, region, postcode) in rows:
        datasets = [d for d in (datasets or []) if d]
        address = ", ".join(p for p in (street, locality, region, postcode) if p) or None
        yield PumpRecord(
            source_record_id=str(oid), lat=float(lat), lon=float(lon),
            name=name or None,  # missing names stay missing
            brand_raw=brand or None, address=address,
            source_operating_status=op_status or None,
            contains_odbl_data=any("openstreetmap" in d.lower() for d in datasets),
            raw={"confidence": conf, "datasets": datasets, "release": release},
        )
