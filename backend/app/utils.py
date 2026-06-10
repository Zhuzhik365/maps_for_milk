from __future__ import annotations
from datetime import date
import math


def days_until(target: date) -> int:
    return max(0, (target - date.today()).days)


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    r = 6371.0088
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def point(loc):
    if loc.lat is None or loc.lon is None:
        return None
    return (float(loc.lat), float(loc.lon))


def line(a, b):
    if a.lat is None or a.lon is None or b.lat is None or b.lon is None:
        return []
    return [[float(a.lat), float(a.lon)], [float(b.lat), float(b.lon)]]


def polyline_distance_km(geometry: list[list[float]]) -> float:
    if len(geometry) < 2:
        return 0.0
    total = 0.0
    for a, b in zip(geometry, geometry[1:]):
        total += haversine_km((float(a[0]), float(a[1])), (float(b[0]), float(b[1])))
    return total


def dedupe_close_points(geometry: list[list[float]]) -> list[list[float]]:
    cleaned: list[list[float]] = []
    for p in geometry:
        if not cleaned or haversine_km((cleaned[-1][0], cleaned[-1][1]), (p[0], p[1])) > 2:
            cleaned.append([float(p[0]), float(p[1])])
    return cleaned
