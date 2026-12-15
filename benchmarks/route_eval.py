"""Routing evaluation (M1): Valhalla auto/motorcycle/motor_scooter vs OSRM car on the South India test set.

    uv run python benchmarks/route_eval.py --valhalla http://localhost:8002 [--osrm https://router.project-osrm.org]

Writes benchmarks/results/route-eval-<date>.md. Restriction cases need manual review against official notices.
"""
from __future__ import annotations

import argparse
import csv
import statistics
import time
from datetime import date
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
PROFILES = ["auto", "motorcycle", "motor_scooter"]


def valhalla(client: httpx.Client, base: str, r: dict, costing: str) -> tuple[float | None, float | None, float]:
    body = {"locations": [{"lat": float(r["start_lat"]), "lon": float(r["start_lon"])},
                          {"lat": float(r["dest_lat"]), "lon": float(r["dest_lon"])}],
            "costing": costing, "units": "kilometers", "directions_type": "none"}
    t = time.perf_counter()
    resp = client.post(f"{base}/route", json=body)
    ms = (time.perf_counter() - t) * 1000
    if resp.status_code != 200:
        return None, None, ms
    s = resp.json()["trip"]["summary"]
    return s["length"], s["time"] / 60, ms


def osrm(client: httpx.Client, base: str, r: dict) -> tuple[float | None, float | None, float]:
    t = time.perf_counter()
    resp = client.get(f"{base}/route/v1/driving/{r['start_lon']},{r['start_lat']};{r['dest_lon']},{r['dest_lat']}",
                      params={"overview": "false"})
    ms = (time.perf_counter() - t) * 1000
    if resp.status_code != 200 or resp.json().get("code") != "Ok":
        return None, None, ms
    rt = resp.json()["routes"][0]
    return rt["distance"] / 1000, rt["duration"] / 60, ms


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--valhalla", default="http://localhost:8002")
    ap.add_argument("--osrm", default="")
    a = ap.parse_args()
    routes = list(csv.DictReader((ROOT / "data/reference/test_routes.csv").open(encoding="utf-8")))
    client = httpx.Client(timeout=60, headers={"User-Agent": "FuelTrip-benchmark/0.1"})
    lines = ["| id | route | kind | " + " | ".join(f"{p} km / min / ms" for p in PROFILES)
             + (" | osrm car km / min" if a.osrm else "") + " | restriction note |",
             "|" + "---|" * (4 + len(PROFILES) + (1 if a.osrm else 0))]
    lat: dict[str, list[float]] = {p: [] for p in PROFILES}
    found = {p: 0 for p in PROFILES}
    for r in routes:
        cells = []
        for p in PROFILES:
            km, mins, ms = valhalla(client, a.valhalla, r, p)
            lat[p].append(ms)
            if km is not None:
                found[p] += 1
                cells.append(f"{km:.1f} / {mins:.0f} / {ms:.0f}")
            else:
                cells.append(f"no route / – / {ms:.0f}")
        if a.osrm:
            km, mins, _ = osrm(client, a.osrm, r)
            cells.append(f"{km:.1f} / {mins:.0f}" if km else "no route")
        lines.append(f"| {r['id']} | {r['name']} | {r['kind']} | " + " | ".join(cells)
                     + f" | {r['two_wheeler_restriction_note']} |")
    summary = [f"- {p}: routes found {found[p]}/{len(routes)}, latency p50 {statistics.median(lat[p]):.0f} ms, "
               f"max {max(lat[p]):.0f} ms" for p in PROFILES]
    out = ROOT / "benchmarks" / "results" / f"route-eval-{date.today()}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("# Routing evaluation\n\nValhalla: " + a.valhalla + "\n\n" + "\n".join(summary) + "\n\n"
                   + "\n".join(lines) + "\n", encoding="utf-8")
    print(out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
