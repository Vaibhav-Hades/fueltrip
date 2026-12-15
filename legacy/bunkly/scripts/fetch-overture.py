"""Export India gas stations from Overture Maps (open data, CDLA Permissive 2.0) to scripts/extra/overture.json.
Needs:  pip install duckdb
Run:    python scripts/fetch-overture.py [release]      (default: latest from the Overture STAC catalog)
Row format: [lat, lon, name, brand, 0]
"""
import json, sys, urllib.request, pathlib, duckdb

rel = sys.argv[1] if len(sys.argv) > 1 else json.load(urllib.request.urlopen("https://stac.overturemaps.org/catalog.json"))["latest"]
out = pathlib.Path(__file__).parent / "extra"
out.mkdir(exist_ok=True)

con = duckdb.connect()
con.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2';")
sql = f"""
SELECT bbox.ymin AS lat, bbox.xmin AS lon,
       names.primary AS name, brand.names.primary AS brand, confidence
FROM read_parquet('s3://overturemaps-us-west-2/release/{rel}/theme=places/type=place/*', hive_partitioning=1)
WHERE bbox.xmin BETWEEN 68 AND 98 AND bbox.ymin BETWEEN 6 AND 36.5
  AND (basic_category = 'gas_station' OR taxonomy.primary = 'gas_station' OR list_contains(taxonomy.hierarchy, 'gas_station'))
  AND coalesce(operating_status, 'open') <> 'closed'
  AND list_extract(addresses, 1).country = 'IN'
  AND confidence >= 0.4
"""
rows = con.execute(sql).fetchall()
data = [[round(r[0], 5), round(r[1], 5), r[2] or r[3] or "Petrol pump", r[3] or "", 0] for r in rows]
(out / "overture.json").write_text(json.dumps({"release": rel, "rows": data}, ensure_ascii=False), encoding="utf-8")
print(f"Overture {rel}: {len(data)} gas stations in India")
