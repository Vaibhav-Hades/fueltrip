"""Validate -> normalise -> de-duplicate."""

from __future__ import annotations

import math
import re
from collections.abc import Iterable
from dataclasses import dataclass

from fueltrip_pipelines.common import DATA_DIR, PumpRecord, read_csv

INDIA_BBOX = (68.0, 6.0, 97.5, 37.2)
DEDUPE_RADIUS_M = 80.0


@dataclass
class ValidationReport:
    seen: int = 0
    valid: int = 0
    rejected_outside_india: int = 0
    rejected_bad_coordinates: int = 0


def load_brand_aliases() -> list[tuple[str, str, list[str]]]:
    rows = read_csv(DATA_DIR / "reference" / "fuel_brands.csv")
    return [(r["code"], r["display_name"], [a.strip().lower() for a in r["aliases"].split("|") if a.strip()])
            for r in rows]


def normalise_brand(raw: str | None, aliases: list[tuple[str, str, list[str]]]) -> str | None:
    if not raw:
        return None
    s = re.sub(r"[^a-z0-9 ]+", " ", raw.lower())
    s = " ".join(s.split())
    for code, _display, names in aliases:
        for a in names:
            if s == a or re.search(rf"\b{re.escape(a)}\b", s):
                return code
    return None


def validate(records: Iterable[PumpRecord], report: ValidationReport,
             bbox: tuple[float, float, float, float] = INDIA_BBOX) -> Iterable[PumpRecord]:
    for r in records:
        report.seen += 1
        if not (math.isfinite(r.lat) and math.isfinite(r.lon)) or not (-90 <= r.lat <= 90 and -180 <= r.lon <= 180):
            report.rejected_bad_coordinates += 1
            continue
        if not (bbox[1] <= r.lat <= bbox[3] and bbox[0] <= r.lon <= bbox[2]):
            report.rejected_outside_india += 1
            continue
        r.name = " ".join(r.name.split()) if r.name else None
        r.brand_raw = " ".join(r.brand_raw.split()) if r.brand_raw else None
        report.valid += 1
        yield r


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371008.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def brands_compatible(a: str | None, b: str | None) -> bool:
    """Two listings can be the same station unless both have known, different brands."""
    return a is None or b is None or a == b


def dedupe(records: list[PumpRecord], radius_m: float = DEDUPE_RADIUS_M) -> tuple[list[PumpRecord],
                                                                                   list[tuple[PumpRecord, PumpRecord, float]]]:
    """Within one source batch: keep the first of near-identical listings. Returns (kept, duplicates)."""
    cell = radius_m / 111_000.0
    grid: dict[tuple[int, int], list[PumpRecord]] = {}
    kept: list[PumpRecord] = []
    dups: list[tuple[PumpRecord, PumpRecord, float]] = []
    for r in records:
        ci, cj = int(r.lat // cell), int(r.lon // cell)
        match = None
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                for k in grid.get((ci + di, cj + dj), []):
                    d = haversine_m(r.lat, r.lon, k.lat, k.lon)
                    if d <= radius_m and brands_compatible(r.brand_code, k.brand_code):
                        match = (k, d)
                        break
                if match:
                    break
            if match:
                break
        if match:
            dups.append((r, match[0], match[1]))
            continue
        grid.setdefault((ci, cj), []).append(r)
        kept.append(r)
    return kept, dups
