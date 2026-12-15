"""API load benchmark (evidence for D8): concurrent near-route pump queries and estimates.

    FUELTRIP_RATE_LIMIT_PER_MINUTE=0 uv run uvicorn fueltrip_api.main:app --port 8020 &
    uv run python benchmarks/api_load.py --api http://localhost:8020
"""
from __future__ import annotations

import argparse
import asyncio
import statistics
import time
from datetime import date
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
ROUTES = [((17.3850, 78.4867), (17.9689, 79.5941), "motorcycle"), ((12.9716, 77.5946), (13.0827, 80.2707), "car")]


async def timed(client: httpx.AsyncClient, method: str, url: str, **kw) -> tuple[float, int, int]:
    t = time.perf_counter()
    try:
        r = await client.request(method, url, **kw)
    except httpx.HTTPError:
        return (time.perf_counter() - t) * 1000, 0, 0  # connection dropped / timed out: counted as an error
    return (time.perf_counter() - t) * 1000, r.status_code, len(r.content)


def pct(xs: list[float], p: float) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(p / 100 * (len(xs) - 1))))]


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://localhost:8020")
    ap.add_argument("--requests", type=int, default=200)
    a = ap.parse_args()
    out = ["# API load benchmark", "", f"API: {a.api} · date {date.today()} · {a.requests} requests per row", ""]
    async with httpx.AsyncClient(timeout=120) as c:
        for (s, d, cat) in ROUTES:
            ms, status, size = await timed(c, "POST", f"{a.api}/api/v1/trips/route",
                                           json={"start": {"lat": s[0], "lon": s[1]},
                                                 "destination": {"lat": d[0], "lon": d[1]}, "vehicle_category": cat})
            r = (await c.post(f"{a.api}/api/v1/trips/route", json={"start": {"lat": s[0], "lon": s[1]},
                              "destination": {"lat": d[0], "lon": d[1]}, "vehicle_category": cat})).json()
            rid, km = r["route_id"], r["distance_m"] / 1000
            out += [f"## Route {km:.0f} km ({cat}) — route call {ms:.0f} ms, response {size / 1024:.0f} KiB", "",
                    "| endpoint | concurrency | p50 ms | p95 ms | max ms | errors | avg KiB |", "|---|---|---|---|---|---|---|"]
            for corridor in (1000, 3000):
                for conc in (1, 10, 50, 100):
                    sem = asyncio.Semaphore(conc)

                    async def one(corridor: int = corridor) -> tuple[float, int, int]:
                        async with sem:
                            return await timed(c, "GET", f"{a.api}/api/v1/pumps/near-route",
                                               params={"route_id": rid, "corridor_m": corridor})

                    res = await asyncio.gather(*[one() for _ in range(a.requests)])
                    lat = [x[0] for x in res]
                    errs = sum(1 for x in res if x[1] != 200)
                    print(f"pumps {corridor} m c={conc} done", flush=True)
                    out.append(f"| pumps {corridor} m | {conc} | {statistics.median(lat):.0f} | {pct(lat, 95):.0f} | "
                               f"{max(lat):.0f} | {errs} | {statistics.mean(x[2] for x in res) / 1024:.1f} |")
            for conc in (10, 50):
                sem = asyncio.Semaphore(conc)

                async def est() -> tuple[float, int, int]:
                    async with sem:
                        return await timed(c, "POST", f"{a.api}/api/v1/fuel/estimate",
                                           json={"route_id": rid, "user_mileage_kmpl": "35", "reserve_pct": 10})

                res = await asyncio.gather(*[est() for _ in range(a.requests)])
                lat = [x[0] for x in res]
                out.append(f"| estimate | {conc} | {statistics.median(lat):.0f} | {pct(lat, 95):.0f} | {max(lat):.0f} | "
                           f"{sum(1 for x in res if x[1] != 200)} | {statistics.mean(x[2] for x in res) / 1024:.1f} |")
            out.append("")
    path = ROOT / "benchmarks" / "results" / f"api-load-{date.today()}.md"
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    asyncio.run(main())
