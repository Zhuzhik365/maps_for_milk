from __future__ import annotations

from app.schemas import Leg, Location
from app.utils import dedupe_close_points, haversine_km, line, point, polyline_distance_km


def _contains(text: str, *words: str) -> bool:
    t = (text or "").lower()
    return any(w.lower() in t for w in words)


# Это не тарифный справочник и не набор ручных плеч.
# Это визуальный fallback-коридор для карты, когда нет корпоративного API РЖД/ЭТРАН.
# Цель: не рисовать ложную прямую через Украину/горы, а показывать реалистичный российский ЖД-коридор.
RAIL_NODES = {
    "liski": [50.9840, 39.5154],
    "rossosh": [50.1983, 39.5759],
    "millerovo": [48.9250, 40.3986],
    "rostov": [47.2225, 39.7187],
    "azov": [47.1124, 39.4236],
    "krasnodar": [45.0355, 38.9753],
    "krymsk": [44.9344, 37.9853],
    "novorossiysk": [44.7239, 37.7689],
    "taman": [45.2181, 36.7166],
    "moscow": [55.7558, 37.6173],
    "tver": [56.8587, 35.9176],
    "spb": [59.9311, 30.3609],
    "nizhny": [56.2965, 43.9361],
    "kazan": [55.7961, 49.1064],
    "ekb": [56.8389, 60.6057],
    "omsk": [54.9885, 73.3242],
    "novosibirsk": [55.0084, 82.9357],
    "krasnoyarsk": [56.0106, 92.8526],
    "irkutsk": [52.2864, 104.2807],
    "chita": [52.0340, 113.4994],
    "khabarovsk": [48.4827, 135.0838],
    "vladivostok": [43.1155, 131.8855],
}


def rail_corridor(origin: Location, dest: Location) -> list[list[float]]:
    base = line(origin, dest)
    if not base:
        return []

    dest_name = (dest.name or "").lower()
    corridor: list[list[float]] = [[origin.lat, origin.lon]]

    if _contains(dest_name, "азов"):
        corridor += [RAIL_NODES["liski"], RAIL_NODES["rossosh"], RAIL_NODES["millerovo"], RAIL_NODES["rostov"], RAIL_NODES["azov"]]
    elif _contains(dest_name, "таман"):
        corridor += [RAIL_NODES["liski"], RAIL_NODES["rossosh"], RAIL_NODES["millerovo"], RAIL_NODES["rostov"], RAIL_NODES["krasnodar"], RAIL_NODES["taman"]]
    elif _contains(dest_name, "новороссий"):
        corridor += [RAIL_NODES["liski"], RAIL_NODES["rossosh"], RAIL_NODES["millerovo"], RAIL_NODES["rostov"], RAIL_NODES["krasnodar"], RAIL_NODES["krymsk"], RAIL_NODES["novorossiysk"]]
    elif _contains(dest_name, "санкт", "петербург", "spb"):
        corridor += [RAIL_NODES["moscow"], RAIL_NODES["tver"], RAIL_NODES["spb"]]
    elif _contains(dest_name, "владивосток"):
        corridor += [RAIL_NODES["moscow"], RAIL_NODES["nizhny"], RAIL_NODES["kazan"], RAIL_NODES["ekb"], RAIL_NODES["omsk"], RAIL_NODES["novosibirsk"], RAIL_NODES["krasnoyarsk"], RAIL_NODES["irkutsk"], RAIL_NODES["chita"], RAIL_NODES["khabarovsk"], RAIL_NODES["vladivostok"]]
    else:
        corridor = base

    if corridor[-1] != [dest.lat, dest.lon]:
        corridor.append([dest.lat, dest.lon])
    return dedupe_close_points(corridor)


class RzdClient:
    async def rail_tariff(self, origin: Location, dest: Location, rub_per_ton_km: float) -> Leg:
        geometry = rail_corridor(origin, dest)
        direct_a = point(origin)
        direct_b = point(dest)
        if geometry:
            # ЖД-линия не идеально совпадает с узловым коридором, поэтому небольшой коэффициент на манёвры/подходы.
            dist = polyline_distance_km(geometry) * 1.03
        else:
            dist = haversine_km(direct_a, direct_b) * 1.16 if direct_a and direct_b else 1100
        return Leg(
            mode="RAIL_RU",
            provider="RZD/FAS tariff model + railway corridor fallback",
            from_name=origin.name,
            to_name=dest.name,
            distance_km=round(dist, 2),
            duration_days=round(max(dist / 550, 0.1), 2),
            cost_rub_per_ton=round(dist * rub_per_ton_km, 2),
            geometry=geometry or line(origin, dest),
            notes=[
                "ЖД-геометрия в demo-режиме построена как реалистичный российский ЖД-коридор, а не прямая линия. Для production сюда подключается РЖД/ЭТРАН/корпоративный API или полный ЖД-граф."
            ],
        )
